# Arquitectura propuesta

**Estado:** propuesta inicial para EVO v0.1  
**Restricción principal:** notebook Windows con CPU de dos núcleos y 16 GB de RAM.

## 1. Principio central

EVO será un sistema de mejora basada en evidencia. El proceso no consiste en reescribir el programa continuamente, sino en ejecutar un ciclo controlado:

1. Observar ejecuciones y métricas.
2. Detectar un comportamiento que pueda mejorarse.
3. Formular una hipótesis concreta.
4. Diseñar un cambio acotado.
5. Ejecutarlo en un espacio experimental.
6. Correr las mismas pruebas en la versión estable y en la candidata.
7. Incorporar la candidata solo si supera los criterios establecidos.
8. Registrar el resultado y conservar la posibilidad de volver atrás.

La observación puede ser continua o periódica; la inferencia y los experimentos deben activarse por eventos o tareas programadas. Un bucle que invoque un modelo cada segundo sería costoso e improductivo.

## 2. Componentes

### Orquestador

Coordina los ciclos, aplica límites de tiempo y recursos, y mantiene el estado de cada trabajo. Inicialmente será un proceso Python sencillo, sin una plataforma de agentes compleja.

### Adaptador de modelos

Define una interfaz común para distintos proveedores. La primera integración prevista es un modelo local mediante Ollama, una vez instalado y medido. El resto del sistema debe poder probarse sin un modelo, usando respuestas simuladas y pruebas deterministas.

No se debe seleccionar el tamaño definitivo del modelo antes de medir velocidad, memoria y estabilidad en el equipo real.

### Memoria y registro

SQLite almacenará:
- tareas y ejecuciones;
- eventos y errores;
- hipótesis y propuestas;
- versiones candidatas;
- resultados de pruebas;
- decisiones de aceptación o rechazo.

Los datos deberán incluir fecha, versión del sistema, configuración y métricas necesarias para reproducir comparaciones.

### Observador

Recopila indicadores de funcionamiento, por ejemplo:
- tareas completadas y fallidas;
- duración;
- uso de CPU y memoria;
- errores por componente;
- calidad en conjuntos de evaluación;
- consumo estimado de recursos.

### Motor de experimentos

Crea un entorno separado para cada candidato. No escribe directamente sobre los módulos estables. Cada experimento debe tener alcance, hipótesis, cambios identificables y límites de ejecución.

### Evaluador

Ejecuta pruebas reproducibles sobre la versión estable y la candidata. Aplica criterios definidos antes del experimento. Un candidato que mejora velocidad pero reduce precisión o seguridad no debe aprobarse automáticamente.

### Políticas y permisos

Las herramientas se exponen mediante una lista permitida. Cada herramienta declara sus argumentos, permisos, tiempo máximo y directorios accesibles. Las operaciones externas, destructivas, sensibles o con costo requieren aprobación humana.

## 3. Flujo de aceptación

Una candidata puede pasar a la siguiente fase únicamente cuando:

- las pruebas obligatorias terminan correctamente;
- no empeora los indicadores críticos;
- alcanza la mejora mínima predefinida para la hipótesis;
- no excede los límites de recursos;
- el experimento queda registrado;
- existe una ruta de reversión.

La aprobación automática inicial debe limitarse a cambios internos de bajo riesgo. Los cambios de permisos, seguridad, dependencias, acceso a red y operaciones externas requieren revisión humana.

## 4. Ejecución en el equipo inicial

Por las limitaciones del Intel i7-7500U, los modelos se ejecutarán secuencialmente. La memoria, la base de datos, las pruebas y la lógica de coordinación no necesitan invocar un LLM.

El sistema debe:
- limitar la concurrencia;
- establecer tiempos máximos;
- detectar procesos colgados;
- guardar resultados antes de iniciar otro trabajo;
- pausar experimentos cuando el equipo esté ocupado;
- evitar inferencias repetitivas sin una tarea nueva.

## 5. Qué significa «mejorarse a sí mismo»

En el alcance de EVO, significa mejorar de forma verificable el software y los procesos que lo componen: instrucciones, herramientas, memoria, estrategias, orquestación, evaluaciones y adaptadores.

No significa que EVO pueda modificar los pesos internos de ChatGPT o de un modelo remoto. El ajuste fino de modelos locales podría evaluarse en una etapa futura, pero no forma parte del MVP y no es una expectativa razonable para el hardware inicial.

## 6. Diagrama lógico

```text
                 +------------------+
                 |   Orquestador    |
                 +--------+---------+
                          |
             +------------+------------+
             |            |            |
       +-----v----+ +-----v-----+ +----v------+
       | Memoria  | | Observador| | Adaptador |
       | SQLite   | | métricas  | | de modelo |
       +----------+ +-----+-----+ +-----------+
                           |
                    +------v-------+
                    | Hipótesis de |
                    |   mejora     |
                    +------+-------+
                           |
                    +------v-------+
                    | Laboratorio  |
                    | aislado      |
                    +------+-------+
                           |
                    +------v-------+
                    | Evaluador    |
                    +------+-------+
                           |
                 +---------v----------+
                 | Aceptar / rechazar|
                 | y registrar       |
                 +-------------------+
```

## 7. Decisiones iniciales

- Python para el núcleo.
- SQLite para persistencia local.
- Git para versionado y trazabilidad.
- Ollama como integración local candidata, no como dependencia del núcleo.
- Sin n8n en el MVP: primero validar el ciclo con menos componentes.
- Sin despliegue externo ni servicios pagos en la primera etapa.
