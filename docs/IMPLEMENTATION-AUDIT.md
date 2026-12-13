# Auditoría de implementación y brechas

**Fecha:** 13 de diciembre de 2026  
**Alcance:** revisión estática del código integrado en `main` y del trabajo de generalización en `feat/holdout-benchmark-validation`. No se ejecutó el proyecto en el equipo del usuario durante esta iteración.

## Resumen ejecutivo

EVO tiene un núcleo determinista pequeño y reproducible. Todavía no es un agente autónomo ni un sistema que modifique su propio código. La documentación anterior mezclaba componentes objetivo con componentes existentes; este documento separa ambos estados.

## Evidencia comprobada en el repositorio

| Área | Lo que existe | Lo que no demuestra |
|---|---|---|
| CLI | Cinco comandos operativos | Orquestación de agentes |
| SQLite | Ciclos, experimentos, eventos y settings | Memoria semántica o registro de propuestas |
| Optimización | Búsqueda de 72 políticas | Mejora de código o de modelos |
| Evaluación | Fórmula determinista y escenarios sintéticos | Rendimiento de producción |
| Ollama | Health check de `/api/tags` | Generación de texto o integración de un LLM |
| Tests | `unittest` y CI Windows/Python 3.12 | Pruebas de sandbox, rollback o autonomía |

## Hallazgos técnicos priorizados

### P0 — Validación de escenarios incompleta

**Estado:** integrado en `main`; CI Windows/Python 3.12 aprobado en PR #4 y PR #2. La ejecución local ampliada sigue pendiente.

**Ubicación:** `evo/benchmark.py`, clase `Scenario` y función `evaluate_policy`.

La versión anterior aceptaba escenarios sin validación propia. Un valor `NaN` podía pasar inadvertido; los booleanos también podían confundirse con números.

**Riesgo:** métricas no finitas o resultados inválidos podrían contaminar puntuaciones y decisiones.

**Corrección integrada:** `Scenario.__post_init__` valida nombre, probabilidad y peso; rechaza booleanos, tipos incorrectos, `NaN`, infinitos y valores fuera de rango. `evaluate_policy` valida sus objetos de entrada y normaliza pesos para evitar overflow. Los tests cubren entradas inválidas, límites y pesos grandes. CI pasó en Windows/Python 3.12; falta la ejecución local del usuario.

### P1 — Ciclos interrumpidos

**Ubicación:** `evo/db.py`, `start_cycle` y `finish_cycle`.

Un ciclo se marca `running` al inicio y se finaliza en el flujo normal o en el bloque de excepción. Un cierre abrupto del proceso puede dejarlo indefinidamente en `running`. No hay rutina de recuperación ni marca de heartbeat.

**Corrección propuesta:** añadir una política explícita de recuperación al iniciar EVO, por ejemplo marcar como `interrupted` los ciclos previos aún `running`, registrar evento y mantener el historial. Probarlo simulando un ciclo huérfano. No inferir automáticamente que un ciclo es fallido si podría haber otro proceso activo; primero definir exclusión/locking de instancia.

### P1 — Evaluación del benchmark

**Ubicación:** `evo/benchmark.py`, `evaluate_policy` y `optimize_policy`.

La evaluación es una fórmula de expectativa, no una simulación de solicitudes reales. El conjunto de escenarios es fijo y la búsqueda se evalúa sobre esos mismos escenarios. Esto es válido para el prototipo, pero puede sobreajustar la política al objetivo y los supuestos elegidos.

**Estado:** implementado en `feat/holdout-benchmark-validation`, pendiente de CI y revisión local. El candidato se selecciona solo con escenarios de optimización; un conjunto separado de validación determina la aceptación y sus métricas se guardan en SQLite. Se rechaza la superposición exacta de escenarios. Ambos conjuntos siguen siendo sintéticos y no prueban generalización a tráfico real.

### P1 — Escritura y robustez SQLite

**Ubicación:** `evo/db.py`.

El contexto de conexión hace commit/rollback correctamente para operaciones ordinarias, pero no hay migraciones versionadas, exclusión explícita de instancias múltiples ni recuperación tras corrupción/cierre abrupto. La inicialización registra un evento cada vez que se ejecuta `init`.

**Corrección propuesta:** introducir `PRAGMA user_version` y migraciones pequeñas; definir si se admite una sola instancia; añadir pruebas de transacción y de inicialización repetida. Planificar backup antes de cambios de esquema.

### P2 — Límites del diagnóstico Ollama

**Ubicación:** `evo/ollama.py`.

El endpoint predeterminado es loopback y la función solo hace una petición de listado. Sin embargo, `base_url` es configurable; por lo tanto, la afirmación de que siempre consulta localhost solo es cierta para el uso predeterminado. La función no valida el esquema/host ni implementa generación.

**Corrección propuesta:** cuando se diseñe la integración, definir política de host permitida, timeout, tamaño máximo de respuesta, manejo de errores y límites de generación. Mantener loopback como valor por defecto.

### P2 — Prueba asistida pendiente

**Ubicación:** PR #2 y `docs/CHATGPT-ASSISTED-TRIAL.md`.

La rama añade validación de `RetryPolicy` y tests, pero el PR está en borrador y la documentación indica que falta ejecutar suite ampliada local y confirmar CI del head actual.

**Corrección propuesta:** ejecutar los tests en la notebook y revisar el estado de Actions antes de considerar aceptada o integrada la prueba.

## Orden de trabajo recomendado

1. Validar el conjunto separado de optimización/validación en CI y en la notebook.
2. Añadir pruebas de recuperación de ciclos y transacciones SQLite.
3. Definir contrato JSON versionado de propuestas y validador de entrada.
4. Implementar un generador mock determinista.
5. Integrar Ollama solo como generador opcional, sin ejecución de herramientas.
6. Diseñar sandbox y rollback después de que el flujo de propuestas esté probado.

## Criterios para cerrar esta auditoría

- [x] Los escenarios rechazan tipos incorrectos, booleanos y números no finitos.
- [x] Los tests cubren límites válidos e inválidos.
- [x] CI Windows/Python 3.12 pasa para esta corrección.
- [ ] Los ciclos huérfanos se recuperan sin confundir otra instancia activa.
- [x] La evaluación informa resultados de optimización y validación separados (en la rama de trabajo; CI pendiente).
- [ ] La documentación refleja exactamente el código y la evidencia local.
- [ ] CI y pruebas locales pasan en la rama que se proponga integrar.

## Conclusión

El núcleo actual es una prueba de concepto válida para persistencia y optimización determinista acotada. El siguiente avance con más valor no es darle permisos de ejecución a un LLM: es mejorar la calidad de la evaluación, la integridad de los datos y la recuperación ante fallos. Eso hará que cualquier generador futuro —ChatGPT, Ollama u otro— tenga que demostrar sus propuestas frente a un evaluador confiable.
