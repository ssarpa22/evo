# EVO 2.3 — Flujo de oportunidades y experimentos sobre candidatas

**Estado:** implementado en la rama de desarrollo `feat/evo-2.3-actionable-opportunities` (PR #23). No está integrado en `main`.

Este documento registra el flujo que ya existe, qué se validó localmente y cómo ejecutar el primer experimento real sin confundir una propuesta generada con una mejora demostrada.

## 1. Capacidades implementadas

1. **Preparación del workspace (`repo prepare`).** Crea copias separadas `baseline` y `candidate`, excluye directorios generados, metadatos Git, symlinks y patrones habituales de secretos, verifica fingerprints y comprueba que el repositorio fuente no cambió durante la copia. El manifiesto JSON queda fuera del workspace.
2. **Priorización (`repo opportunities`).** Convierte hallazgos estáticos en oportunidades ordenadas mediante reglas heurísticas deterministas. Incluye categoría, prioridad, referencia de archivo/línea y una validación sugerida. La puntuación ordena revisiones: no es una probabilidad ni confirma un defecto.
3. **Investigación con evidencia (`repo draft-opportunity`).** Escanea la copia candidata, rechaza escaneos incompletos, elige una oportunidad elegible y solicita a Ollama local un parche acotado. La evidencia se vuelve a verificar y el borrador debe respetar ruta, hash, reemplazo exacto y sintaxis Python.
4. **Generación directa (`repo draft-patch`).** Permite pedir un borrador para una ruta y línea concretas, siempre sobre la candidata.
5. **Aplicación gobernada (`repo apply`).** Acepta un único reemplazo exacto sobre un archivo Python de la candidata. Exige aprobación explícita, SHA-256 esperado, coincidencia única y crea backup e informe de auditoría.
6. **Validación de candidata (`repo validate`).** Ejecuta un comando fijo de descubrimiento `unittest` con aprobación explícita, timeout y límite de salida.
7. **Validación pareada (`repo validate-pair`).** Ejecuta el mismo protocolo sobre baseline y candidata y compara sus estados pass/fail. No es una evaluación estadística ni prueba equivalencia funcional.
8. **Experimento integrado (`repo experiment`).** Aplica el parche aprobado a la candidata, compara señales estáticas, ejecuta las pruebas pareadas y guarda un informe JSON combinado. Exige dos aprobaciones distintas: `--approve-patch` y `--approve-execution`.

## 2. Preparar un workspace

Desde la raíz de un repositorio confiable:

```powershell
.\.venv\Scripts\python.exe -m evo repo prepare --root .
```

Guardá la ruta `manifest_file` que devuelve el comando. El manifiesto identifica las copias baseline/candidate. No hace falta definir `--home`; EVO usa su ubicación de datos predeterminada.

Si querés elegir una ubicación, usá un nombre de variable que no colisione con las variables automáticas de PowerShell:

```powershell
$evoHome = Join-Path $env:LOCALAPPDATA "EVO"
.\.venv\Scripts\python.exe -m evo --home $evoHome repo prepare --root .
```

No uses `$HOME` como variable propia en PowerShell: es una variable automática de solo lectura.

## 3. Generar y revisar una oportunidad

Con el manifiesto de preparación:

```powershell
.\.venv\Scripts\python.exe -m evo repo draft-opportunity --workspace "RUTA\workspace.json" --model qwen2.5:1.5b --timeout 90
```

El comando usa Ollama local y guarda un JSON de parche inerte en el directorio `lab-runs`. **No aplica el parche.** Revisá el informe completo: oportunidad elegida, archivo objetivo, hash esperado, texto anterior y reemplazo propuesto. Si no hay oportunidad elegible o el escaneo está incompleto, debe detenerse sin contactar al modelo.

También se puede solicitar un borrador dirigido:

```powershell
.\.venv\Scripts\python.exe -m evo repo draft-patch --workspace "RUTA\workspace.json" --path "ruta/modulo.py" --line 42 --problem "Descripción concreta del problema" --model qwen2.5:1.5b --timeout 90
```

Un parche sintácticamente válido no demuestra que el comportamiento sea correcto. No apruebes un borrador solo porque lo generó el modelo.

## 4. Aplicar y evaluar el experimento

Una vez revisado el JSON exacto del parche, el experimento completo se inicia así:

```powershell
.\.venv\Scripts\python.exe -m evo repo experiment --workspace "RUTA\workspace.json" --patch "RUTA\parche-revisado.json" --approve-patch --approve-execution --timeout 60
```

Las dos banderas representan decisiones distintas:
- `--approve-patch`: autoriza aplicar ese parche a la copia candidata.
- `--approve-execution`: autoriza ejecutar los tests del repositorio en baseline y candidata.

El informe combinado incluye resultado de aplicación, comparación estática, validación pareada, aprobaciones, errores y evaluación final. Estados de tests como `both_passed`, `candidate_regression`, `candidate_only_passes`, `both_failed` o `inconclusive` describen resultados observados; no equivalen por sí solos a una mejora demostrada.

La candidata modificada se conserva para inspección incluso si falla. No hay rollback automático, merge ni deploy. El repositorio fuente y baseline no son destinos de aplicación del parche.

## 5. Validaciones locales registradas

Resultados comunicados por el usuario el **14-12-2026** en Windows:

- `tests/test_patch_generation.py`: 10 tests aprobados.
- `tests/test_candidate_validation.py`: 7 tests aprobados.
- Suite completa: terminó correctamente.
- `evo release-check`: terminó correctamente, 15/15 controles.
- Ayuda de `repo experiment`: ejecutó correctamente.
- Preparación real de workspace: completada con 98 archivos copiados; baseline y candidate separados; el reporte indicó que el repositorio fuente no fue modificado.

La suite completa y el release-check fueron ejecutados localmente; estos resultados no deben presentarse como una ejecución de CI ni como validación Linux. El primer `draft-opportunity` sobre ese workspace todavía debe ejecutarse y su propuesta debe revisarse antes de autorizar un experimento.

## 6. Límites de seguridad y de interpretación

- Los tests ejecutan código del repositorio con los permisos del usuario. El runner **no es un sandbox del sistema operativo**: no bloquea red, procesos secundarios ni acceso al filesystem.
- Usar `validate`, `validate-pair` y `experiment` únicamente con repositorios confiables. Para código no confiable hace falta una VM o sandbox real.
- La comparación estática mide señales del escáner, no calidad global, equivalencia de comportamiento ni rendimiento.
- La comparación pareada actual es pass/fail; no calcula significancia estadística ni causalidad.
- Ollama propone; no decide. La aprobación humana sigue siendo obligatoria.
- No hay auto-merge, despliegue ni modificación automática del repositorio original.

**Criterio de éxito:** una mejora solo puede afirmarse cuando la hipótesis, el cambio exacto, las pruebas pertinentes y una métrica relevante muestran un resultado reproducible frente a la baseline.
