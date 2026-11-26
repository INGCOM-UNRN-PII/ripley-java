"""Interfaces de línea de comandos para ripley-java y sus satélites."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

import typer

from yutani.cli import crear_app
from yutani.doctor import Chequeo, agregar_doctor, binario

from ripley_java import __version__
from ripley_java.analizadores import (
    analizar_compilacion_java,
    analizar_complejidad_java,
    analizar_contratos_java,
    analizar_encapsulamiento_java,
    ejecutar_suite,
    traducir_stacktrace_java,
)


def _chequeos_java() -> list[Chequeo]:
    v = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    return [
        Chequeo(
            "python",
            True,
            sys.version_info >= (3, 11),
            v,
            "Intérprete base de ripley-java",
            "" if sys.version_info >= (3, 11) else "Actualizá a Python 3.11 o posterior.",
        ),
        binario("javac", "Compilación y diagnósticos -Xlint en Java", requerido=False),
        binario("java", "Ejecución de programas Java en la JVM", requerido=False),
    ]


def _emitir_resultado(herramienta: str, hallazgos: list[dict[str, Any]], salida_json: bool) -> int:
    tiene_error = any(h.get("severidad") == "error" for h in hallazgos)
    if salida_json:
        typer.echo(
            json.dumps(
                {
                    "herramienta": herramienta,
                    "version": __version__,
                    "ok": not tiene_error,
                    "hallazgos": hallazgos,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        if not hallazgos:
            typer.echo(f"✓ {herramienta}: sin observaciones.")
        for h in hallazgos:
            loc = f"{h.get('archivo') or '-'}:{h.get('linea') or '-'}"
            typer.echo(f"[{h['severidad']}] {h['codigo']} ({loc}): {h['mensaje']}")
    return 1 if tiene_error else 0


def _construir_cli(
    nombre: str,
    ayuda: str,
    analizador: Callable[[Path], list[dict[str, Any]]],
    *,
    acepta_texto: bool = False,
) -> typer.Typer:
    app = crear_app(nombre, __version__, ayuda)
    agregar_doctor(app, nombre, __version__, _chequeos_java)

    @app.command("check")
    def check(
        ruta: Path = typer.Argument(Path("."), help="Archivo o directorio Java a analizar (o stacktrace para hal-java)."),
        json_salida: bool = typer.Option(False, "--json", help="Emitir informe en JSON con hallazgos Yutani."),
    ) -> None:
        """Analiza el objetivo y reporta hallazgos en el esquema común."""
        if not ruta.exists():
            raise FileNotFoundError(str(ruta))
        if acepta_texto and ruta.is_file():
            hallazgos = traducir_stacktrace_java(ruta.read_text(encoding="utf-8", errors="replace"))
        else:
            hallazgos = analizador(ruta)
        rc = _emitir_resultado(nombre, hallazgos, json_salida)
        raise typer.Exit(rc)

    return app


app_ripley = _construir_cli("ripley-java", "Orquestador pedagógico de verificación Java.", ejecutar_suite)
app_daedalus = _construir_cli(
    "daedalus-java",
    "Verificación sintáctica y de compilación Java.",
    analizar_compilacion_java,
)
app_spunkmeyer = _construir_cli(
    "spunkmeyer-java",
    "Análisis de complejidad ciclomática y manejo de excepciones en Java.",
    analizar_complejidad_java,
)
app_motoko = _construir_cli(
    "motoko-java",
    "Verificación de encapsulamiento orientado a objetos en Java.",
    analizar_encapsulamiento_java,
)
app_bishop = _construir_cli(
    "bishop-java",
    "Verificación de contratos y comparación de cadenas en Java.",
    analizar_contratos_java,
)
app_hal = _construir_cli(
    "hal-java",
    "Traductor pedagógico de stacktraces de Java.",
    lambda r: traducir_stacktrace_java(r.read_text(encoding="utf-8", errors="replace")) if r.is_file() else [],
    acepta_texto=True,
)
