# Evaluación determinista de propuestas

**Rúbrica:** 1.0  
**Estado:** implementada como triage de solo lectura. No aprueba ni ejecuta propuestas.

## Uso

\`\`\`powershell
.\\.venv\\Scripts\\python.exe -m evo proposal evaluate ID_DE_PROPUESTA
\`\`\`

El comando devuelve JSON con una puntuación de 0 a 100, clasificación, dimensiones, pesos, advertencias y limitaciones. No modifica la propuesta, su estado, la configuración activa ni el historial de experimentos.

## Dimensiones y pesos

| Dimensión | Peso | Señales observadas |
|---|---:|---|
| Especificidad del problema | 20 | Extensión y señales explícitas de medición |
| Hipótesis causal | 20 | Mecanismo expresado y señales medibles |
| Alcance del cambio | 15 | Acción concreta y descripción acotada |
| Calidad de validación | 30 | Pasos múltiples, observables y medibles |
| Tratamiento de riesgos | 15 | Riesgos concretos y lenguaje de mitigación |

Cada dimensión recibe de 0 a 4 puntos. La puntuación total pondera esas dimensiones. Los pesos y la versión se incluyen en cada resultado para permitir auditorías y comparaciones dentro de la misma versión.

## Interpretación

- \`weak\`: menos de 45 puntos.
- \`needs_revision\`: de 45 a 69 puntos.
- \`promising\`: 70 puntos o más.
- \`experiment_candidate\`: solo se marca cuando la puntuación es al menos 70, la validación alcanza el umbral mínimo y el cambio no contiene términos de ejecución que requieran revisión de seguridad.

\`experiment_candidate\` significa únicamente que la propuesta merece pasar a revisión humana y diseño de experimento. No cambia el estado \`received\`, no crea un experimento, no ejecuta código y no concede permisos.

## Limitaciones conocidas

La rúbrica es determinista y explicable, pero deliberadamente simple: usa señales léxicas, longitudes y patrones de texto. No entiende el dominio, no comprueba causalidad, no verifica hechos, no estima el impacto real y puede puntuar mal propuestas bien redactadas o en otros idiomas. Las señales de riesgo no sustituyen una auditoría de seguridad.

Un puntaje alto no equivale a mérito técnico demostrado. La evaluación semántica asistida por modelo, la memoria de decisiones y la planificación experimental son etapas futuras. La versión de rúbrica forma parte del resultado porque cambiar heurísticas puede cambiar los puntajes.
