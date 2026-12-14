# Arquitectura de EVO

**Estado:** núcleo determinista, recepción y triage integrados en main; persistencia de revisiones, decisiones humanas y planes experimentales en rama EVO 0.5.  
**Equipo inicial:** Intel i7-7500U, 2 núcleos/4 hilos, 15,92 GB RAM, Intel HD 620, Windows 10 22H2.

## 1. Propósito

EVO es un motor local de experimentación. Debe reducir el tiempo entre una hipótesis y una decisión sustentada por pruebas. No debe perseguir cambios por volumen ni ejecutar código generado sin aislamiento.

## 2. Capas

### 2.1 Generadores

Fuentes intercambiables de ideas: una persona, ChatGPT manual, un modelo local o un generador mock. Un generador solo produce contenido; no tiene autoridad de aceptación.

### 2.2 Contrato y validación de entrada

El contrato JSON v1 impone campos exactos, tipos, longitudes y límites de tamaño. Se rechazan claves duplicadas y constantes JSON no estándar. La propuesta se normaliza y recibe una huella SHA-256.

La validación estructural no demuestra que una idea sea cierta, útil o segura. La rúbrica `evo/evaluation.py` añade un triage léxico versionado y de solo lectura; informa puntuación, dimensiones y advertencias, pero no verifica semántica ni altera el estado de la propuesta. Una marca `experiment_candidate` solo prioriza revisión humana.

### 2.3 Memoria y persistencia

SQLite almacena ciclos, experimentos, eventos, settings, propuestas, snapshots de evaluación, decisiones humanas y borradores de planes. Las migraciones v1→v2→v3 agregan las tablas de historial y `experiment_plans` sin reemplazar los datos existentes. Una evaluación se identifica por propuesta, huella de contenido y versión de rúbrica; repetirla con la misma identidad es idempotente. Las decisiones son append-only, requieren una revisión previa y quedan vinculadas al snapshot usado.

Triggers SQLite rechazan UPDATE y DELETE sobre revisiones, decisiones y planes. Cada nueva revisión y decisión genera un evento en la misma transacción. Un borrador de experimento exige que la decisión humana más reciente sea `accept` y que apunte a la revisión más reciente. Se guarda en `experiment_plans` como registro inmutable vinculado a propuesta, huella, revisión y decisión. Esto protege frente a operaciones normales de la aplicación, no frente a manipulación directa del archivo SQLite. Backup y restauración siguen pendientes.

### 2.4 Orquestador

El motor actual ejecuta una búsqueda determinista de políticas de reintentos. En la rama 0.2, los ciclos usan un lock exclusivo compartido con recuperación y una transacción única para guardar experimento, setting, finalización y evento.

### 2.5 Evaluador

La búsqueda actual selecciona usando escenarios sintéticos de optimización y acepta mediante un conjunto holdout separado. El holdout fijo y pequeño puede contaminarse con uso repetido; se necesita un conjunto final no consultado durante el desarrollo.

La futura evaluación de propuestas debe puntuar completitud, mecanismo causal, testabilidad, alcance, riesgo y costo. No debe confundir calidad de redacción con mérito técnico.

### 2.6 Laboratorio

No implementado. Debe crear worktrees desechables, permitir solo rutas/comandos definidos, imponer timeout y límites, ejecutar baseline/candidata bajo condiciones equivalentes, guardar artefactos y permitir rollback.

### 2.7 Proveedores de modelos

Ollama hoy solo tiene un health check a `/api/tags`; no implementa generación. La integración futura debe ser opcional, local, con timeout, límites de tokens/contexto y validación estricta de salida. No habilitar herramientas ni ejecución de comandos del modelo.

### 2.8 Inteligencia del repositorio (EVO 2.1)

El escáner estático recorre únicamente archivos Python dentro de límites explícitos. Produce un informe determinista con huella del repositorio y hallazgos que incluyen regla, severidad, ruta, línea, fragmento y digest SHA-256. Sus reglas iniciales detectan marcadores de mantenimiento, handlers de excepción amplios, primitivas eval/exec, subprocess con shell=True, defaults mutables, funciones extensas y errores de sintaxis. Son señales, no veredictos. El comando es read-only y no inicializa la base de datos. El modelo local todavía no recibe ni interpreta automáticamente estos informes: esa será una etapa posterior con validación de referencias y claims.

## 3. Flujo de datos

```text
Problema observado
      |
      v
Generador de hipótesis (no confiable)
      |
      v
Contrato JSON v1 + límites
      |
      v
Persistencia + huella + auditoría
      |
      v
Evaluación de testabilidad y riesgo
      |
      v
Plan experimental predefinido
      |
      v
Laboratorio aislado (futuro)
      |
      v
Pruebas baseline / candidata
      |
      v
Evaluación independiente
      |
      +----> Rechazo documentado
      |
      v
Revisión humana y aprobación
      |
      v
Integración controlada + rollback
```

## 4. Integridad y concurrencia

- Una sola operación de optimización o recuperación puede mantener el lock del archivo de base de datos.
- El lock es advisory y protege procesos que usan el motor de EVO; herramientas externas que manipulen SQLite directamente quedan fuera.
- Experimento, setting activo, finalización de ciclo y evento se escriben en una transacción.
- Un fallo durante la transacción revierte todas esas escrituras.
- Un ciclo fallido no se considera mejora.
- Recuperación marca ciclos abiertos como interrumpidos y no fabrica resultados.

## 5. Modelo de estados

Ciclos: `running`, `completed`, `failed`, `interrupted`.

Planes: el generador determinista conserva hipótesis, alcance, validaciones y riesgos, y deja métricas, baseline, umbrales y presupuestos por completar. `execution_authorized` permanece en `false`; no existe ejecución ni workspace de laboratorio.

Propuestas: `received` significa validada estructuralmente y almacenada. La evaluación heurística puede consultarse sin persistir o guardarse como snapshot inmutable. Las decisiones humanas (`accept`, `reject`, `revise`) se registran como historial, no como cambios de estado. No hay transiciones automáticas ni ejecución.

## 6. Seguridad

- Las propuestas se tratan como datos, no como instrucciones.
- No se utiliza `eval`, `exec`, shell de propuestas ni importación dinámica.
- No se leen secretos ni se ejecutan cambios de código.
- Las acciones externas, destructivas, con red o costo requieren aprobación humana.
- La integración futura exige sandbox, allowlist, límites y rollback.
- No exponer Ollama ni interfaces administrativas a internet.

## 7. Rendimiento en el hardware inicial

- Un modelo local a la vez.
- No asumir aceleración por Intel HD 620.
- No hacer inferencia permanente.
- Limitar contexto, salida, timeout y procesos.
- Priorizar validaciones deterministas baratas antes de llamar a un modelo.
- Cachear solo resultados cuya identidad incluya código, dataset, parámetros y versión del evaluador.
- Mantener el modo sin LLM completamente funcional.

## 8. Qué significa auto-mejora

Mejorar el software que rodea al sistema: sus instrucciones, herramientas, memoria, procesos, evaluaciones, estrategias y adaptadores. No significa modificar los pesos de ChatGPT. La mejora solo se reconoce cuando supera criterios previos en pruebas independientes.
