# EVO 2.2.0 — Investigación autónoma gobernada

## Incluye

- Detección de TODO/FIXME/XXX solo en comentarios Python.
- Revalidación de evidencia leyendo nuevamente el archivo, la línea y su SHA-256; segunda huella para detectar cambios durante el análisis.\n- Rechazo de propuestas cuando el escaneo está incompleto o la memoria se configuraría dentro del repositorio.
- Contexto acotado para Ollama y validación de referencias `path:line`.
- Memoria persistente JSONL con cadena SHA-256, fingerprints, borradores y decisiones humanas.
- Deduplicación por fingerprint del repositorio.
- CLI `research run`, `research loop`, `research history` y `research decide`.
- Release check para evidencia, memoria, deduplicación y decisiones.

## Seguridad y límites

La investigación es de solo lectura respecto del repositorio escaneado. La memoria se guarda en el directorio `--home`, fuera del repositorio si se configura así. Los borradores no se guardan en la base principal de propuestas ni se ejecutan. Las decisiones humanas se registran como feedback, no autorizan cambios de código. La cadena hash detecta modificaciones inconsistentes, pero no es una firma ni protege contra un atacante capaz de reescribir todo el ledger.

El loop es un comando de polling con máximo de 25 ciclos; no es un daemon. Un fingerprint idéntico no genera otra propuesta. No hay autoedición, autoaprobación, merge ni despliegue.

## Validación pendiente

La implementación requiere validación local en los cuatro entornos Windows/Linux × Python 3.12/3.13. La calidad semántica de las propuestas generadas por el modelo debe evaluarse por separado de la validación estructural.
