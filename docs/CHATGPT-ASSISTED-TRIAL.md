# Prueba asistida por ChatGPT — TRIAL-001

**Fecha:** 13 de diciembre de 2026  
**Estado:** completada e integrada en main mediante los PRs de endurecimiento y validación.  
**Proveedor generador:** ChatGPT, utilizado manualmente desde fuera de EVO.

## Objetivo

Comprobar si un modelo externo puede inspeccionar el código, detectar un riesgo concreto, formular una hipótesis acotada y producir una modificación que pueda verificarse con pruebas deterministas.

La prueba no integra ChatGPT dentro de EVO ni le concede acceso autónomo al equipo. El análisis y la revisión ocurren bajo supervisión humana.

## Hipótesis

La validación de políticas debía rechazar booleanos, tipos incorrectos, NaN e infinitos; la validación de escenarios debía comprobar tipos y rangos; y la búsqueda debía separar datos usados para seleccionar de datos usados para aceptar.

## Resultado técnico

- Validación estricta de `RetryPolicy` y `Scenario`.
- Rechazo de diccionarios incompletos o con claves adicionales.
- Rechazo de valores no finitos y booleanos usados como números.
- Normalización de pesos para evitar overflow.
- Separación entre escenarios de optimización y validación.
- Criterio de aceptación basado en el conjunto holdout.
- Tests de regresión asociados.

## Evidencia

El usuario informó 19 tests aprobados en Windows/Python 3.12.10 el 13 de diciembre de 2026. En el benchmark sintético, el primer ciclo elevó el score holdout de 84.584444 a 94.658794; el segundo ciclo no cambió la política.

Esta evidencia solo valida el comportamiento dentro del benchmark sintético. No demuestra rendimiento de producción ni mejora de inteligencia.

## Aprendizaje para el sistema de propuestas

Una propuesta debe identificar un problema observable, explicar el mecanismo causal, proponer un cambio acotado, enumerar riesgos y definir pruebas antes de la modificación. El generador produce una hipótesis; el evaluador independiente decide qué evidencia es suficiente.

La recepción estructurada está en desarrollo en la rama 0.2. Ver [PROPOSAL-CONTRACT.md](PROPOSAL-CONTRACT.md).
