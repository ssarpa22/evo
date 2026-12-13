# Evaluación determinista de propuestas

**Rúbrica:** 1.1  
**Estado:** rúbrica de triage implementada; la salida puede consultarse sin persistir o guardarse como snapshot inmutable. No aprueba ni ejecuta propuestas.

## Uso

\`\`\`powershell
.\\.venv\\Scripts\\python.exe -m evo proposal evaluate ID_DE_PROPUESTA
\`\`\`

El comando `evaluate` devuelve JSON con puntuación de 0 a 100, clasificación, dimensiones, pesos, advertencias y limitaciones, sin escribir historial. `review` calcula la misma rúbrica y persiste un snapshot identificado por propuesta, huella y versión. Repetir una revisión con la misma identidad devuelve el registro existente en vez de duplicarlo.

```powershell
.\.venv\Scripts\python.exe -m evo proposal review ID_DE_PROPUESTA
.\.venv\Scripts\python.exe -m evo proposal reviews ID_DE_PROPUESTA
```

Los snapshots conservan el resultado completo y la fecha. Una nueva versión de rúbrica puede producir un snapshot separado; no sobrescribe la versión anterior. Los borradores de planes también tienen versión propia (`plan_version`): una versión nueva agrega otro snapshot en vez de modificar el anterior.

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

La rúbrica es determinista y explicable, pero deliberadamente simple: usa señales léxicas, longitudes y patrones de texto. No entiende el dominio, no comprueba causalidad, no verifica hechos, no estima el impacto real y puede puntuar mal propuestas bien redactadas o en otros idiomas. Las señales de riesgo no sustituyen una auditoría de seguridad. La versión 1.1 amplía la detección léxica a lenguaje de ejecución y operaciones destructivas en el cambio propuesto, los pasos de validación y los riesgos; puede generar falsos positivos y sigue sin ser un sandbox.

Un puntaje alto no equivale a mérito técnico demostrado. La evaluación semántica asistida por modelo sigue pendiente; el plan experimental actual es un borrador estructurado, no un ejecutor. La memoria de decisiones se registra por separado: requiere actor y justificación, exige al menos una revisión persistida y se asocia a la revisión más reciente. Los valores permitidos son `accept`, `reject` y `revise`. Cada decisión se agrega al historial; no modifica la propuesta ni concede permisos. La versión de rúbrica forma parte del resultado porque cambiar heurísticas puede cambiar los puntajes.

## Plan experimental (borrador)

Después de una decisión humana `accept`, `proposal plan ID` crea un borrador persistente e inmutable. `proposal plans ID` muestra el historial. El plan queda vinculado a la huella de la propuesta, al snapshot de revisión y a la decisión humana que lo habilitó.

El borrador conserva hipótesis, alcance, cambio propuesto, validaciones y riesgos. No inventa una métrica, unidad, baseline, umbral de éxito, umbral de regresión, duración ni memoria: esos campos quedan `null` y aparecen como requisitos pendientes. El presupuesto mantiene un solo proceso máximo y acceso de red deshabilitado como valores conservadores, pero el límite de memoria y duración requiere definición humana.

El plan incluye rollback obligatorio, pasos de aprobación y `execution_authorized: false`. No crea un workspace, no ejecuta comandos, no modifica código ni altera el estado de la propuesta. Un laboratorio aislado con límites verificables todavía debe implementarse antes de cualquier experimento ejecutable.
