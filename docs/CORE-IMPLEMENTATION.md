# Implementación del núcleo EVO v0.1

**Rama:** `feat/evo-core-v0.1`  
**Estado:** código inicial publicado; falta ejecutar la batería en la notebook y revisar los resultados de CI.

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

## Qué demuestra y qué no demuestra

El experimento de reintentos sirve para validar el mecanismo completo de optimización: hay una configuración inicial, una colección fija de escenarios sintéticos, parámetros candidatos, una función de puntuación, una decisión y memoria persistente.

**No demuestra que un LLM se haya vuelto más inteligente.** Tampoco demuestra que la política elegida sea adecuada para producción. Solo prueba que EVO puede encontrar y conservar una configuración mejor bajo el objetivo matemático y los escenarios definidos.

El valor del primer prototipo es validar el andamiaje de experimentación antes de permitir que un modelo proponga cambios de código.

## Seguridad y límites

- El motor no genera ni ejecuta código.
- Solo puede cambiar un parámetro JSON validado en SQLite.
- El espacio de búsqueda tiene límites explícitos.
- La comparación es determinista y reproducible.
- El endpoint Ollama consultado es `127.0.0.1`; no se expone el servicio a la red.
- El núcleo funciona aunque Ollama no esté instalado o encendido.
- Los tests deben pasar antes de considerar estable esta versión.

## Prueba manual en Windows

Desde la carpeta del repositorio:

```powershell
.\\.venv\\Scripts\\python.exe -m evo init
.\\.venv\\Scripts\\python.exe -m evo doctor
.\\.venv\\Scripts\\python.exe -m unittest discover -v
.\\.venv\\Scripts\\python.exe -m evo cycle --count 2
.\\.venv\\Scripts\\python.exe -m evo status
.\\.venv\\Scripts\\python.exe -m evo history
```

Se espera que el primer ciclo encuentre una política con mejor puntuación que la inicial y la guarde. Al repetir el ciclo, si ya no hay una candidata superior, EVO debe informar `NO CHANGE` y mantener la política activa. Esto es deliberado: no cambiar también es una decisión correcta cuando ninguna alternativa demuestra una mejora.

## Siguiente trabajo

1. Ejecutar tests y comandos en la notebook y registrar resultados reales.
2. Añadir pruebas para fallos de almacenamiento y ciclos interrumpidos.
3. Incorporar una interfaz de modelo local que solo proponga hipótesis estructuradas.
4. Crear laboratorio aislado para cambios de código, con tests y rollback.
5. Recién después, ampliar los permisos del motor de experimentos.
