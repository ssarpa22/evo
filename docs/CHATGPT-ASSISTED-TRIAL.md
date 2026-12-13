# Prueba asistida por ChatGPT — TRIAL-001

**Fecha:** 13 de diciembre de 2026  
**Estado:** propuesta implementada en una rama de prueba; pendiente de ejecutar los tests ampliados en la notebook.  
**Proveedor generador:** ChatGPT (GPT-6), utilizado manualmente desde fuera de EVO.  
**Rama:** `feat/chatgpt-assisted-validation-trial`

## 1. Objetivo

Comprobar si un modelo externo puede inspeccionar el código de EVO, detectar un riesgo concreto, formular una hipótesis acotada y producir una modificación que pueda verificarse con pruebas deterministas.

Esta prueba no integra ChatGPT dentro de EVO ni le concede acceso autónomo al equipo. El análisis, la edición y la revisión ocurren bajo supervisión humana en esta conversación.

## 2. Alcance y restricciones

- Inspeccionar únicamente el código y la documentación del repositorio.
- Proponer una sola mejora pequeña, justificable y comprobable.
- No ejecutar código generado por el modelo.
- No permitir acceso a secretos, red, servicios externos ni archivos locales del usuario.
- No modificar la base de datos real del usuario.
- Mantener intacta la rama estable y trabajar en una rama separada.
- Exigir tests antes de considerar aceptada la propuesta.

## 3. Hipótesis generada

**Problema:** `RetryPolicy` valida rangos numéricos, pero no comprueba de forma explícita los tipos ni que los valores sean finitos. En Python, los booleanos son subtipos de enteros y comparaciones con `NaN` no se comportan como comparaciones numéricas ordinarias. Además, `from_dict` convertía valores con `int()` y `float()`, ocultando algunos tipos de entrada incorrectos.

**Hipótesis:** validar tipos explícitamente, rechazar booleanos donde se esperan números y rechazar `NaN` e infinitos antes de usar una política.

**Cambio propuesto:**
1. Exigir un entero real para `max_retries`, sin aceptar `bool`.
2. Exigir números finitos para `base_delay_seconds` y `backoff_multiplier`, sin aceptar `bool`.
3. Mantener los rangos existentes.
4. Hacer que `from_dict` exija exactamente las tres claves esperadas y delegue la validación al constructor, sin conversiones silenciosas.
5. Añadir pruebas para entradas inválidas y para la serialización válida.

## 4. Archivos modificados

- `evo/benchmark.py`
- `tests/test_benchmark.py`

No se modificó el algoritmo de puntuación, la búsqueda de candidatos, la base SQLite ni la política predeterminada.

## 5. Criterios de aceptación

La propuesta solo se acepta si se cumplen todos estos puntos:

- [ ] La suite completa pasa en Python 3.12 sobre Windows.
- [ ] Se rechazan booleanos en los tres campos.
- [ ] Se rechazan tipos incorrectos y valores no finitos.
- [ ] Se rechazan diccionarios incompletos o con campos inesperados.
- [ ] Una política válida mantiene los mismos valores al serializarse y reconstruirse.
- [ ] El benchmark anterior conserva su comportamiento para entradas válidas.
- [ ] No se ejecuta código producido por el modelo.

## 6. Tests añadidos

La suite de benchmark ahora cubre:
- valores fuera de rango;
- booleanos y tipos incorrectos;
- `NaN`, infinito positivo e infinito negativo;
- claves faltantes o inesperadas;
- round-trip de una política válida;
- rechazo de un conjunto vacío de escenarios.

La suite base que el usuario ejecutó antes de esta propuesta tuvo **6 tests aprobados**. Esta rama amplía la cobertura; el nuevo resultado todavía debe medirse localmente y no se debe asumir que está aprobado.

## 7. Resultado y decisión

**Estado actual: PENDIENTE.** La propuesta y los tests fueron escritos, pero todavía no se ejecutó la suite ampliada de esta rama en la notebook ni se confirmó su CI.

Si todos los criterios pasan, se podrá registrar como una mejora de validación de entradas. No será evidencia de que ChatGPT o EVO hayan mejorado su inteligencia, ni de que EVO pueda auto-modificar su código.

Si un test falla, la propuesta debe corregirse o rechazarse. No se debe rebajar el criterio de aceptación para hacerla pasar.

## 8. Qué aprendemos para la integración futura

El contrato que EVO deberá exigir a cualquier generador de hipótesis es:

1. Identificar un problema observable.
2. Explicar el mecanismo que lo causa.
3. Proponer un cambio mínimo.
4. Enumerar riesgos y posibles regresiones.
5. Definir pruebas antes de modificar el código.
6. Entregar una propuesta estructurada, no una orden de ejecución.

El modelo será un generador no confiable de propuestas. El evaluador determinista y las políticas de EVO, no el modelo, decidirán qué se conserva.
