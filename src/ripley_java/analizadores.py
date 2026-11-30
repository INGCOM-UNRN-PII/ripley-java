"""Analizadores pedagógicos para código fuente y stacktraces en Java."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from yutani.hallazgos import hallazgo

_TRADUCCIONES_JAVAC: tuple[tuple[str, str, str], ...] = (
    (
        "cannot find symbol",
        "No se encontró el símbolo indicado (variable, método o clase sin declarar o sin importar).",
        "Verificá la ortografía, el ámbito de la declaración y los import necesarios.",
    ),
    (
        "incompatible types",
        "Tipos incompatibles en la asignación o llamada.",
        "Revisá el tipo declarado de la variable y el valor devuelto por la expresión.",
    ),
    (
        "missing return statement",
        "Falta una sentencia return en algún camino de ejecución del método.",
        "Asegurate de que todas las ramas devuelvan un valor del tipo declarado.",
    ),
    (
        "';' expected",
        "Falta un punto y coma (';') al finalizar la instrucción.",
        "Revisá el cierre de la sentencia en la línea indicada o la inmediatamente anterior.",
    ),
)

_EXCEPCIONES_JVM: dict[str, tuple[str, str]] = {
    "NullPointerException": (
        "Se intentó usar una referencia que vale null.",
        "Inicializá el objeto antes de invocar métodos o accedé previa comprobación de null.",
    ),
    "ArrayIndexOutOfBoundsException": (
        "Índice fuera de los límites válidos del arreglo.",
        "Controlá que el índice cumpla `0 <= i && i < arreglo.length`.",
    ),
    "ClassCastException": (
        "Conversión de tipo inválida entre objetos en tiempo de ejecución.",
        "Validá el tipo real con `instanceof` antes de convertir la referencia.",
    ),
    "ArithmeticException": (
        "Error aritmético durante la ejecución (frecuentemente división entera por cero).",
        "Validá que el divisor no sea cero antes de operar.",
    ),
    "StackOverflowError": (
        "Desbordamiento de pila por recursión sin corte efectivo.",
        "Comprobá el caso base y que cada llamada recursiva se acerque a él.",
    ),
    "NumberFormatException": (
        "No se pudo convertir la cadena de texto en un valor numérico válido.",
        "Verificá el formato de entrada o capturá NumberFormatException al usar Integer.parseInt().",
    ),
}

_RE_ARCHIVO_JAVAC = re.compile(r"^(.+?\.java):(\d+):\s*(error|warning):\s*(.+)$")
_RE_METODO = re.compile(
    r"(?m)^\s*(?:public|private|protected)?\s*(?:static\s+)?[\w<>\[\], ?]+\s+([a-zA-Z_]\w*)\s*\([^;{}]*\)\s*(?:throws\s+[\w,\s]+)?\{"
)
_RE_DECISIONES = re.compile(r"\b(if|else\s+if|for|while|case|catch)\b|&&|\|\||\?")
_RE_CATCH_VACIO = re.compile(r"catch\s*\([^)]+\)\s*\{\s*\}", re.MULTILINE)
_RE_ATRIBUTO_PUBLICO = re.compile(
    r"(?m)^\s*public\s+(?!static\s+final\b)(?!final\s+static\b)(?!class\b)(?!interface\b)(?!enum\b)(?!record\b)(?![\w<>\[\]]+\s+[a-zA-Z_]\w*\s*\()([^;{}]+;)"
)
_RE_COMPARACION_STRING = re.compile(r'(?:"[^"]*"\s*[!=]=\s*\w+|\w+\s*[!=]=\s*"[^"]*")')


def _archivos_java(ruta: Path) -> list[Path]:
    if ruta.is_file():
        return [ruta] if ruta.suffix == ".java" else []
    if ruta.is_dir():
        return sorted(
            p
            for p in ruta.rglob("*.java")
            if "build" not in p.parts and "target" not in p.parts and ".gradle" not in p.parts
        )
    return []


def _sin_comentarios_simples(codigo: str) -> str:
    return re.sub(r"//.*", "", re.sub(r"/\*.*?\*/", "", codigo, flags=re.DOTALL))


def _chequear_balance_llaves(archivo: Path, texto: str) -> list[dict[str, Any]]:
    profundidad = 0
    for idx, ch in enumerate(texto):
        if ch == "{":
            profundidad += 1
        elif ch == "}":
            profundidad -= 1
            if profundidad < 0:
                linea = texto.count("\n", 0, idx) + 1
                return [
                    hallazgo(
                        "daedalus-java",
                        "DJA001",
                        "compilacion",
                        "error",
                        "Llave de cierre '}' sin llave de apertura correspondiente.",
                        archivo=str(archivo),
                        linea=linea,
                        sugerencia="Revisá los bloques y el emparejamiento de llaves en el archivo.",
                    )
                ]
    if profundidad > 0:
        return [
            hallazgo(
                "daedalus-java",
                "DJA001",
                "compilacion",
                "error",
                "Falta cerrar al menos una llave '{' al finalizar el archivo.",
                archivo=str(archivo),
                linea=max(1, len(texto.splitlines())),
                sugerencia="Agregá las llaves de cierre faltantes.",
            )
        ]
    return []


def _traducir_diagnostico_javac(archivo_default: Path, mensaje_en: str) -> tuple[str, str]:
    for clave, desc, sug in _TRADUCCIONES_JAVAC:
        if clave in mensaje_en:
            return desc, sug
    return f"Diagnóstico del compilador Java: {mensaje_en}", "Revisá la línea indicada por javac."


def analizar_compilacion_java(ruta: Path) -> list[dict[str, Any]]:
    """Verifica balance sintáctico e invoca javac -Xlint:all si está instalado."""
    archivos = _archivos_java(ruta)
    if not archivos:
        return []
    hallazgos: list[dict[str, Any]] = []
    for archivo in archivos:
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        hallazgos.extend(_chequear_balance_llaves(archivo, texto))
    if hallazgos:
        return hallazgos

    javac = shutil.which("javac")
    if not javac:
        return hallazgos
    with tempfile.TemporaryDirectory() as tmpdir:
        proc = subprocess.run(
            [javac, "-Xlint:all", "-encoding", "UTF-8", "-d", tmpdir, *[str(a) for a in archivos]],
            capture_output=True,
            text=True,
            timeout=30,
        )
        for linea_txt in (proc.stderr or "").splitlines():
            m = _RE_ARCHIVO_JAVAC.match(linea_txt.strip())
            if not m:
                continue
            arch_err, n_linea_str, sev_en, msg_en = m.groups()
            desc, sug = _traducir_diagnostico_javac(archivos[0], msg_en)
            sev = "error" if sev_en == "error" else "advertencia"
            hallazgos.append(
                hallazgo(
                    "daedalus-java",
                    "DJA001",
                    "compilacion",
                    sev,
                    desc,
                    archivo=arch_err,
                    linea=max(1, int(n_linea_str)),
                    sugerencia=sug,
                    explicacion=msg_en,
                )
            )
    return hallazgos


def _extraer_cuerpo_llaves(texto: str, pos_llave: int) -> str:
    profundidad = 0
    for idx in range(pos_llave, len(texto)):
        if texto[idx] == "{":
            profundidad += 1
        elif texto[idx] == "}":
            profundidad -= 1
            if profundidad == 0:
                return texto[pos_llave : idx + 1]
    return texto[pos_llave:]


def analizar_complejidad_java(ruta: Path, max_complejidad: int = 10) -> list[dict[str, Any]]:
    """Analiza complejidad ciclomática por método y bloques catch vacíos."""
    hallazgos: list[dict[str, Any]] = []
    for archivo in _archivos_java(ruta):
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        limpio = _sin_comentarios_simples(texto)
        for m in _RE_METODO.finditer(limpio):
            nombre = m.group(1)
            if nombre in {"if", "for", "while", "switch", "catch"}:
                continue
            cuerpo = _extraer_cuerpo_llaves(limpio, m.end() - 1)
            comp = 1 + len(_RE_DECISIONES.findall(cuerpo))
            if comp > max_complejidad:
                linea = limpio.count("\n", 0, m.start()) + 1
                hallazgos.append(
                    hallazgo(
                        "spunkmeyer-java",
                        "SJA001",
                        "funciones",
                        "advertencia",
                        f"El método '{nombre}' tiene complejidad ciclomática {comp} (máximo {max_complejidad}).",
                        archivo=str(archivo),
                        linea=linea,
                        sugerencia="Dividí el método en métodos auxiliares más cortos y cohesivos.",
                    )
                )
        for m in _RE_CATCH_VACIO.finditer(limpio):
            linea = limpio.count("\n", 0, m.start()) + 1
            hallazgos.append(
                hallazgo(
                    "spunkmeyer-java",
                    "SJA002",
                    "control",
                    "advertencia",
                    "Bloque catch vacío: silencia excepciones sin registrarlas ni propagarlas.",
                    archivo=str(archivo),
                    linea=linea,
                    sugerencia="Manejá la excepción, propagala o informá un mensaje claro.",
                )
            )
    return hallazgos


def analizar_encapsulamiento_java(ruta: Path) -> list[dict[str, Any]]:
    """Detecta atributos públicos mutables que rompen el encapsulamiento de clase."""
    hallazgos: list[dict[str, Any]] = []
    for archivo in _archivos_java(ruta):
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        for idx, linea_txt in enumerate(texto.splitlines(), start=1):
            if _RE_ATRIBUTO_PUBLICO.match(linea_txt):
                hallazgos.append(
                    hallazgo(
                        "motoko-java",
                        "MJA001",
                        "tad",
                        "error",
                        "Atributo público mutable: expone el estado interno de la clase.",
                        archivo=str(archivo),
                        linea=idx,
                        sugerencia="Declaralo `private` y exponé operaciones controladas por métodos.",
                    )
                )
    return hallazgos


def analizar_contratos_java(ruta: Path) -> list[dict[str, Any]]:
    """Verifica uso de == con literales String en lugar de .equals()."""
    hallazgos: list[dict[str, Any]] = []
    for archivo in _archivos_java(ruta):
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        for idx, linea_txt in enumerate(texto.splitlines(), start=1):
            if _RE_COMPARACION_STRING.search(linea_txt):
                hallazgos.append(
                    hallazgo(
                        "bishop-java",
                        "BJA001",
                        "tipos",
                        "advertencia",
                        "Comparación de String con == o != compara referencias, no contenido.",
                        archivo=str(archivo),
                        linea=idx,
                        sugerencia="Usá `.equals(...)` u `Objects.equals(...)` para comparar cadenas.",
                    )
                )
    return hallazgos


def traducir_stacktrace_java(texto: str) -> list[dict[str, Any]]:
    """Traduce un stacktrace de Java a hallazgos pedagógicos en español rioplatense."""
    m_loc = re.search(r"\b([\w$.]+\.java):(\d+)\)", texto)
    archivo = m_loc.group(1) if m_loc else None
    linea = max(1, int(m_loc.group(2))) if m_loc else None
    primera = next((ln.strip() for ln in texto.splitlines() if ln.strip()), "")

    for exc_nombre, (mensaje, sugerencia) in _EXCEPCIONES_JVM.items():
        if exc_nombre in texto:
            return [
                hallazgo(
                    "hal-java",
                    "HJA001",
                    "punteros",
                    "error",
                    f"{exc_nombre}: {mensaje}",
                    archivo=archivo,
                    linea=linea,
                    sugerencia=sugerencia,
                    explicacion=primera or None,
                )
            ]
    if primera:
        return [
            hallazgo(
                "hal-java",
                "HJA001",
                "control",
                "error",
                f"Excepción de ejecución en Java: {primera}",
                archivo=archivo,
                linea=linea,
                sugerencia="Revisá el primer marco de tu proyecto dentro del stacktrace.",
            )
        ]
    return []


def analizar_checkstyle_java(ruta: Path) -> list[dict[str, Any]]:
    """Ejecuta checkstyle (si está en PATH) con estilo Google/Sun y traduce avisos a Yutani."""
    cs_bin = shutil.which("checkstyle")
    if not cs_bin:
        return []
    archivos = _archivos_java(ruta)
    if not archivos:
        return []
    proc = subprocess.run(
        [cs_bin, "-c", "/sun_checks.xml", *[str(a) for a in archivos]],
        capture_output=True,
        text=True,
        timeout=30,
    )
    hallazgos: list[dict[str, Any]] = []
    for ln in (proc.stdout or "").splitlines():
        m = re.match(r"^\[(?:WARN|ERROR)\]\s+(.+?\.java):(\d+):(?:(\d+):)?\s*(.+?)\s*\[([^\]]+)\]$", ln)
        if m:
            regla = m.group(5)
            hallazgos.append(
                hallazgo(
                    "gaff-java",
                    f"CJA-{regla}",
                    "estilo",
                    "advertencia",
                    f"Checkstyle ({regla}): {m.group(4)}",
                    archivo=m.group(1),
                    linea=max(1, int(m.group(2))),
                    columna=int(m.group(3)) if m.group(3) else None,
                    sugerencia="Ajustá el formato o convención Java según las reglas de estilo.",
                )
            )
    return hallazgos


def ejecutar_suite(ruta: Path) -> list[dict[str, Any]]:
    """Orquesta la verificación completa de ripley-java sobre archivo o carpeta."""
    hallazgos = analizar_compilacion_java(ruta)
    hallazgos.extend(analizar_complejidad_java(ruta))
    hallazgos.extend(analizar_encapsulamiento_java(ruta))
    hallazgos.extend(analizar_contratos_java(ruta))
    hallazgos.extend(analizar_checkstyle_java(ruta))
    return hallazgos
