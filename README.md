# ripley-java

Conjunto de herramientas pedagógicas de análisis estático, encapsulamiento POO, contratos, complejidad y traducción de trazas para Java, construido sobre [`yutani`](https://github.com/INGCOM-UNRN/yutani).

## Comandos incluidos

- `ripley-java`: orquestador integral sobre archivos o proyectos `.java`.
- `daedalus-java`: verificación sintáctica/compilación (`javac -Xlint:all` opcional) con traducción al español rioplatense.
- `spunkmeyer-java`: complejidad ciclomática por método y detección de bloques `catch` vacíos.
- `motoko-java`: verificación de encapsulamiento (campos `public` no `static final`).
- `bishop-java`: verificación de contratos y comparación segura de `String` (`.equals()` en lugar de `==`).
- `hal-java`: traducción pedagógica de stacktraces JVM.

<!-- p1:referencia:inicio — generado por p1-tools/scripts/readme_generado.py: no editar a mano -->

## Referencia rápida

### Requisitos

- Python ≥ 3.11 y [uv](https://docs.astral.sh/uv/getting-started/installation/).

### Comandos de `ripley-java`

| Comando | Descripción |
|:--|:--|
| `ripley-java doctor` | Verifica que el entorno tenga lo necesario para usar la herramienta. |
| `ripley-java check` | Analiza el objetivo y reporta hallazgos en el esquema común. |

Ayuda de cada comando: `ripley-java <comando> -h`.

### Salida JSON de `ripley-java`

Con `--json`, estos comandos emiten el resultado como JSON por la salida estándar, para usarlo desde scripts, ripley o dredd: `ripley-java doctor`, `ripley-java check`. El de `doctor --json` lleva `schema_version` y `ok`.

### Códigos de salida

| Código | Significado |
|:--|:--|
| `0` | Terminó bien (en `doctor`: está todo lo requerido). |
| `1` | El comando encontró problemas (hallazgos, pruebas que fallan, un umbral que no se alcanza) o un dato no se pudo usar (un archivo ilegible, un formato inválido). |
| `2` | Error de uso: comando, opción o argumento inválido. |

<!-- p1:referencia:fin -->
