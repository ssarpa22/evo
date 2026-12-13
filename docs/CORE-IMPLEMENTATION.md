# Implementación del núcleo EVO v0.1

**Rama base:** `feat/evo-core-v0.1`  
**Estado base:** ejecutado localmente en Windows 10 22H2 con Python 3.12.10. La suite base tuvo 6 tests aprobados.  
**Prueba siguiente:** [ChatGPT Assisted Trial](CHATGPT-ASSISTED-TRIAL.md), en una rama separada.

## Qué hace esta versión

El núcleo se implementó con la biblioteca estándar de Python:

- CLI con `init`, `doctor`, `cycle`, `status` e `history`.
- Persistencia en SQLite de ciclos, experimentos, eventos y parámetros activos.
- Benchmark sintético determinista de una política de reintentos.
- Búsqueda acotada de 72 candidatos.
- Aceptación solo cuando la puntuación de un candidato supera la política activa.
- Registro de cada experimento y de la decisión.
- Verificación opcional de un servidor Ollama local mediante `GET /api/tags`.
- Pruebas unitarias con `unittest`, sin dependencias externas.
- Workflow de CI para ejecutar los tests en Windows y Python 3.12.

## Validación local de la versión base

El usuario ejecutó en su notebook:

- Inicialización de EVO y creación de SQLite.
- Diagnóstico del entorno.
- Suite base: **6 tests aprobados**.
- Dos ciclos: el primero aceptó una política mejor en el benchmark sintético; el segundo informó `NO CHANGE`.
- Consulta de estado e historial.

El diagnóstico indicó que el comando Ollama no estaba disponible en PATH y que el servidor local no respondía. La integración de generación todavía no existe.

## Qué demuestra y qué no demuestra

El experimento de reintentos valida una configuración inicial, escenarios sintéticos fijos, parámetros candidatos, una función de puntuación, una decisión y memoria persistente.

**No demuestra que un LLM se haya vuelto más inteligente.** Tampoco demuestra que la política elegida sea adecuada para producción. Solo prueba que EVO puede encontrar y conservar una configuración mejor bajo el objetivo matemático y los escenarios definidos.

## Seguridad y límites

- El motor no genera ni ejecuta código.
- Solo puede cambiar un parámetro JSON validado en SQLite.
- El espacio de búsqueda tiene límites explícitos.
- La comparación es determinista y reproducible.
- El endpoint Ollama consultado es `127.0.0.1`; no se expone el servicio a la red.
- El núcleo funciona aunque Ollama no esté instalado o encendido.
- Las propuestas externas no deben ejecutarse ni aceptarse sin validación independiente.

## Prueba manual en Windows

Desde la carpeta del repositorio:

```powershell
.\.venv\Scripts\python.exe -m evo init
.\.venv\Scripts\python.exe -m evo doctor
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
.\.venv\Scripts\python.exe -m evo history
```

La primera ejecución del benchmark debe encontrar una política mejor que la inicial. En la siguiente ejecución, si no existe una candidata superior, EVO debe informar `NO CHANGE` y mantener la política activa. No cambiar también es una decisión correcta cuando ninguna alternativa demuestra una mejora.

## Siguiente trabajo

1. Validar la primera propuesta asistida por ChatGPT y su suite ampliada.
2. Añadir un contrato de propuesta JSON y un generador mock.
3. Incorporar un adaptador de generación local desacoplado.
4. Crear un laboratorio aislado para cambios de código, con tests y rollback.
5. Recién después, ampliar permisos de experimentación bajo aprobación humana.
