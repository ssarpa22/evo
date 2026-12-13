# Arquitectura de EVO

**Documento:** arquitectura objetivo y límites de implementación  
**Estado del código:** núcleo determinista v0.1 implementado; recuperación manual de ciclos en esta rama; las capas de agentes y laboratorio siguen pendientes.  
**Entorno inicial:** Windows 10 22H2, Intel i7-7500U, 16 GB RAM.

## 1. Principio central

EVO debe ser un sistema de experimentación basada en evidencia, no un proceso que reescribe su código continuamente.

El ciclo objetivo es:

1. Observar una tarea o resultado.
2. Detectar una oportunidad de mejora.
3. Formular una hipótesis verificable.
4. Definir métricas y criterios antes de cambiar nada.
5. Crear una propuesta acotada.
6. Aplicarla en un entorno aislado.
7. Ejecutar pruebas equivalentes sobre línea base y candidata.
8. Rechazar ante fallos, regresiones o evidencia insuficiente.
9. Registrar resultados y solicitar aprobación cuando corresponda.

La inferencia debe ser activada por tareas o eventos, no ejecutarse en bucle cada segundo.

## 2. Estado de implementación

| Componente | Estado |
|---|---|
| CLI | `init`, `doctor`, `cycle`, `status`, `history`; recuperación manual en esta rama |
| Persistencia | SQLite para ciclos, experimentos, eventos y settings |
| Motor de optimización | Búsqueda determinista de políticas de reintentos |
| Evaluación | Puntuación matemática sobre escenarios sintéticos de optimización y holdout |
| Diagnóstico de Ollama | Consulta opcional de `/api/tags`; no genera texto |
| Generador de hipótesis | No implementado dentro de EVO |
| Contrato JSON de propuestas | Pendiente |
| Adaptador de generación Ollama | Pendiente |
| Observador de métricas del sistema | Pendiente |
| Sandbox de cambios de código | Pendiente |
| Comparación de candidata y rollback | Pendiente |
| Scheduler y límites de recursos | Pendiente |

## 3. Componentes objetivo

### Orquestador

Coordinará tareas y estados, aplicando límites de duración, concurrencia y recursos. Hoy el motor solo coordina el benchmark determinista.

### Adaptadores de modelos

Una interfaz común permitirá intercambiar generadores. El primer adaptador previsto es Ollama local, pero el núcleo debe seguir funcionando sin un modelo disponible. Las respuestas del generador se tratarán como entradas no confiables.

El diagnóstico actual de Ollama solo consulta el listado de modelos; no implementa `/api/chat` ni descarga modelos.

### Memoria y registro

SQLite guarda actualmente ciclos, experimentos, eventos y settings. Todavía no existe un modelo de datos específico para propuestas, versiones candidatas, prompts, modelos proveedores o artefactos de evaluación.

Cada experimento futuro debería registrar, como mínimo: identificador, fecha, versión de EVO, hipótesis, generador/modelo, versión del contrato, referencia de la línea base, cambios propuestos, criterios, resultados, decisión y motivo.

### Observador

La recolección de CPU, memoria, temperatura, latencia y calidad está prevista, pero no implementada. No presentar el diagnóstico actual como monitor de recursos.

### Laboratorio de experimentos

Debe crear un directorio o worktree desechable por experimento, limitar archivos y comandos permitidos, ejecutar pruebas con timeout y preservar la rama estable. Esta capa aún no existe.

### Evaluador

El benchmark actual separa escenarios de optimización y escenarios de validación. Los candidatos se ordenan únicamente con el primer conjunto; el motor conserva una política solo si supera el umbral de mejora en el conjunto de validación, que no participa en la selección. Ambos resultados se registran por experimento.

Esta separación evita que la puntuación de selección sea también la única evidencia de aceptación. No garantiza generalización: los conjuntos siguen siendo sintéticos y diseñados manualmente. Para futuras evaluaciones de software, se requerirán pruebas de regresión independientes, métricas de calidad y límites de seguridad definidos antes del experimento.

### Recuperación de ciclos

Los ciclos comienzan con estado `running`. Si el proceso termina abruptamente, pueden quedar abiertos. La operación manual `recover` los marca como `interrupted` y registra un evento en una transacción. Debe ejecutarse solo cuando no haya otro ciclo activo; la exclusión automática de múltiples instancias sigue pendiente.

### Políticas y permisos

La futura lista permitida de herramientas debe definir argumentos, rutas, tiempo máximo y permisos. Las operaciones externas, destructivas, sensibles, con red o con costo requieren aprobación humana. El sistema actual no implementa todavía ese motor de permisos.

## 4. Reglas de aceptación

Una candidata futura solo podrá recomendarse para integración cuando:

- las pruebas obligatorias finalicen correctamente;
- no haya regresiones en métricas críticas;
- la mejora mínima predefinida esté demostrada;
- se respeten los límites de recursos;
- el diff y los resultados queden registrados;
- exista una forma comprobada de restaurar la línea base;
- una persona apruebe los cambios de código durante las primeras fases.

Un test que pasa no demuestra por sí solo que una modificación sea útil. Del mismo modo, una puntuación sintética mayor solo demuestra una mejora respecto de esa función objetivo y esos escenarios.

## 5. Restricciones del equipo

El equipo inicial tiene CPU de 2 núcleos/4 hilos y 16 GB RAM. Por eso:

- ejecutar un único modelo a la vez;
- empezar con modelos pequeños y medir antes de elegir;
- limitar contexto, salida y timeout;
- no ejecutar inferencias constantes;
- pausar trabajos cuando el equipo esté ocupado;
- reservar memoria y CPU para Windows;
- no asumir aceleración de Intel HD 620.

## 6. Qué significa «mejorarse a sí mismo»

En EVO significa mejorar de forma verificable el software y los procesos que lo componen: instrucciones, herramientas, memoria, estrategias, orquestación, evaluaciones y adaptadores.

No significa modificar los pesos internos de ChatGPT ni de un modelo remoto. El ajuste fino de modelos locales queda fuera del MVP y requiere una evaluación separada de datos, hardware y costo.

## 7. Flujo lógico objetivo

```text
Tarea / evento
     |
     v
Observación y memoria
     |
     v
Hipótesis + criterios previos
     |
     v
Generador (no confiable)
     |
     v
Validación del contrato
     |
     v
Laboratorio aislado
     |
     v
Pruebas + métricas comparables
     |
     v
Evaluador independiente
     |
     +----> Rechazar y registrar
     |
     v
Revisión humana / aprobación
     |
     v
Integración controlada + rollback disponible
```

## 8. Decisiones actuales

- Python para el núcleo.
- SQLite para persistencia local.
- Git para versionado y trazabilidad.
- Ollama como integración local opcional futura.
- Sin n8n ni infraestructura externa en el MVP.
- Sin ejecución de código generado ni despliegue automático.
