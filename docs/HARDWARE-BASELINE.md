# Relevamiento inicial de hardware

**Fecha del relevamiento:** 13 de diciembre de 2026  
**Origen:** salida de comandos PowerShell proporcionada por el usuario.

## Equipo

| Recurso | Resultado |
|---|---|
| CPU | Intel Core i7-7500U @ 2.70 GHz |
| Núcleos / hilos | 2 núcleos / 4 hilos |
| RAM | 15,92 GB |
| GPU | Intel HD Graphics 620 |
| Sistema operativo | Windows 10 Home Single Language, 64 bits; versión 22H2, compilación 19045 |
| Espacio libre en C: | 170,23 GB al momento del relevamiento |

## Herramientas verificadas

| Herramienta | Resultado | Interpretación |
|---|---|---|
| Git | 2.56.1.windows.1 | Disponible en PowerShell |
| Python | 3.12.10 | Verificado mediante el lanzador `py` y el entorno virtual del proyecto |
| Entorno virtual | Creado | El ejecutable `.venv\Scripts\python.exe` ejecutó EVO y los tests |
| Ollama | No disponible en PATH durante el último diagnóstico | El comando no fue encontrado y el servidor local no respondió; todavía no hay inferencia local confirmada |

## Validación práctica del equipo

El usuario pudo inicializar EVO, ejecutar su diagnóstico, completar la suite base de 6 tests y ejecutar dos ciclos del benchmark sintético. Esto confirma que el equipo puede desarrollar y ejecutar el núcleo Python/SQLite.

La inferencia local aún no fue medida. No se deben estimar velocidades ni asegurar aceleración por GPU sin una prueba real.

## Consecuencias de diseño

- El CPU de dos núcleos es la limitación principal para inferencia local.
- No se debe asumir que la Intel HD 620 servirá como acelerador compatible para los modelos elegidos.
- El sistema debe poder funcionar sin inferencia local: memoria, registro, evaluación determinista y orquestación son tareas separadas del modelo.
- Ejecutar un único modelo a la vez y limitar procesos concurrentes.
- Empezar con modelos pequeños y medir la latencia real antes de elegir uno.
- Evitar ciclos de inferencia constantes; utilizar eventos y trabajos programados.
- Mantener margen de RAM y CPU para Windows y el uso cotidiano de la notebook.

## Próximas comprobaciones

1. Instalar Ollama desde su sitio oficial, si se decide avanzar con inferencia local.
2. Abrir una nueva ventana de PowerShell y comprobar `ollama --version` y `ollama list`.
3. Descargar un modelo pequeño solo después de revisar espacio y memoria.
4. Medir latencia, RAM, CPU y temperatura durante una prueba corta.
5. Confirmar que el equipo puede seguir usándose con normalidad mientras el modelo responde.

## Nota sobre Windows

La salida relevada confirma Windows 10 Home Single Language, versión 22H2, compilación 19045. Cumple el requisito mínimo de versión de Ollama para Windows 10 22H2 o posterior. Windows 10 terminó el soporte estándar el 14 de octubre de 2025. El programa de actualizaciones extendidas para consumidores puede proporcionar actualizaciones críticas hasta el 12 de octubre de 2027 a los dispositivos elegibles y enrolados; verificar el estado real en Windows Update.

Referencias:
- [Requisitos de Ollama para Windows](https://github.com/ollama/ollama/blob/main/docs/windows.mdx)
- [Windows Extended Security Updates](https://www.microsoft.com/windows/extended-security-updates)

Antes de dejar servicios expuestos a internet o habilitar ejecución autónoma permanente, verificar el estado actual de actualizaciones y soporte de seguridad de Windows. No publicar puertos de Ollama ni interfaces administrativas en la red.
