# Relevamiento inicial de hardware

**Fecha del relevamiento:** 13 de diciembre de 2026  
**Origen:** salida de comandos PowerShell proporcionada por el usuario.

## Equipo

| Recurso | Resultado |
|---|---|
| CPU | Intel Core i7-7500U @ 2.70 GHz |
| Núcleos / hilos | 2 núcleos / 4 hilos (especificación del procesador) |
| RAM | 15,92 GB |
| GPU | Intel HD Graphics 620 |
| Sistema operativo | Windows 10 Home Single Language, 64 bits; versión 22H2, compilación 19045 |
| Espacio libre en C: | 170,23 GB |

## Herramientas verificadas

| Herramienta | Resultado | Interpretación |
|---|---|---|
| Git | 2.56.1.windows.1 | Disponible en PowerShell |
| Python | No encontrado; se mostró el mensaje de alias de Microsoft Store | Python no está disponible mediante el comando `python`; comprobar instalación y PATH antes de concluir que no existe ningún runtime |
| Ollama | Comando no reconocido | No está disponible mediante el PATH actual; comprobar instalación antes de usarlo |

## Consecuencias de diseño

- El CPU de dos núcleos es la limitación principal para inferencia local.
- No se debe asumir que la Intel HD 620 servirá como acelerador compatible para los modelos elegidos.
- El sistema debe poder funcionar sin inferencia local: memoria, registro, evaluación determinista y orquestación son tareas separadas del modelo.
- Ejecutar un único modelo a la vez y limitar procesos concurrentes.
- Empezar con modelos pequeños y medir la latencia real antes de elegir uno.
- Evitar ciclos de inferencia constantes; utilizar eventos y trabajos programados.
- Mantener margen de RAM y CPU para Windows y el uso cotidiano de la notebook.

## Próximas comprobaciones

1. Instalar Python desde una fuente oficial y habilitar el lanzador/ajuste de PATH.
2. Abrir una nueva ventana de PowerShell y comprobar `py --version`, `python --version` y `where.exe python`.
3. Evaluar la instalación de Ollama y descargar un modelo pequeño solo después de revisar espacio y memoria disponibles.
4. Medir temperatura, consumo de RAM y tiempo de respuesta durante una prueba corta.

## Nota sobre Windows

La salida relevada confirma Windows 10 Home Single Language, versión 22H2, compilación 19045. Cumple el requisito de Ollama para Windows 10 22H2 o posterior. Windows 10 terminó el soporte estándar el 14 de octubre de 2025. El programa de actualizaciones extendidas para consumidores puede proporcionar actualizaciones críticas hasta el 12 de octubre de 2027 a los dispositivos elegibles y enrolados; verificar el estado real en Windows Update. Referencias: [requisitos de Ollama](https://github.com/ollama/ollama/blob/main/docs/windows.mdx) y [Windows ESU](https://www.microsoft.com/windows/extended-security-updates).

Antes de dejar servicios expuestos a internet o habilitar ejecución autónoma permanente, verificar el estado actual de actualizaciones y soporte de seguridad de Windows. No publicar puertos de Ollama ni interfaces administrativas en la red.
