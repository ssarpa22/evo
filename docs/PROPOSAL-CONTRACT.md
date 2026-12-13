# Contrato de propuestas EVO v1

**Versión:** 1.0  
**Estado:** recepción, validación y persistencia implementadas. La evaluación de contenido es un triage léxico versionado; sus snapshots y decisiones humanas se documentan en `PROPOSAL-EVALUATION.md`.

## Propósito

Separar la generación de ideas de la decisión de aceptarlas. ChatGPT, Ollama, una persona o un generador mock pueden entregar una propuesta; EVO la trata como dato no confiable, valida el contrato y la registra. Ningún campo es una orden para ejecutar código.

## Campos exactos

El objeto JSON debe contener exactamente estos campos:

| Campo | Tipo | Regla |
|---|---|---|
| `schema_version` | string | Exactamente `"1.0"` |
| `title` | string | Obligatorio, máximo 120 caracteres |
| `problem` | string | Obligatorio, máximo 2.000 caracteres |
| `hypothesis` | string | Obligatorio, máximo 2.000 caracteres |
| `proposed_change` | string | Obligatorio, máximo 4.000 caracteres |
| `expected_benefit` | string | Obligatorio, máximo 1.500 caracteres |
| `risks` | array de strings | Entre 1 y 8; cada elemento máximo 500 caracteres |
| `validation_plan` | array de strings | Entre 1 y 8; cada elemento máximo 500 caracteres |
| `scope` | string | `documentation`, `tests`, `benchmark`, `runtime` o `architecture` |
| `created_by` | string | Obligatorio, máximo 80 caracteres |

Se acepta UTF-8 con o sin BOM (útil para archivos creados desde Windows PowerShell). No se permiten claves faltantes o adicionales, claves duplicadas, valores vacíos, tipos incorrectos, JSON no estándar (`NaN`, `Infinity`) ni archivos mayores de 64 KiB. Los textos se recortan en los extremos y se rechazan caracteres de control no permitidos.

## Ejemplo

```json
{
  "schema_version": "1.0",
  "title": "Evitar repetir propuestas equivalentes",
  "problem": "Una misma idea podría enviarse varias veces y llenar el historial.",
  "hypothesis": "Una huella estable del contenido permite deduplicar reenvíos equivalentes.",
  "proposed_change": "Normalizar el JSON y calcular SHA-256 antes de insertar la propuesta.",
  "expected_benefit": "Menos ruido en el historial y menos trabajo repetido.",
  "risks": ["Cambios en la normalización pueden cambiar la huella entre versiones."],
  "validation_plan": ["Enviar dos documentos equivalentes con distinto formato.", "Comprobar que ambos resuelven al mismo registro."],
  "scope": "architecture",
  "created_by": "chatgpt-manual"
}
```

## CLI

```powershell
.\.venv\Scripts\python.exe -m evo proposal add --file .\proposal.json
.\.venv\Scripts\python.exe -m evo proposal list
.\.venv\Scripts\python.exe -m evo proposal show ID_DE_PROPUESTA
```

Usar `--home C:\ruta\temporal` antes de `proposal` para aislar pruebas.

## Identidad y deduplicación

EVO normaliza el contenido validado, serializa las claves en orden estable y calcula SHA-256. El ID de propuesta es UUID; la huella identifica el contenido. Dos envíos con el mismo contenido normalizado conservan un solo registro. El primer registro mantiene su procedencia y fecha.

La huella no prueba autoría ni confianza: solo identifica contenido equivalente.

## Estados

Una propuesta nueva queda en estado `received`. No se debe interpretar como aprobada, evaluada, segura ni lista para ejecución. Las evaluaciones persistidas y decisiones humanas se almacenan como historial separado; no cambian este estado. Ninguna decisión autoriza ejecución.

## Frontera de confianza

- Todo texto puede contener instrucciones maliciosas o engañosas; debe mostrarse como texto y no interpretarse como comandos.
- El contrato no admite scripts, rutas de archivos, comandos de shell ni diffs ejecutables.
- La recepción no llama a Ollama, no accede a la red y no modifica la política activa.
- El generador no puede decidir sus propios criterios de aceptación.
- La siguiente etapa debe comprobar coherencia y testabilidad antes de crear un experimento.
