# Hoja de ruta de EVO

**Estado:** desarrollo experimental. Una fase se completa por evidencia reproducible, no por calendario ni cantidad de commits.

## Fase 0 — Entorno

- [x] Python 3.12.10 y Git verificados.
- [x] Entorno virtual y ejecución directa probados.
- [x] Hardware inicial documentado.
- [x] Núcleo sin dependencias externas.

## Fase 1 — Núcleo determinista

- [x] CLI de inicialización, diagnóstico, ciclos, estado e historial.
- [x] SQLite para ciclos, experimentos, eventos y settings.
- [x] Benchmark sintético de reintentos y búsqueda acotada de 72 políticas.
- [x] Validación estricta de políticas y escenarios.
- [x] Separación de escenarios de optimización y validación.
- [x] Suite local reportada: 19 tests aprobados.
- [x] Recuperación manual de ciclos interrumpidos.
- [x] Prueba manual de recuperación reportada: un ciclo recuperado correctamente.

**Límite:** no demuestra mejoras de software real ni de inteligencia.

## Fase 1.5 — Integridad del motor (esta rama)

- [x] Diseñar finalización atómica de experimento, setting, ciclo y evento.
- [x] Rechazar finalización duplicada de ciclos.
- [x] Compartir lock de sistema operativo entre ciclo y recuperación.
- [x] Añadir tests de rollback y exclusión mutua.
- [x] CI Windows/Linux y Python 3.12/3.13 aprobada: 41 tests en cada entorno.
- [ ] Prueba local completa aprobada.

## Fase 2 — Contrato y memoria de propuestas (integrado en main)

- [x] Definir contrato JSON v1 con campos exactos.
- [x] Limitar entrada a 64 KiB y longitudes de campos.
- [x] Rechazar claves duplicadas, JSON no estándar y tipos inválidos.
- [x] Calcular huella SHA-256 de contenido normalizado.
- [x] Persistir propuestas de forma idempotente.
- [x] Añadir CLI `proposal add/list/show`.
- [x] Registrar recepción en eventos.
- [x] Validar localmente la nueva interfaz: 41 tests aprobados por el usuario.
- [x] Publicar resultado de CI: cuatro entornos aprobados.

**Aceptación:** una propuesta externa se recibe y conserva como dato inerte, con trazabilidad y sin ejecución.

## Fase 3 — Evaluación de propuestas

- [x] Implementar rúbrica determinista de triage con versión y pesos explícitos.
- [x] Separar validación estructural de evaluación heurística.
- [x] Explicar dimensiones, advertencias y limitaciones en cada resultado.
- [x] Exponer `proposal evaluate ID` como comando de solo lectura.
- [x] Bloquear la marca de candidato experimental ante señales léxicas de ejecución.
- [x] Persistir snapshots de evaluación, razones y versión de rúbrica, vinculados a la huella de la propuesta.
- [x] Registrar decisiones humanas append-only (`accept`, `reject`, `revise`) con actor, justificación y evaluación de referencia.
- [x] Migrar SQLite de v1 a v3 sin perder propuestas ni historial existente.
- [x] Exponer `proposal review/reviews/decide/decisions/plan/plans`.
- [x] Diseñar y persistir borradores de planes experimentales sin ejecutar código.
- [x] Exigir decisión humana `accept` más reciente y vincular el plan a la revisión y huella exactas.
- [x] Dejar métricas, baseline, umbrales y presupuesto de recursos sin inventar; exigir resolución humana.
- [x] Migrar SQLite v2→v3 y proteger los planes con historial append-only.

**Límite:** la rúbrica actual es léxica; no verifica semántica, hechos, causalidad ni seguridad. `experiment_candidate` solo indica prioridad para revisión humana. Las decisiones registradas no cambian estados ni autorizan ejecución.

## Fase 3.5 — Inteligencia del repositorio (EVO 2.1)

- [x] Escaneo estático de Python con límites de archivos y bytes.
- [x] Hallazgos deterministas con ruta, línea, fragmento y SHA-256.
- [x] Huella estable del repositorio y orden de salida determinista.
- [x] Excluir entornos virtuales, dependencias, cachés y symlinks.
- [x] CLI read-only que no inicializa SQLite.
- [ ] Ejecutar el escáner sobre el repositorio real en Windows y Ubuntu.
- [ ] Validar falsos positivos y calidad de cada regla.
- [ ] Convertir hallazgos verificados en contexto acotado para generación local.
- [ ] Exigir que cada claim generado cite evidencia presente y vigente.

**Aceptación:** el escáner produce evidencia reproducible; ninguna propuesta se genera a partir de hallazgos sin referencias verificables.

## Fase 4 — Generación y mejora del proceso

- [ ] Implementar generador mock determinista.
- [ ] Probar varias hipótesis para un mismo problema.
- [ ] Medir duplicados, validez, tiempo de revisión y tasa de propuestas comprobables.
- [ ] Añadir aprendizaje de rechazos y prevención de ideas repetidas.
- [ ] Incorporar ChatGPT manual como proveedor externo documentado.
- [ ] Diseñar interfaz común de proveedores.

**Aceptación:** generar/recibir varias hipótesis no requiere intervención manual para validar formato, pero la decisión técnica permanece independiente.

## Fase 5 — Generación local opcional

- [x] Health check de Ollama por `GET /api/tags` (solo diagnóstico).
- [ ] Confirmar instalación y medir un modelo pequeño.
- [ ] Implementar `/api/chat` con timeout, límite de contexto y salida.
- [ ] Validar la respuesta contra contrato v1.
- [ ] Registrar modelo, parámetros y duración.
- [ ] Mantener modo sin modelo.
- [ ] Un solo modelo y límite de recursos por defecto.

**Aceptación:** un modelo local entrega una propuesta válida sin ejecutar herramientas ni bloquear el equipo.

## Fase 6 — Laboratorio de código aislado

- [ ] Worktree/directorio desechable por experimento.
- [x] Primera operación fija: descubrimiento `unittest` en candidate, sin comandos aportados por el LLM y con aprobación explícita por ejecución.
- [x] Timeout de pared y límite combinado de salida; logs y resultado persistidos fuera del workspace.
- [ ] Sandbox real del sistema operativo/VM: bloquear red, procesos secundarios y filesystem fuera del workspace.
- [ ] Límites efectivos de CPU, memoria y disco; terminación garantizada del árbol de procesos.
- [x] Comparación inicial de tests `unittest` equivalentes para baseline y candidata, con el mismo intérprete, comando, entorno reducido y límites por ejecución.
- [ ] Añadir métricas funcionales/performance y repetición estadística; el resultado actual solo compara pass/fail.
- [ ] Evaluación con conjunto de regresión y holdout no consultado durante búsqueda.
- [x] Informe combinado inicial de parche, comparación estática, resultados paired-test, aprobaciones y artefactos.
- [ ] Registro de métricas funcionales/performance repetidas y artefactos completos.
- [ ] Rollback probado y recuperación de experimentos interrumpidos.
- [ ] Aprobación humana obligatoria para integrar cambios.

**Límite actual:** `repo validate` ejecuta tests arbitrarios con los permisos del usuario; no es un sandbox y solo debe usarse con repositorios confiables. La validación automática de código no confiable queda bloqueada hasta contar con aislamiento real del sistema operativo. `repo validate-pair` compara únicamente pass/fail y no demuestra mejora de calidad ni rendimiento.

**Aceptación:** demostrar mejora útil y rechazar regresiones sin alterar la rama estable.

## Fase 7 — Eficiencia y operación

- [ ] Medir latencia, CPU, RAM, temperatura, consumo y duración.
- [ ] Cachear resultados por hash de código, dataset y configuración.
- [ ] Evitar repetir pruebas equivalentes.
- [ ] Priorizar experimentos por valor esperado, costo y riesgo.
- [ ] Pausa, cancelación y parada segura.
- [ ] Scheduler activado por eventos y de baja frecuencia.
- [ ] Backups y retención de base de datos.

**Aceptación:** más hipótesis útiles comprobadas por hora sin exceder recursos ni aumentar regresiones.

## Fase 8 — Evaluación sostenida

- [ ] Definir tareas representativas del dominio real.
- [ ] Ejecutar 100 ciclos controlados y guardar rechazos.
- [ ] Medir tasa de propuestas válidas, experimentables y aceptadas.
- [ ] Medir regresiones, tiempo por etapa y recursos.
- [ ] Repetir pruebas para estimar variabilidad.
- [ ] Publicar informe reproducible.

**Aceptación:** evidencia sostenida; no se exige que todos los ciclos acepten cambios.

## Fuera del alcance inicial

- Modificar pesos de modelos alojados por terceros.
- Entrenar modelos grandes en el hardware inicial.
- Ejecutar código arbitrario generado por un LLM.
- Auto-merge, despliegue o acciones externas automáticas.
- Dependencia obligatoria de APIs pagas.
- Inferencia continua cada segundo.

## Regla de progreso

No avanzar por entusiasmo ni maquillar métricas. Cada fase debe dejar código probado, documentación coherente, límites conocidos y resultados reproducibles. El generador propone; el evaluador independiente decide; una persona conserva el control de integración.


## Fase 3.6 — Investigación autónoma gobernada (EVO 2.2)

- [x] Detectar TODO/FIXME/XXX únicamente en comentarios Python.
- [x] Revalidar fragmento y SHA-256 contra el archivo actual antes de usar evidencia.
- [x] Limitar contexto para Ollama y exigir citas `ruta.py:línea` verificables.
- [x] Guardar fingerprints, hallazgos, borradores y decisiones en memoria JSONL hash-chained fuera del repositorio.
- [x] Evitar generar propuestas duplicadas para un fingerprint ya investigado.
- [x] Ejecutar loops de investigación acotados y reanudables por CLI.
- [x] Mantener aprobación humana; sin edición, ejecución, merge ni deploy automáticos.

**Aceptación:** requiere suite local completa y `evo release-check` aprobados en Windows/Linux con Python 3.12/3.13. La calidad de las propuestas de Qwen debe evaluarse con resultados reales, no inferirse de la validez JSON.


## Fase 3.7 — Priorización de oportunidades (EVO 2.3)

- [x] Convertir hallazgos estáticos en tarjetas de revisión accionables.
- [x] Priorizar señales de seguridad y corrección sobre mantenimiento.
- [x] Incluir referencias exactas, fragmento y validación recomendada.
- [x] Deduplicar señales y limitar el volumen de salida.
- [x] Exponer `repo opportunities` sin SQLite ni inferencia.
- [x] Incorporar el contrato de priorización al chequeo de release.
- [ ] Validar la rama en Windows y Ubuntu con Python 3.12/3.13.
- [ ] Evaluar utilidad real de las prioridades sobre repositorios de tamaño medio.

**Aceptación:** el usuario obtiene una lista ordenada de oportunidades que puede revisar y validar, sin confundir señales estáticas con defectos confirmados.


## Registro de validación local — 14-12-2026

En Windows, el usuario informó que la suite completa y `evo release-check` finalizaron correctamente (15/15 controles). También validó por separado 10 tests de generación de parches y 7 tests del runner/validación pareada; la ayuda de `repo experiment` respondió correctamente.

Se preparó un workspace real desde un repositorio de validación: 98 archivos copiados, baseline y candidate separados y comprobación de que el repositorio fuente no fue modificado. Esto valida la preparación, no la calidad de una mejora.

**Pendiente para demostrar valor real:** ejecutar `repo draft-opportunity` sobre ese workspace, revisar manualmente el parche propuesto por Qwen y, solo si es correcto, autorizar un experimento con `--approve-patch --approve-execution`. No hay todavía un resultado de mejora real que pueda declararse. La validación Windows/Linux con Python 3.12/3.13 en CI sigue pendiente.
