# Implementación del núcleo EVO

**Estado:** histórico actualizado a la arquitectura integrada hasta PR #6. Para el estado actual de propuestas y cambios de integridad, consultar [Auditoría integral](IMPLEMENTATION-AUDIT.md).

## Núcleo integrado en main

- Python 3.12+ y biblioteca estándar.
- CLI: `init`, `doctor`, `cycle`, `status`, `history`, `recover`.
- SQLite para ciclos, experimentos, eventos y settings.
- Benchmark sintético de política de reintentos.
- Búsqueda acotada de 72 candidatos.
- Validación estricta de políticas y escenarios.
- Evaluación holdout separada de la selección.
- Recuperación manual de ciclos interrumpidos.
- Tests `unittest` y GitHub Actions en Windows/Python 3.12.

## Desarrollo 0.2 en rama separada

- Contrato JSON v1 para recibir propuestas.
- Persistencia idempotente por huella SHA-256.
- CLI `proposal add/list/show`.
- Lock de sistema operativo para ciclo/recuperación.
- Finalización atómica de experimento, setting, ciclo y evento.
- CI ampliada a Windows/Linux y Python 3.12/3.13.

Estos cambios no se consideran integrados hasta que la rama supere CI, validación local y revisión.

## Límites

- El benchmark es sintético; no mide producción.
- El holdout fijo puede contaminarse si se consulta repetidamente.
- Las propuestas se validan estructuralmente, no por su verdad o utilidad.
- Ollama solo tiene health check `GET /api/tags`; no hay generación `/api/chat`.
- No hay sandbox, ejecución de código, comparación de diffs, rollback ni scheduler.
- No se modifica el código fuente de EVO durante los ciclos de optimización actuales.

## Reproducir

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
```

Para probar propuestas, seguir [Contrato de propuestas](PROPOSAL-CONTRACT.md). No usar la base habitual para pruebas destructivas; crear un directorio temporal con `--home`.
