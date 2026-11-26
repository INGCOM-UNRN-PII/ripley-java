# ripley-java

Conjunto de herramientas pedagógicas de análisis estático, encapsulamiento POO, contratos, complejidad y traducción de trazas para Java, construido sobre [`yutani`](https://github.com/INGCOM-UNRN/yutani).

## Comandos incluidos

- `ripley-java`: orquestador integral sobre archivos o proyectos `.java`.
- `daedalus-java`: verificación sintáctica/compilación (`javac -Xlint:all` opcional) con traducción al español rioplatense.
- `spunkmeyer-java`: complejidad ciclomática por método y detección de bloques `catch` vacíos.
- `motoko-java`: verificación de encapsulamiento (campos `public` no `static final`).
- `bishop-java`: verificación de contratos y comparación segura de `String` (`.equals()` en lugar de `==`).
- `hal-java`: traducción pedagógica de stacktraces JVM.
