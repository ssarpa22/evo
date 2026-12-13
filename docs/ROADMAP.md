# Hoja de ruta de EVO

**Estado:** en desarrollo. Una fase se completa por evidencia verificable, no por calendario ni por cantidad de commits.

## Fase 0 — Entorno

- [x] Python 3.12.10 y Git verificados.
- [x] Entorno virtual creado y ejecutable directo probado.
- [x] Hardware inicial documentado.
- [x] Dependencias externas evitadas en el núcleo.

**Aceptación:** cumplida para el entorno relevado.

## Fase 1 — Núcleo determinista

- [x] CLI `init`, `doctor`, `cycle`, `status`, `history`.
- [x] Persistencia SQLite de ciclos, experimentos, eventos y settings.
- [x] Benchmark sintético determinista de política de reintentos.
- [x] Búsqueda acotada de 72 candidatos.
- [x] Ejecución local reportada: un candidato aceptado y un segundo ciclo sin cambios.
- [x] Seis tests base aprobados localmente en la rama inicial.
- [x] Validación estricta de políticas y escenarios: tipos, booleanos, NaN, infinitos y rangos.
- [x] Pesos normalizados para evitar overflow en la agregación.

**Robustez:** validación estricta de políticas y escenarios implementada; CI Windows/Python 3.12 aprobó los cambios de validación. La prueba local ampliada del usuario sigue pendiente. Quedan fallos de almacenamiento, ciclos interrumpidos y límites de datos persistidos.

**Aceptación:** núcleo v0.1 funcional en el equipo del usuario; no equivale a un sistema autónomo de mejora de código.

## Fase 1.5 — Generalización de la evaluación

- [x] Separar escenarios de optimización y validación.
- [x] Elegir candidatos solo con métricas de optimización.
- [x] Aceptar cambios solo si mejoran el conjunto de validación.
- [x] Registrar métricas de ambos conjuntos en cada experimento.
- [ ] Validar el nuevo flujo en la notebook del usuario.

**Límite:** los dos conjuntos siguen siendo sintéticos y pequeños. La separación reduce el sobreajuste directo, pero no acredita rendimiento real ni generalización a tráfico externo.

## Fase 2 — Propuestas estructuradas

- [x] Primera revisión manual asistida por ChatGPT documentada.
- [x] Propuesta de endurecimiento de `RetryPolicy` implementada en rama separada.
- [ ] Ejecutar suite ampliada local y confirmar CI del head actual.
- [ ] Definir esquema JSON versionado de propuestas.
- [ ] Añadir validador estricto de esquema y límites de tamaño.
- [ ] Registrar proveedor, modelo, versión de prompt/contrato, hipótesis y decisión.
- [ ] Implementar generador mock determinista.

**Aceptación:** una propuesta puede recibirse y registrarse como dato, validarse sin ejecutarse y evaluarse con criterios independientes.

## Fase 3 — Generación local

- [x] Health check de Ollama mediante `GET /api/tags` (diagnóstico solamente).
- [ ] Confirmar instalación y disponibilidad local de Ollama.
- [ ] Medir un modelo pequeño: latencia, RAM, CPU, temperatura y estabilidad.
- [ ] Implementar generación `/api/chat` con timeout y límites.
- [ ] Validar estrictamente las respuestas; manejar errores, truncamiento y salida no JSON.
- [ ] Mantener el núcleo funcional cuando Ollama no esté disponible.

**Aceptación:** una generación acotada produce una propuesta validable sin bloquear el equipo ni ejecutar instrucciones del modelo.

## Fase 4 — Laboratorio aislado

- [ ] Crear directorios o Git worktrees desechables por experimento.
- [ ] Limitar archivos modificables y comandos permitidos.
- [ ] Aplicar límites de tiempo, memoria y procesos.
- [ ] Ejecutar pruebas en línea base y candidata con condiciones equivalentes.
- [ ] Comparar resultados con criterios predefinidos.
- [ ] Registrar diff, logs, métricas, decisión y motivo.
- [ ] Probar rollback y recuperación tras interrupción.
- [ ] Mantener aprobación humana antes de integrar código.

**Aceptación:** demostrar una mejora útil y rechazar una regresión, manteniendo intacta la rama estable.

## Fase 5 — Observabilidad y operación

- [ ] Registrar latencia, CPU, RAM, temperatura y fallos.
- [ ] Añadir pausa, cancelación y parada segura.
- [ ] Añadir ejecución por evento o scheduler de baja frecuencia.
- [ ] Recuperarse de procesos colgados e interrupciones.
- [ ] Verificar límites en una jornada de pruebas.

**Aceptación:** operación prolongada sin superar límites y con recuperación documentada.

## Fase 6 — Evaluación sostenida

- [ ] Definir un conjunto estable de tareas representativas.
- [ ] Ejecutar 100 ciclos controlados con límites.
- [ ] Medir tasa de propuestas válidas, aceptación, regresiones, tiempo y recursos.
- [ ] Revisar si las mejoras se mantienen en repeticiones.
- [ ] Publicar un informe reproducible, incluidos rechazos y fallos.

**Aceptación:** informe de 100 ciclos. No se exige que los 100 produzcan cambios; rechazar correctamente también cuenta como resultado.

## Fuera del MVP

- Modificar pesos de modelos alojados por terceros.
- Entrenar modelos grandes en el hardware inicial.
- Agentes con permisos irrestrictos.
- Auto-merge, despliegues o acciones externas automáticas.
- Gastos o APIs pagas obligatorias.
- Inferencia cada segundo sin una tarea útil.

## Regla de progreso

No avanzar una fase por entusiasmo o por una demostración aislada. Cada fase debe dejar código probado, documentación precisa y resultados reproducibles. El generador propone; el evaluador independiente decide; una persona conserva el control de integración.
