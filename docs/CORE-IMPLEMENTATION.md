# Implementación del núcleo EVO v0.1

**Base de implementación:** rama `feat/evo-core-v0.1`.  
**Validación local reportada:** Windows 10 22H2, Python 3.12.10; seis tests base aprobados y dos ciclos del benchmark ejecutados.  
**Estado de la prueba ampliada:** ver [ChatGPT Assisted Trial](CHATGPT-ASSISTED-TRIAL.md); el PR #2 permanece abierto en borrador y no debe tratarse como integrado.

## Funcionalidad implementada

El núcleo usa la biblioteca estándar de Python:

- CLI: `init`, `doctor`, `cycle`, `status`, `history`.
- SQLite: tablas para ciclos, experimentos, eventos y settings.
- Benchmark determinista de política de reintentos con escenarios sintéticos fijos.
- Búsqueda acotada de 72 candidatos.
- Persistencia de la política cuando su puntuación supera la línea base.
- Registro de métricas y decisión.
- Diagnóstico opcional de Ollama mediante `GET /api/tags`.
- Tests `unittest` y workflow de GitHub Actions para Windows/Python 3.12.

## Lo que no está implementado

- No existe generación de hipótesis dentro de EVO.
- No existe conexión a `/api/chat` ni inferencia local.
- No existe monitor de CPU, RAM o temperatura.
- No existe sandbox para editar o ejecutar código candidato.
- No existe comparación de worktrees, integración automática ni rollback.
- No existe scheduler de ciclos autónomos.

El health check de Ollama no debe confundirse con un adaptador de generación.

## Resultado local del prototipo

El usuario informó que inicializó la base, ejecutó el diagnóstico y completó seis tests. En dos ciclos, el primero aceptó una política mejor bajo el benchmark sintético y el segundo devolvió `NO CHANGE`.

La primera mejora es relativa a la función matemática y al conjunto de escenarios fijos. No demuestra que la política sea óptima para tráfico real, ni que EVO haya mejorado su inteligencia.

## Límites y riesgos conocidos

1. La validación endurecida de `RetryPolicy` está en la rama de prueba asistida, no en la base v0.1.
2. Los objetos `Scenario` no tienen todavía validación estricta de tipos y finitud. En particular, `NaN` puede evadir comparaciones de rango; conviene corregirlo con tests.
3. La base de datos registra estados de ciclo, pero aún no tiene recuperación específica de ciclos que queden en estado `running` tras un cierre abrupto.
4. El motor registra un resultado de benchmark, no un diff de código ni un artefacto de ejecución aislada.
5. El diagnóstico de Ollama acepta una URL base como argumento; el valor predeterminado apunta a loopback. No debe cambiarse a un host remoto sin una decisión explícita de seguridad.

## Comandos de reproducción

Desde la raíz del repositorio en PowerShell:

```powershell
.\.venv\Scripts\python.exe -m evo init
.\.venv\Scripts\python.exe -m evo doctor
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
.\.venv\Scripts\python.exe -m evo history
```

La base de datos se almacena en el directorio de datos del usuario, no en el repositorio. No borrar esa carpeta para repetir una prueba sin antes respaldarla: el estado persistido afecta a la línea base del siguiente ciclo.

## Siguiente paso recomendado

Antes de conectar un LLM, completar el validador de escenarios y las pruebas de recuperación SQLite. Después definir un contrato JSON versionado y un generador mock. Esto permite probar el ciclo de propuestas sin depender de la disponibilidad, latencia o formato de salida de un modelo.
