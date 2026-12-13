# EVO

**EVO** es un proyecto personal y experimental para construir un sistema local de experimentación y mejora de software basada en evidencia. La meta es que pueda observar resultados, formular hipótesis, probar cambios de forma aislada y conservar solo aquellos que superen evaluaciones independientes.

> **Definición honesta:** EVO no modifica los pesos ni el entrenamiento interno de ChatGPT ni de otros modelos alojados. Puede llegar a mejorar el software que lo rodea —memoria, instrucciones, herramientas, procesos y selección de modelos— y experimentar con modelos locales. Cada mejora debe demostrarse con pruebas reproducibles.

## Estado real del proyecto

**Implementado:** núcleo Python/SQLite v0.1, CLI, registro de ciclos y experimentos, benchmark sintético determinista, búsqueda acotada de 72 políticas, validación independiente holdout y recuperación manual de ciclos interrumpidos.

**Validación local reportada el 13 de diciembre de 2026:** 19 tests aprobados; un ciclo aceptó una política por mejorar el puntaje holdout y el siguiente no encontró una mejora adicional. Los resultados pertenecen exclusivamente al benchmark sintético.

**Todavía no implementado:** contrato JSON de propuestas, generador mock, generación con Ollama, ejecución de cambios de código en sandbox, comparación de ramas candidatas, rollback automático y programación continua.

Consultar la [auditoría de implementación y brechas](docs/IMPLEMENTATION-AUDIT.md) para distinguir código existente, evidencia y trabajo pendiente.

## Objetivos

1. Mantener memoria e historial de ejecuciones.
2. Recibir propuestas estructuradas de generadores intercambiables.
3. Evaluar propuestas con criterios independientes del generador.
4. Probar cambios en un entorno aislado y reproducible.
5. Comparar candidatos contra una versión estable.
6. Incorporar o revertir cambios bajo políticas explícitas.
7. Medir calidad, fiabilidad, tiempo y consumo de recursos.

## Principios de diseño

- **Mejora demostrable:** una modificación no es una mejora hasta superar criterios definidos antes del experimento.
- **Seguridad primero:** ninguna propuesta escribe directamente sobre la versión estable.
- **Reversibilidad:** registrar cambios, resultados y versión de origen.
- **Costo cero como objetivo inicial:** priorizar software libre y ejecución local.
- **Eficiencia:** no ejecutar inferencias sin una tarea útil.
- **Transparencia:** registrar qué se propuso, qué se probó y por qué se aceptó o rechazó.
- **Control humano:** exigir aprobación para cambios de código, permisos, red, dependencias y acciones externas.

## Arquitectura objetivo

| Componente | Responsabilidad prevista |
|---|---|
| Orquestador | Coordinar tareas y ciclos con límites |
| Adaptador de modelos | Conectar generadores locales o externos |
| Memoria | Guardar eventos, propuestas, experimentos y resultados |
| Observador | Medir funcionamiento y detectar anomalías |
| Laboratorio | Probar cambios en un espacio aislado |
| Evaluador | Comparar candidatos con criterios predefinidos |
| Políticas | Limitar permisos, recursos y acciones |

Esta tabla describe la arquitectura objetivo, no una lista de módulos ya implementados. Ver [Arquitectura](docs/ARCHITECTURE.md).

## Hardware inicial

El entorno de desarrollo relevado:

- Intel Core i7-7500U (2 núcleos / 4 hilos).
- 15,92 GB de RAM.
- Intel HD Graphics 620; no se presupone aceleración de IA.
- Windows 10 Home Single Language de 64 bits, versión 22H2 (build 19045).

El núcleo Python/SQLite funciona en este equipo. La inferencia local todavía no fue medida y no debe asumirse que será rápida. Detalles: [Hardware](docs/HARDWARE-BASELINE.md).

## Ejecutar el prototipo

Con Python 3.12 y desde la carpeta del repositorio:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m evo init
.\.venv\Scripts\python.exe -m evo doctor
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
.\.venv\Scripts\python.exe -m evo history
```

Si el entorno virtual ya existe, no hace falta recrearlo. No es necesario activar el entorno: invocar directamente su ejecutable evita problemas de políticas de PowerShell.

Los datos se guardan en `%LOCALAPPDATA%\EVO` en Windows, fuera del repositorio.

### Recuperar ciclos interrumpidos

Si EVO se cerró abruptamente, puede quedar un ciclo con estado `running`. Después de confirmar que no hay ningún ciclo EVO activo, ejecutar:

```powershell
.\.venv\Scripts\python.exe -m evo recover
.\.venv\Scripts\python.exe -m evo status
```

La recuperación marca esos ciclos como `interrupted` y registra un evento de auditoría. No inventa métricas ni crea experimentos faltantes. **No ejecutar `recover` mientras otro proceso EVO esté trabajando**, porque la operación es deliberadamente manual y marca todos los ciclos que sigan en estado `running`.

## Evaluación del benchmark

El optimizador selecciona candidatos usando un conjunto de escenarios sintéticos de optimización y luego calcula sus métricas sobre un conjunto separado de validación. Los escenarios de validación no intervienen en la clasificación de candidatos; el motor solo acepta si la puntuación de validación mejora más que el umbral configurado.

Esta separación reduce el riesgo de sobreajuste directo al conjunto usado para buscar, pero **no convierte el benchmark en una prueba de producción**: ambos conjuntos siguen siendo sintéticos, pequeños y definidos manualmente. Los resultados deben interpretarse como evidencia dentro de ese modelo, no como rendimiento real.

## Criterio de éxito del MVP

El MVP se considerará funcional cuando pueda recibir una propuesta estructurada, validarla, ejecutarla en un laboratorio aislado, compararla con una línea base, registrar la decisión y conservar la versión estable ante cualquier fallo. Los criterios deben definirse antes de cada experimento.

## Límites de seguridad

En las primeras versiones EVO no tendrá permiso para modificar directamente la rama estable, ejecutar comandos arbitrarios, leer secretos, publicar mensajes, realizar compras, generar gastos, desplegar a producción ni desactivar sus propios controles. Las propuestas de modelos son datos no confiables; el generador nunca decide su propia aceptación.

**EVO no debe afirmar que mejoró: debe demostrarlo.**
