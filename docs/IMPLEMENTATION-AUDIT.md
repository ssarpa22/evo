# Auditoría integral de EVO

**Fecha de revisión:** 13 de diciembre de 2026  
**Repositorio:** `ssarpa22/evo`  
**Base revisada:** `main` después del PR #6  
**Alcance:** inventario de código, persistencia, motor, CLI, pruebas, CI y documentación. Los cambios descritos como «esta rama» pertenecen a `feat/proposal-intake-and-repository-hardening` y requieren CI y validación local antes de integrarse.

## Resumen ejecutivo

EVO es un prototipo local de experimentación determinista, no un agente autónomo. El núcleo inicial funciona en el equipo relevado y ya cuenta con evaluación holdout. La revisión encontró dos riesgos de fiabilidad importantes en el flujo de experimentos: escrituras del resultado repartidas en varias transacciones y ausencia de exclusión mutua entre un ciclo activo y la recuperación. También detectó documentación histórica que describía como pendientes funcionalidades que ya estaban integradas.

Esta rama aborda esos puntos y añade el primer canal real de entrada de hipótesis: un contrato JSON estricto y persistencia idempotente. Esto permite que ChatGPT proponga ideas manualmente sin instalar Ollama y sin conceder ejecución de código.

## Inventario de base

| Área | Implementado en main | Límites |
|---|---|---|
| Python/CLI | `init`, `doctor`, `cycle`, `status`, `history`, `recover` | Sin scheduler ni agente |
| SQLite | Ciclos, experimentos, eventos, settings | Sin backup automatizado |
| Benchmark | Búsqueda determinista de 72 políticas | Dominio sintético de reintentos |
| Evaluación | Optimización y holdout separados | Holdout fijo, pequeño y sintético |
| Validación | Tipos, rangos y finitud para políticas/escenarios | No mide calidad de propuestas |
| Ollama | Diagnóstico de `/api/tags` | No implementa generación `/api/chat` |
| Recuperación | Recuperación manual de ciclos abiertos | En main no compartía lock con el motor |
| Propuestas | No implementado | Se incorpora en esta rama |
| Sandbox | No implementado | No ejecutar código propuesto |
| Observabilidad | Doctor básico | No mide temperatura, CPU/RAM por experimento |

## Hallazgos prioritarios

### P0 — Persistencia parcial del resultado

**Hallazgo en main:** el motor actualizaba la política activa, insertaba el experimento, finalizaba el ciclo y registraba el evento en transacciones distintas. Un fallo intermedio podía dejar un estado parcialmente actualizado.

**Cambio en esta rama:** `complete_experiment_cycle` guarda experimento, setting activo, finalización y evento dentro de una transacción. Si una escritura falla, se revierte el conjunto. Se agrega una prueba que fuerza un fallo de auditoría y verifica rollback.

### P0 — Recuperación concurrente con ciclo activo

**Hallazgo en main:** `recover_interrupted_cycles` marcaba todos los ciclos `running`; la advertencia de la CLI no impedía que se ejecutara durante un ciclo real.

**Cambio en esta rama:** lock de archivo a nivel del sistema operativo compartido por el motor y la recuperación. La segunda operación falla rápido. El lock se libera al cerrarse el proceso. Hay prueba de exclusión mutua.

### P1 — Ausencia de canal estructurado para hipótesis

**Hallazgo en main:** las propuestas de ChatGPT se describían en documentación, pero no había un esquema ni una interfaz de recepción dentro de EVO.

**Cambio en esta rama:** contrato v1 estricto, límite 64 KiB, claves exactas, rechazo de duplicados y constantes no estándar, validación de tipos/longitudes, huella SHA-256 y persistencia SQLite idempotente. CLI `proposal add/list/show`. No evalúa la verdad ni ejecuta la propuesta.

### P1 — Cobertura y CI estrechas

**Hallazgo en main:** workflow limitado a Windows y Python 3.12.

**Cambio en esta rama:** matriz Windows/Linux y Python 3.12/3.13, compilación previa y timeout. Se amplían tests de contrato, persistencia, rollback, lock y fallos cerrados.

### P1 — Documentación desincronizada

**Hallazgo en main:** `CORE-IMPLEMENTATION.md` y `CHATGPT-ASSISTED-TRIAL.md` todavía indicaban que PR #2 estaba abierto y que las pruebas ampliadas estaban pendientes. Otras páginas no distinguían siempre claramente la base integrada de funcionalidades futuras.

**Cambio en esta rama:** documentación consolidada con estados verificables, contrato de propuestas, garantías del ciclo experimental y límites explícitos.

## Estado de evidencia

- El usuario ejecutó localmente 19 tests en main antes de esta rama.
- El usuario ejecutó la recuperación manual con un ciclo simulado y obtuvo `Recovered cycles: 1`, `Interrupted cycles: 1`.
- Los cambios de esta rama aún no tienen evidencia local del usuario ni resultado final de CI en el momento de escribir esta auditoría.
- No afirmar 33 tests aprobados hasta que la matriz CI y la prueba local finalicen.

## Riesgos pendientes

1. El benchmark de reintentos y su holdout son sintéticos; el holdout fijo puede contaminarse por uso repetido.
2. Las propuestas se validan estructuralmente, no semánticamente.
3. El sistema todavía no compara diffs ni ejecuta pruebas de código candidato en sandbox.
4. No hay backup automatizado ni política de retención de base.
5. No hay monitor de temperatura/CPU/RAM por experimento.
6. Ollama solo se consulta para disponibilidad y modelos; no genera texto.
7. La recepción de propuestas conserva texto no confiable; cualquier interfaz futura debe mostrarlo como datos y escapar contenido.
8. La base usa creación idempotente de tablas; una estrategia de migraciones versionadas deberá ampliarse antes de cambios de esquema más complejos.

## Próximas prioridades

1. Validar esta rama en CI y en la notebook.
2. Añadir revisión/evaluación de propuestas sin ejecutar código.
3. Crear generador mock para probar el ciclo sin LLM.
4. Añadir exportación/backup verificable de SQLite.
5. Versionar datasets y métricas; introducir holdout final no consultado en búsqueda.
6. Medir eficiencia con tareas reales y límites de hardware.
7. Diseñar sandbox con lista permitida de comandos, timeout, límites y rollback.
8. Integrar Ollama como proveedor opcional de generación, no como autoridad de aceptación.

## Criterio rector

Acelerar EVO significa reducir el tiempo y el desperdicio entre hipótesis y evidencia, manteniendo baja la tasa de regresiones. No significa maximizar la cantidad de cambios, inferencias o ciclos. El generador propone; la validación y la evidencia deciden; una persona mantiene el control de integración.
