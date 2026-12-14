# EVO

**EVO** es un motor local de experimentación para mejorar software y procesos mediante hipótesis, pruebas y evidencia reproducible. Su principio central es simple: una propuesta no se convierte en una mejora hasta superar criterios definidos antes del experimento.

> **Límite honesto:** EVO no modifica los pesos ni el entrenamiento interno de ChatGPT ni de otros modelos alojados. Puede llegar a mejorar el software que lo rodea —memoria, instrucciones, herramientas, evaluaciones y orquestación— y experimentar con modelos locales. No se atribuye inteligencia ni autonomía que el código todavía no tenga.

## Estado del proyecto

**Implementado en `main` antes de esta rama:** núcleo Python/SQLite, CLI, búsqueda determinista acotada de 72 políticas, validación estricta de entradas, evaluación sobre escenarios sintéticos separados y recuperación manual de ciclos interrumpidos.

**Validación local informada por el usuario el 13-12-2026:** 19 tests aprobados; el primer ciclo mejoró la puntuación holdout y el segundo no encontró una mejora adicional. La prueba de recuperación manual también se ejecutó con éxito. Estos resultados pertenecen a benchmarks sintéticos.

**Integrado en `main` (EVO 0.2):** contrato JSON estricto, recepción idempotente de propuestas, CLI `proposal add/list/show`, finalización transaccional, lock compartido con recuperación y CI Windows/Linux con Python 3.12/3.13. PR #7 validado localmente con 41 tests y CI aprobada en los cuatro entornos.

**EVO 1.0.0 integrado en `main`:** runner interno allowlisted (no ejecuta código de propuestas), evaluación de evidencia pareada, memoria append-only con cadena SHA-256, flujo gobernado y chequeo de release. La suite reportada localmente pasó con 269 tests y el chequeo de release con 6/6 controles. La ejecución de código arbitrario y el aislamiento real a nivel de sistema operativo siguen pendientes y bloqueados por diseño.

**Línea EVO 1.1–2.0 en desarrollo, en PRs apilados #15–#19:** workflows persistentes con auditoría hash-chained; manifiestos de medición y holdout de un solo uso; ejecución del benchmark interno en un proceso hijo con timeout; generación opcional de propuestas con Ollama local; y chequeo de release desde CLI. Estas mejoras todavía no están integradas en `main`; deben validarse y fusionarse en orden.

## EVO 2.2 — Investigación autónoma gobernada (en desarrollo)

EVO 2.2 conecta el escáner estático con generación local basada en evidencia, memoria persistente y un loop de investigación acotado. Antes de enviar hallazgos a Ollama, vuelve a leer cada línea y comprueba su fragmento y SHA-256. El modelo recibe hasta ocho señales verificadas y debe citar al menos una referencia real `ruta.py:línea`; las citas inventadas o ausentes invalidan la propuesta. Un ledger JSONL fuera del repositorio conserva fingerprints, evidencia, borradores y decisiones humanas con una cadena SHA-256 verificable. El loop tiene un máximo de 25 ciclos y no repite una huella de repositorio ya investigada. No modifica código, no ejecuta propuestas ni aprueba, fusiona o despliega. Ver [ciclo de investigación](docs/RESEARCH-CYCLE.md).

## EVO 2.3 — Oportunidades accionables (en desarrollo)

EVO 2.3 agrega una capa determinista de priorización sobre los hallazgos del
escáner. El comando `repo opportunities` devuelve tarjetas ordenadas con
prioridad heurística, categoría, referencia exacta `archivo.py:línea` y una
prueba sugerida para validar cada señal. No llama al modelo, no inicializa
SQLite y no ejecuta ni modifica el repositorio.

```powershell
.\\.venv\\Scripts\\python.exe -m evo repo opportunities --root . --limit 20
```

Los puntajes sirven para ordenar revisiones, no representan probabilidades ni
confirman defectos. La suite y el release-check de esta rama todavía deben
validarse localmente antes de considerar EVO 2.3 listo.

## Qué puede hacer hoy

| Capacidad | Estado |
|---|---|
| Inicializar almacenamiento SQLite | Implementado |
| Ejecutar benchmark sintético determinista | Implementado |
| Evaluar candidatos en un holdout separado | Implementado; holdout fijo y sintético |
| Registrar ciclos, experimentos, eventos y settings | Implementado |
| Recuperar ciclos incompletos | Implementado; manual y con lock de proceso |
| Validar y almacenar propuestas JSON | Implementado en esta rama |
| Evitar propuestas duplicadas por huella SHA-256 | Implementado en esta rama |
| Generar propuestas con Ollama | Implementado en 1.4; loopback local, salida inerte y revisión humana obligatoria |
| Triage determinista y explicable de propuestas | Implementado en esta rama; heurístico |
| Historial inmutable de evaluaciones y decisiones humanas | Implementado en esta rama; SQLite v2 |
| Borradores de planes experimentales con aceptación humana previa | Implementado; SQLite v3; no ejecutables |
| Runner de experimentos | Operación interna allowlisted; puede ejecutarse en proceso hijo con timeout; no es sandbox del SO |
| Evaluación de evidencia pareada | Implementado; resumen descriptivo, sin inferencia estadística |\n| Manifiestos de medición con huellas y protocolo | Implementado en 1.2; SQLite y fingerprints SHA-256 |\n| Separación exploratoria/holdout y reclamo único | Implementado en 1.2; guardrail de aplicación, no seguridad de SO |\n| Worker de proceso separado | Implementado en 1.3; timeout real, entorno reducido, operación allowlisted |\n| Generador de propuestas local y mock | Implementado en 1.4; sin autoalmacenamiento ni autoaprobación |\n| Comando de chequeo de release | Implementado en 2.0; `evo release-check` no requiere inicializar la DB |
| Memoria de evidencia append-only | Implementado; SQLite y cadena SHA-256 verificable, no inviolable |
| Orquestación con aprobación humana | Implementado; máquina de estados explícita, sin scheduler ni ejecución automática |
| Chequeo de release 2.0.0 | Implementado; API y CLI de contratos locales, no certificación de seguridad |
| Workflow persistente que enlaza propuesta, revisión, aceptación y plan | Implementado en 1.1; SQLite |
| Historial de transiciones append-only con cadena SHA-256 | Implementado en 1.1; verificable, no inviolable |
| Exportar/importar workflows | Implementado en 1.1; requiere los registros fuente locales |
| Verificar existencia/calidad de referencias de evidencia externas | Pendiente; hoy se almacenan como identificadores opacos |
| Redactar un parche mínimo con Ollama local | Implementado en esta rama; borrador inerte, con hash y evidencia exacta | Aplicar un parche revisado a candidate | Implementado en esta rama; requiere `--approve`, backup y auditoría | Ejecutar tests arbitrarios del proyecto automáticamente | No implementado; requiere sandbox OS-level y autorización separada |
| Integrar cambios o desplegar automáticamente | No implementado |

## Arquitectura de mejora

1. **Generador:** una persona, ChatGPT, un modelo local o un generador determinista formula ideas.
2. **Contrato:** EVO valida estructura, tipos, límites y procedencia. El contenido se trata como dato no confiable.
3. **Memoria:** guarda propuesta, huella, estado y eventos de auditoría.
4. **Evaluador:** aplica una rúbrica léxica versionada; cada snapshot puede persistirse sin sobrescribir evaluaciones anteriores. No demuestra mérito técnico.
5. **Laboratorio:** hoy ejecuta solo el benchmark interno allowlisted en un proceso hijo; el sandbox OS-level para código arbitrario sigue pendiente.
6. **Control humano:** integración de código, permisos, dependencias, red y acciones externas requieren aprobación.

El generador nunca decide si su propia propuesta se acepta. Ver [Arquitectura](docs/ARCHITECTURE.md), [Contrato de propuestas](docs/PROPOSAL-CONTRACT.md), [Evaluación de propuestas](docs/PROPOSAL-EVALUATION.md) y [Ciclo experimental](docs/EXPERIMENT-LOOP.md).

## Instalación y ejecución en Windows

Requiere Python 3.12 o posterior. Desde la carpeta del repositorio:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m evo init
.\.venv\Scripts\python.exe -m evo doctor
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
.\.venv\Scripts\python.exe -m evo history
```

Si el entorno virtual ya existe, no hace falta recrearlo. No es necesario activar el entorno: invocar directamente su ejecutable evita problemas de políticas de PowerShell.

Los datos se guardan en `%LOCALAPPDATA%\EVO` en Windows, fuera del repositorio. Para pruebas se recomienda usar `--home` con una carpeta temporal y no tocar la base habitual.

Al actualizar desde una versión anterior, ejecutá `evo init` una vez para aplicar las migraciones SQLite antes de usar los nuevos comandos.

## Recibir una propuesta

Crear un archivo JSON siguiendo el contrato documentado en [docs/PROPOSAL-CONTRACT.md](docs/PROPOSAL-CONTRACT.md). Luego:

```powershell
.\.venv\Scripts\python.exe -m evo proposal add --file .\proposal.json
.\.venv\Scripts\python.exe -m evo proposal list
.\.venv\Scripts\python.exe -m evo proposal show ID_DE_PROPUESTA
```

La entrada se limita a 64 KiB, rechaza claves duplicadas, campos desconocidos, valores no finitos y tipos incorrectos. Las propuestas equivalentes se deduplican por SHA-256. Su estado inicial es `received`; no se ejecuta código ni se modifica la configuración activa.

Evaluar y guardar el historial:

```powershell
.\.venv\Scripts\python.exe -m evo proposal evaluate ID_DE_PROPUESTA
.\.venv\Scripts\python.exe -m evo proposal review ID_DE_PROPUESTA
.\.venv\Scripts\python.exe -m evo proposal reviews ID_DE_PROPUESTA
```

Registrar una decisión humana (requiere una evaluación persistida):

```powershell
.\.venv\Scripts\python.exe -m evo proposal decide ID_DE_PROPUESTA revise --actor "tu usuario" --rationale "Falta una prueba de rollback medible."
.\.venv\Scripts\python.exe -m evo proposal decisions ID_DE_PROPUESTA
```

Las decisiones válidas son `accept`, `reject` y `revise`. `accept` significa únicamente que una persona considera que puede pasar a diseño de experimento; no ejecuta ni integra cambios. Los snapshots y decisiones se conservan como registros inmutables.

Crear y consultar un borrador de experimento (solo después de la decisión humana `accept`):

```powershell
.\.venv\Scripts\python.exe -m evo proposal plan ID_DE_PROPUESTA
.\.venv\Scripts\python.exe -m evo proposal plans ID_DE_PROPUESTA
```

El plan no inventa métricas, umbrales ni límites de recursos: deja esos campos pendientes, exige revisión humana y marca `execution_authorized: false`. No crea worktrees ni ejecuta comandos.



## Workflows persistentes (EVO 1.1)

Después de recibir, revisar, aceptar humanamente una propuesta y crear su plan:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow start ID_DE_PROPUESTA
.\\.venv\\Scripts\\python.exe -m evo workflow list
.\\.venv\\Scripts\\python.exe -m evo workflow show ID_DE_WORKFLOW
```

El workflow se crea en estado `planned` porque ya referencia una decisión humana aceptada y un plan no ejecutable. Para aprobar explícitamente:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW approved --actor "tu usuario" --rationale "Revisé el plan y sus límites." --human-approval
```

Para completar, exige una referencia a evidencia:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW completed --actor "tu usuario" --rationale "Revisé los resultados." --evidence-ref "evidence-record:IDENTIFICADOR"
.\\.venv\\Scripts\\python.exe -m evo workflow verify ID_DE_WORKFLOW
```

Las transiciones se guardan atómicamente con su evento hash-chained. Al reiniciar, `workflow show` recupera el último estado confirmado. Las referencias de evidencia todavía son opacas: no se comprueba que el registro exista ni su calidad. Exportar/importar conserva el workflow, pero el destino debe tener los mismos registros fuente (propuesta, revisión, decisión y plan). Ver [EVO 1.1](docs/releases/EVO-1.1.md).

## Protocolos de medición y holdout (EVO 1.2)

EVO 1.2 incorpora manifiestos inmutables de benchmark y una registry SQLite para separar datasets exploratorios de holdout. Los manifiestos incluyen métrica, unidad, dirección, huellas de workload/entorno/dataset, revisiones baseline/candidate, repeticiones, warmups y seed. Su fingerprint SHA-256 cambia ante cualquier cambio del protocolo.

La registry permite reclamar un holdout una sola vez por dataset y rechaza el uso de manifiestos exploratorios como evidencia de aceptación. También ofrece resúmenes pareados descriptivos con mediana, cuartiles, MAD y wins/losses/ties. No calcula significancia estadística ni demuestra causalidad. Las huellas son aportadas por quien llama a la API; la registry no almacena los datasets ni es una barrera de seguridad frente a acceso directo a SQLite. Ver [protocolo de medición](docs/MEASUREMENT-PROTOCOL.md) y [EVO 1.2](docs/releases/EVO-1.2.md).

## Worker en proceso separado (EVO 1.3)

El benchmark interno allowlisted puede ejecutarse mediante `run_in_worker()` en un proceso Python hijo. El padre usa un comando fijo sin shell, envía JSON por stdin, limita el entorno heredado, valida la respuesta y aplica un timeout real de pared. No ejecuta código de propuestas. **No es un sandbox del sistema operativo**: todavía no deshabilita red ni aplica cuotas de memoria/CPU o permisos de filesystem. Ver [worker acotado](docs/BOUNDED-WORKER.md).

## Generación local de propuestas (EVO 1.4)

EVO incluye un proveedor mock determinista y un adaptador opcional para Ollama local. El adaptador acepta únicamente HTTP en loopback numérico, deshabilita redirects y proxies, limita timeout y tamaño de respuesta, y valida la salida con el contrato JSON estricto. La propuesta generada queda en memoria: no se guarda ni se aprueba automáticamente. Ver [generación local](docs/LOCAL-GENERATION.md).

## Generación local de propuestas (EVO 1.4)

Podés generar un borrador sin inicializar la base de datos:

```powershell
.\.venv\Scripts\python.exe -m evo proposal generate --problem "La validación repetida consume tiempo."
.\.venv\Scripts\python.exe -m evo proposal generate --provider ollama --model qwen2.5:3b --problem "La validación repetida consume tiempo."
```

El proveedor mock funciona offline. Ollama es opcional y solo admite HTTP en loopback numérico; deshabilita proxies y redirects. La salida se valida, pero queda en memoria y no se guarda ni se aprueba automáticamente. Para persistirla, revisala y pasala explícitamente por `proposal add`. Ver [generación local](docs/LOCAL-GENERATION.md).

## EVO 2.0: chequeo de release

Desde cualquier carpeta del repositorio, sin inicializar la base de datos:

```powershell
.\.venv\Scripts\python.exe -m evo release-check
```

El comando ejecuta probes locales de contratos, workflow persistente, ledger, medición, worker y generación mock. Devuelve JSON y código de salida 0 solo si todos pasan. No es una auditoría de seguridad ni una certificación de producción.

## Recuperar ciclos interrumpidos

Si EVO se cerró abruptamente, puede quedar un ciclo en estado `running`. Ejecutar:

```powershell
.\.venv\Scripts\python.exe -m evo recover
.\.venv\Scripts\python.exe -m evo status
```

La recuperación usa el mismo lock de sistema operativo que el motor. Si hay un ciclo activo, se niega a ejecutarse. El lock se libera automáticamente si el proceso termina o se cierra abruptamente. La recuperación no inventa métricas ni crea experimentos faltantes.

## Rendimiento y equipo inicial

El equipo relevado tiene Intel Core i7-7500U (2 núcleos/4 hilos), 15,92 GB RAM e Intel HD Graphics 620. El núcleo usa solo la biblioteca estándar; no necesita inferencia local para funcionar. La inferencia todavía no fue medida. Ver [hardware](docs/HARDWARE-BASELINE.md).

EVO debe priorizar ciclos útiles, acotados y activados por eventos, no inferencia permanente. No se recomienda ejecutar varios modelos simultáneamente en este equipo.

## Evaluación: qué significan los números

El benchmark de reintentos selecciona candidatos con escenarios sintéticos de optimización y usa un conjunto holdout separado para aceptar o rechazar. Esta separación evita que la métrica de selección sea también la única evidencia de aceptación, pero no elimina el sobreajuste a un holdout fijo ni demuestra rendimiento en producción.

Los puntajes no miden inteligencia, calidad general de software ni éxito comercial. Cada nuevo dominio necesitará su propio conjunto de tareas, métricas, línea base y evaluación independiente.

## Seguridad

- Las propuestas son datos no confiables, nunca instrucciones ejecutables.
- No hay `eval`, `exec`, shell de propuestas ni carga dinámica de módulos.
- Ninguna propuesta puede modificar archivos del repositorio.
- Los cambios de código futuros deben ejecutarse en un laboratorio aislado y ser aprobados por una persona.
- No se habilitan despliegues, compras, gastos, publicación, acceso a secretos ni servicios expuestos a internet.
- Ollama, cuando se integre, será opcional y local; no se expondrá a la red.

**EVO no debe afirmar que mejoró: debe demostrarlo.**


## Comparar una versión base con una candidata

EVO puede preparar dos copias verificadas del repositorio y compararlas:

```powershell
.\.venv\Scripts\python.exe -m evo repo prepare --root .
```

El comando devuelve las rutas de `baseline` y `candidate`. Editá solamente
la copia candidata y compará ambas:

```powershell
.\.venv\Scripts\python.exe -m evo repo compare --baseline "RUTA_BASELINE" --candidate "RUTA_CANDIDATE"
```

El informe incluye fingerprints, inventario, hallazgos agregados/eliminados y
cambios en señales de error/advertencia. Se guarda en
`%LOCALAPPDATA%\EVO\lab-runs` (o en la carpeta indicada por `--home`).
Ambos escaneos deben ser completos. No se ejecuta código ni se modifican las
carpetas de entrada. Una reducción de señales estáticas no prueba que el
comportamiento se conserve ni que el programa sea más rápido; el informe
marca explícitamente la validación conductual como pendiente.


Para avanzar desde una oportunidad detectada hasta un parche concreto, podés pedirle a Ollama que redacte un reemplazo mínimo sobre una línea de evidencia de la copia candidata:

```powershell
.\\.venv\\Scripts\\python.exe -m evo repo draft-patch --workspace "RUTA_WORKSPACE_JSON" --path "evo/archivo.py" --line 77 --problem "Reducir el manejo excesivamente amplio de excepciones sin ocultar errores inesperados."
```

El generador usa únicamente Ollama local, fija ruta y SHA-256 del archivo, exige que el texto anterior exista una sola vez dentro de la ventana de evidencia y rechaza cambios que rompan la sintaxis Python. Guarda un JSON inerte en `lab-runs`: no modifica baseline, candidate ni el repositorio original. Revisá el parche y aplicalo por separado con `repo apply --approve`. La generación no equivale a validar comportamiento.

Para aplicar un cambio revisado únicamente en `candidate`, EVO admite un
parche JSON estricto con hash previo y reemplazo exacto. Requiere aprobación
explícita con `repo apply --approve`, guarda backup e informe fuera del
workspace y nunca ejecuta el código modificado. Ver
[el flujo de comparación y parches](docs/ISOLATED-REPOSITORY-COMPARISON.md).


## Validar pruebas de una candidata

Si confiás en el repositorio y sus tests, podés ejecutar el descubrimiento fijo de `unittest` exclusivamente sobre la copia candidata:

```powershell
.\.venv\Scripts\python.exe -m evo repo validate --workspace "RUTA_WORKSPACE_JSON" --approve-execution --timeout 60
```

La aprobación es obligatoria en cada ejecución. EVO limita el tiempo y la salida, registra logs y resultado fuera del workspace y no acepta comandos del modelo. **No es un sandbox:** los tests ejecutan código arbitrario con los permisos del usuario y pueden acceder a red, procesos y archivos del equipo. No lo uses con repositorios no confiables. Para esos casos hace falta una VM o sandbox del sistema operativo.


### Comparar tests entre baseline y candidata

Después de preparar el workspace, el comando \`repo validate-pair\` ejecuta el mismo descubrimiento \`unittest\` en ambas copias y guarda un informe comparativo. Requiere aprobación explícita:

\`\`\`powershell
python -m evo repo validate-pair --workspace RUTA\\workspace.json --approve-execution
\`\`\`

El timeout se aplica por copia. El resultado solo compara pass/fail; no demuestra mejora funcional ni de rendimiento. Los tests del repositorio se ejecutan con los permisos del usuario: **no es un sandbox del sistema operativo**. Usalo únicamente con repositorios confiables.


## Documentación del flujo EVO 2.3

El recorrido completo —preparación, priorización, generación con Ollama, revisión del parche, aplicación aprobada y validación pareada— está documentado en [EVO 2.3: flujo de oportunidades y experimentos](docs/EVO-2.3-EXPERIMENT-WORKFLOW.md).

### Ejecutar un experimento completo sobre la candidata

Después de generar y revisar un parche con `repo draft-opportunity`, podés ejecutar el flujo completo:

```powershell
.\.venv\Scripts\python.exe -m evo repo experiment --workspace "PATH_TO_WORKSPACE_JSON" --patch "PATH_TO_REVIEWED_PATCH.json" --approve-patch --approve-execution --timeout 60
```

El comando aplica el parche solo a la candidata, conserva un backup, compara señales estáticas y ejecuta el mismo protocolo `unittest` en baseline y candidata. Las dos aprobaciones son obligatorias. Los tests se ejecutan con los permisos del usuario: **no es un sandbox**. El informe combinado queda en `--home\lab-runs`; no hay rollback automático, merge ni deploy.
