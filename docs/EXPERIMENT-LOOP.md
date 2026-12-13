# Ciclo experimental y garantías de persistencia

## Objetivo

Que cada intento de mejora sea repetible, auditable, barato y reversible. La velocidad útil se mide en hipótesis comprobadas por unidad de tiempo y recursos, no en cantidad de cambios aceptados.

## Ciclo objetivo

1. Detectar un problema observable.
2. Formular una hipótesis y mecanismo causal.
3. Definir criterios y métricas antes del cambio.
4. Validar la propuesta estructurada.
5. Revisar alcance, riesgos y costo.
6. Crear una candidata aislada.
7. Ejecutar la misma suite y benchmark en línea base y candidata.
8. Repetir o variar condiciones cuando el resultado sea incierto.
9. Rechazar ante regresiones, fallos o evidencia insuficiente.
10. Guardar artefactos, métricas y motivo.
11. Solicitar aprobación humana antes de integrar cambios de código.

## Persistencia transaccional

La finalización de un ciclo de optimización guarda en una única transacción SQLite el experimento y sus métricas, la configuración activa (solo si la candidata fue aceptada), el estado final del ciclo y el evento de auditoría.

Si cualquiera de esas escrituras falla, SQLite revierte el conjunto. Así se evita una configuración activa nueva sin experimento asociado, o un experimento aceptado mientras el ciclo sigue abierto.

## Exclusión mutua

El motor y la recuperación manual comparten un lock de archivo a nivel del sistema operativo:

- solo una operación de ciclo/recuperación puede ejecutarse a la vez;
- una segunda operación falla rápido con un mensaje explícito;
- el lock se libera automáticamente al cerrar el descriptor, incluso si el proceso termina inesperadamente;
- el archivo `evo.sqlite3.lock` puede permanecer; su existencia no significa que el lock siga tomado.

El lock protege operaciones cooperantes de EVO. No sustituye backups ni protege frente a herramientas externas que escriban directamente en SQLite.

## Recuperación

`evo recover` marca como `interrupted` los ciclos que quedaron en `running`, sin crear experimentos ni fabricar puntuaciones. Como obtiene el mismo lock que el motor, no puede recuperar un ciclo que esté ejecutándose correctamente mediante el motor actual.

## Métricas de progreso

Para acelerar EVO sin degradar calidad, medir por separado:

- tiempo de generación de propuesta;
- proporción de propuestas que pasan el contrato;
- tiempo de revisión;
- proporción de propuestas con pruebas ejecutables;
- duración de experimentos;
- tasa de aceptación sobre validación independiente;
- regresiones detectadas;
- costo de CPU/RAM y latencia;
- duplicados y propuestas repetidas;
- tiempo desde hipótesis hasta decisión.

La tasa de aceptación no debe maximizarse aislada: un evaluador que rechaza propuestas malas correctamente es mejor que uno que acepta todo.

## Controles de evaluación

- Separar datos usados para seleccionar de los usados para aceptar.
- Versionar benchmark, escenarios, métrica y umbral.
- Mantener un holdout final que no se consulte durante la búsqueda iterativa.
- No usar el mismo holdout fijo indefinidamente para ajustar decisiones: eso lo convierte gradualmente en dato de entrenamiento.
- Añadir pruebas de regresión y pruebas adversariales.
- Informar incertidumbre y resultados inconclusos; no forzar una decisión cuando la evidencia no alcanza.

## Próxima evolución

La recepción y persistencia de propuestas es el primer paso. Luego se implementará un evaluador de testabilidad, un generador mock determinista y un registro de decisiones. La ejecución de código generado seguirá deshabilitada hasta contar con un sandbox y rollback probados.
