# Hoja de ruta

**Estado:** en desarrollo. Las fases se completan por criterios de aceptación, no por calendario.

## Fase 0 — Preparar el entorno

- [x] Instalar y verificar Python 3.12.10.
- [x] Verificar Git.
- [x] Crear entorno virtual de Python.
- [x] Definir estructura del proyecto y dependencias mínimas (sin dependencias externas).
- [x] Registrar hardware, configuración y pruebas iniciales.

**Aceptación:** cumplida en la notebook del usuario. El entorno virtual ejecutó el núcleo y la suite base.

## Fase 1 — Núcleo determinista

- [x] CLI con comandos `init`, `doctor`, `cycle`, `status` e `history`.
- [x] Orquestador sencillo.
- [x] Registro de eventos y experimentos en SQLite.
- [x] Benchmark sintético determinista y búsqueda acotada de 72 candidatos.
- [x] Primera ejecución local: un candidato aceptado y un segundo ciclo sin cambios.
- [x] Suite base de 6 tests aprobada localmente antes de la primera propuesta asistida.
- [ ] Adaptador mock de generador para probar propuestas sin IA.
- [ ] Añadir pruebas de recuperación ante fallos de almacenamiento y ciclos interrumpidos.
- [ ] Validar la rama de endurecimiento de entradas asistida por ChatGPT.

**Aceptación:** núcleo funcional verificado en la notebook. La rama de prueba actual debe superar su suite ampliada antes de aceptar el cambio de validación.

## Fase 2 — Generación de hipótesis

- [x] Definir y documentar una primera prueba manual con ChatGPT como generador externo de hipótesis.
- [x] Proponer una mejora pequeña basada en inspección del código.
- [x] Añadir tests específicos para la propuesta.
- [ ] Ejecutar los tests ampliados y revisar CI.
- [ ] Definir un esquema JSON versionado para propuestas.
- [ ] Registrar proveedor, modelo, prompt/versión, hipótesis, propuesta y resultado.
- [ ] Implementar una interfaz común para generadores mock y locales.
- [ ] Implementar adaptador local de Ollama con timeout, límites de salida y validación de respuesta.

**Aceptación:** una propuesta estructurada puede generarse, validarse y registrarse sin que el modelo ejecute código ni decida su propia aceptación.

## Fase 3 — Modelo local

- [x] Implementar health check de Ollama en `127.0.0.1:11434` con timeout (solo diagnóstico).
- [ ] Instalar y confirmar que Ollama se encuentra activo.
- [ ] Descargar un modelo pequeño después de evaluar espacio y memoria.
- [ ] Medir latencia, memoria, temperatura y estabilidad.
- [ ] Implementar generación con timeout y manejo de errores.
- [ ] Mantener el núcleo funcional cuando el modelo no esté disponible.

**Aceptación:** ejecutar tareas acotadas con el modelo local sin bloquear el equipo ni comprometer el resto del sistema.

## Fase 4 — Laboratorio de experimentación

- [ ] Crear directorios aislados por experimento.
- [ ] Definir un formato de hipótesis, propuesta y diff.
- [ ] Ejecutar pruebas sobre versión estable y candidata.
- [ ] Comparar métricas con criterios definidos antes del experimento.
- [ ] Registrar aceptación, rechazo y motivo.
- [ ] Añadir restauración desde una versión conocida.
- [ ] Requerir aprobación humana antes de aplicar cambios a la rama principal.

**Aceptación:** demostrar al menos un cambio útil y rechazar al menos uno que empeore una prueba, manteniendo intacta la versión estable.

## Fase 5 — Ciclo programado

- [ ] Incorporar ejecución periódica o por eventos.
- [ ] Añadir límites de CPU, memoria, tiempo y concurrencia.
- [ ] Añadir pausa manual y parada segura.
- [ ] Registrar informes de cada ciclo.
- [ ] Usar el Programador de tareas de Windows solo después de validar el modo manual.

**Aceptación:** permanecer activo durante una jornada de pruebas, recuperarse de errores controlados y no exceder límites configurados.

## Fase 6 — Evaluación sostenida

- [ ] Definir un conjunto estable de tareas de evaluación.
- [ ] Ejecutar 100 ciclos controlados.
- [ ] Medir tasa de éxito, regresiones, tiempo y recursos.
- [ ] Revisar si las mejoras se mantienen en varias ejecuciones.
- [ ] Documentar limitaciones y decidir la siguiente etapa.

**Aceptación:** informe reproducible de 100 ciclos, incluyendo experimentos aceptados, rechazados, errores y regresiones. No se exige que los 100 produzcan cambios: rechazar una mala mejora también es un resultado correcto.

## Fuera del MVP

- Entrenar o ajustar pesos de modelos grandes.
- Modificar modelos alojados por terceros.
- Agentes con permisos irrestrictos.
- Despliegues o acciones externas automáticas.
- Gastos, suscripciones o uso obligatorio de APIs pagas.
- Ejecución de inferencias cada segundo sin una tarea útil.

## Regla de progreso

Cada fase debe dejar código probado, documentación y una forma de reproducir sus resultados. No se avanza solo porque una demostración parezca funcionar. Las propuestas de los modelos son entradas no confiables: el evaluador y las políticas de EVO conservan la decisión.
