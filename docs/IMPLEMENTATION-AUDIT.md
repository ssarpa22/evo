# Auditoría de implementación y brechas

**Fecha:** 13 de diciembre de 2026  
**Alcance:** revisión estática de `main` después de integrar la validación holdout y prueba local reportada por el usuario.

## Resumen ejecutivo

EVO tiene un núcleo determinista pequeño y reproducible. La ejecución local ampliada confirmó 19 tests aprobados y dos ciclos persistidos. Todavía no es un agente autónomo ni un sistema que modifique su propio código.

## Evidencia comprobada

| Área | Estado actual | Límite |
|---|---|---|
| CLI | `init`, `doctor`, `cycle`, `status`, `history`; recuperación manual en esta rama | No es un orquestador de agentes |
| SQLite | Ciclos, experimentos, eventos y settings | No hay memoria semántica ni propuestas |
| Optimización | Búsqueda de 72 políticas | No mejora código ni modelos |
| Evaluación | Escenarios sintéticos separados para selección y holdout | No demuestra rendimiento de producción |
| Ollama | Health check de `/api/tags` | No genera texto ni integra un LLM |
| Tests | 19 tests aprobados localmente por el usuario y CI previo de Windows/Python 3.12 | Aún no cubren sandbox, rollback ni autonomía |

## Hallazgos y acciones

### P0 — Validación de escenarios

**Estado:** integrado en `main`; CI Windows/Python 3.12 aprobado.

La validación estricta de políticas y escenarios rechaza booleanos, tipos incorrectos, `NaN`, infinitos y rangos inválidos. Los pesos se normalizan para evitar overflow.

### P1 — Evaluación independiente

**Estado:** integrado en `main` y validado localmente el 13 de diciembre de 2026.

Los candidatos se clasifican usando únicamente escenarios de optimización. El motor acepta solo si el puntaje mejora en un conjunto holdout separado. En la prueba local, el primer ciclo mejoró el puntaje holdout de 84.584444 a 94.658794; el segundo no encontró una mejora adicional.

**Límite:** ambos conjuntos son sintéticos, pequeños y definidos manualmente. Esta evidencia no demuestra generalización a tráfico real.

### P1 — Ciclos interrumpidos

Un cierre abrupto puede dejar ciclos en estado `running`. La recuperación manual implementada en esta rama marca esos ciclos como `interrupted`, conserva el historial y registra un evento en la misma transacción SQLite.

La recuperación es explícita para no confundir una ejecución activa con una abandonada. Ejecutar `python -m evo recover` únicamente después de confirmar que no hay ciclos activos. La exclusión automática entre múltiples instancias sigue pendiente.

### P1 — Robustez SQLite

El contexto de conexión hace commit/rollback para operaciones ordinarias. Siguen pendientes migraciones versionadas, pruebas de recuperación ante corrupción y una política de exclusión de instancias múltiples. La recuperación manual no sustituye un sistema de backup.

### P2 — Contrato de propuestas

Todavía no existe un esquema JSON versionado para hipótesis externas, límites, criterios, procedencia y decisión. Este es el siguiente componente funcional a construir después de cerrar la recuperación.

### P2 — Ollama

El diagnóstico actual consulta el listado de modelos; no implementa `/api/chat`. La futura integración debe definir host permitido, timeout, límites de entrada/salida y tratamiento de respuestas no confiables.

## Orden de trabajo recomendado

1. Completar y validar la recuperación manual de ciclos interrumpidos.
2. Definir contrato JSON versionado de propuestas y validador estricto.
3. Añadir generador mock determinista para probar el flujo sin instalar modelos.
4. Integrar Ollama como generador opcional, sin ejecución de herramientas.
5. Diseñar sandbox, comparación de candidatas y rollback.
6. Añadir observabilidad y límites operativos.

## Conclusión

El núcleo actual es una prueba de concepto válida para persistencia y optimización determinista acotada. El siguiente avance no es conceder permisos de ejecución a un LLM: es crear un contrato de propuestas seguro y un evaluador independiente. El generador propone; el evaluador decide; una persona conserva el control de integración.
