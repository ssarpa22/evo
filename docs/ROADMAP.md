# Hoja de ruta

**Estado:** propuesta inicial. Las fases se completan por criterios de aceptación, no por calendario.

## Fase 0 — Preparar el entorno

- [ ] Instalar una versión compatible de Python y verificar el lanzador.
- [x] Verificar Git.
- [ ] Crear entorno virtual de Python.
- [x] Definir estructura del proyecto y dependencias mínimas (sin dependencias externas).
- [x] Registrar configuración y pruebas iniciales.

**Aceptación:** el proyecto se ejecuta localmente desde un entorno reproducible y los tests básicos pasan.

## Fase 1 — Núcleo determinista

- [x] CLI con comandos de diagnóstico y ejecución de ciclos (implementada; ejecución local pendiente).
- [x] Orquestador sencillo (implementado; ejecución local pendiente).
- [x] Registro de eventos y experimentos en SQLite (implementado; ejecución local pendiente).
- [x] Métricas de puntuación y resultados del benchmark sintético (implementadas; no son métricas de producción).
- [ ] Adaptador de modelo simulado para poder probar sin IA (el benchmark determinista cubre el primer ciclo, pero aún no existe una interfaz mock de modelo).
- [x] Pruebas unitarias escritas (pendiente ejecución local y CI).

**Aceptación:** el código del primer ciclo está implementado. La fase no se considera aceptada hasta ejecutar los tests en Windows, verificar persistencia y probar recuperación de fallos.

## Fase 2 — Modelo local

- [x] Implementar comprobación local de Ollama con timeout y manejo de errores (health check solamente).
- [ ] Confirmar que el servidor Ollama se encuentra activo en la notebook.
- [ ] Descargar un modelo pequeño después de evaluar opciones actuales.
- [ ] Medir latencia, memoria y estabilidad.
- [ ] Implementar adaptador de generación con timeout y manejo de errores.
- [ ] Mantener el núcleo funcional cuando el modelo no está disponible.

**Aceptación:** ejecutar tareas acotadas con el modelo local sin bloquear el equipo ni comprometer el resto del sistema.

## Fase 3 — Laboratorio de experimentación

- [ ] Crear directorios aislados por experimento.
- [ ] Definir formato de hipótesis y propuesta.
- [ ] Ejecutar pruebas sobre versión estable y candidata.
- [ ] Comparar métricas con criterios previos.
- [ ] Registrar aceptación, rechazo y motivo.
- [ ] Añadir restauración desde una versión conocida.

**Aceptación:** demostrar al menos un cambio útil y rechazar al menos un cambio que empeore una prueba.

## Fase 4 — Ciclo programado

- [ ] Incorporar ejecución periódica o por eventos.
- [ ] Añadir límites de CPU, memoria, tiempo y concurrencia.
- [ ] Añadir pausa manual y parada segura.
- [ ] Registrar informes de cada ciclo.
- [ ] Usar el Programador de tareas de Windows solo después de validar el modo manual.

**Aceptación:** permanecer activo durante una jornada de pruebas, recuperarse de errores controlados y no exceder límites configurados.

## Fase 5 — Evaluación sostenida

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
- Gastos, suscripciones o uso de APIs pagas.
- Ejecución de inferencias cada segundo sin una tarea útil.

## Regla de progreso

Cada fase debe dejar código probado, documentación y una forma de reproducir sus resultados. No se avanza solo porque una demostración parezca funcionar.
