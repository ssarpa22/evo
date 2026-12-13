# EVO

**EVO** es un proyecto personal y experimental para construir un sistema local de agentes capaz de observar su funcionamiento, detectar oportunidades de mejora, formular hipótesis, probar cambios de forma aislada y conservar únicamente los que demuestren resultados mejores.

El proyecto es independiente de Lazo Sur. Su objetivo es desarrollar una infraestructura personal de automatización y experimentación que pueda ampliarse progresivamente.

> **Definición honesta:** EVO no modifica los pesos ni el entrenamiento interno de ChatGPT. Puede mejorar el software que lo rodea —memoria, instrucciones, herramientas, procesos, evaluaciones y selección de modelos— y experimentar con modelos locales. Cada mejora debe demostrarse mediante pruebas reproducibles.

## Objetivos

1. Mantener memoria e historial de ejecuciones.
2. Ejecutar tareas mediante herramientas controladas.
3. Medir calidad, fiabilidad, tiempo y consumo.
4. Detectar problemas y formular hipótesis de mejora.
5. Probar cambios en un entorno aislado.
6. Comparar una versión candidata contra una versión estable.
7. Incorporar o revertir cambios según resultados verificables.

## Principios de diseño

- **Mejora demostrable:** una modificación no es una mejora hasta superar criterios de evaluación definidos.
- **Seguridad primero:** los experimentos no pueden modificar directamente la versión estable.
- **Reversibilidad:** toda modificación debe quedar versionada y poder revertirse.
- **Costo cero como objetivo inicial:** priorizar software libre y ejecución local; no depender de APIs pagas.
- **Eficiencia:** no ejecutar inferencias continuamente sin una tarea útil.
- **Transparencia:** registrar qué cambió, por qué, cómo se probó y qué resultado obtuvo.
- **Control humano:** mantener aprobación humana para acciones externas, destructivas, sensibles o con costo.

## Arquitectura

| Componente | Responsabilidad |
|---|---|
| Orquestador | Coordinar ciclos y tareas |
| Adaptador de modelos | Conectar modelos locales sin acoplar el sistema a uno solo |
| Memoria | Guardar eventos, resultados, conocimiento y experimentos |
| Observador | Medir funcionamiento y detectar anomalías |
| Motor de experimentos | Proponer y ejecutar cambios aislados |
| Evaluador | Comparar candidatos con pruebas reproducibles |
| Registro de versiones | Conservar historial y permitir rollback |
| Políticas | Limitar permisos, recursos y acciones |

Documentación: [Arquitectura](docs/ARCHITECTURE.md), [Hoja de ruta](docs/ROADMAP.md), [Configuración de Windows](docs/SETUP-WINDOWS.md) y [Hardware](docs/HARDWARE-BASELINE.md).

## Hardware inicial

El primer entorno de desarrollo es una notebook con:

- Intel Core i7-7500U (2 núcleos / 4 hilos).
- 15,92 GB de RAM.
- Intel HD Graphics 620, sin GPU dedicada para IA.
- Windows 10 Home Single Language de 64 bits, versión 22H2 (build 19045).

Este hardware permite desarrollar el núcleo, la memoria, las pruebas y la orquestación. La inferencia local será el principal límite de rendimiento; por eso se probarán modelos pequeños y ejecución secuencial. La HD 620 no se considera un acelerador de inferencia garantizado.

El relevamiento y el estado de las herramientas están en [docs/HARDWARE-BASELINE.md](docs/HARDWARE-BASELINE.md).

## Ejecutar el prototipo

Con Python 3.12 instalado, clonar el repositorio y entrar en la rama de trabajo:

```powershell
git clone https://github.com/ssarpa22/evo.git
cd evo
git checkout feat/chatgpt-assisted-validation-trial
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m evo init
.\.venv\Scripts\python.exe -m evo doctor
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo cycle --count 2
.\.venv\Scripts\python.exe -m evo status
.\.venv\Scripts\python.exe -m evo history
```

No se necesitan paquetes externos. Los datos quedan en el directorio de datos del usuario (`%LOCALAPPDATA%\EVO` en Windows), no dentro del repositorio.

El benchmark actual optimiza una política de reintentos sobre una carga **sintética y determinista**. Esto valida una parte del ciclo de hipótesis, búsqueda acotada, evaluación, persistencia y rechazo de cambios. No es una medición de producción ni una mejora de la inteligencia de un modelo.

## Primera prueba asistida por IA

Se documentó una primera prueba manual en la que ChatGPT (GPT-6) inspeccionó el código y propuso endurecer la validación de entradas de `RetryPolicy`. La propuesta quedó en una rama separada con tests añadidos; está pendiente de validación local.

Esta prueba **no integra ChatGPT dentro de EVO** ni le da ejecución autónoma. El modelo actúa como generador externo de hipótesis; los tests y las políticas determinan si la propuesta puede aceptarse.

Ver [docs/CHATGPT-ASSISTED-TRIAL.md](docs/CHATGPT-ASSISTED-TRIAL.md).

## Criterio de éxito del MVP

EVO podrá considerarse un prototipo funcional cuando pueda:

- iniciar y finalizar ciclos sin intervención constante;
- guardar eventos y resultados de forma persistente;
- ejecutar una batería de pruebas reproducible;
- recibir propuestas estructuradas de un modelo;
- probar cambios en aislamiento;
- rechazar cambios que fallen o no mejoren los indicadores;
- conservar un informe de cada experimento;
- recuperarse de una ejecución fallida sin dañar la versión estable.

El primer objetivo operativo será completar **100 ciclos de experimentación controlados**, no realizar 100 modificaciones arbitrarias.

## Estado actual

**Fase:** núcleo determinista v0.1 ejecutado localmente; primera propuesta asistida por ChatGPT en validación.

- [x] Repositorio, arquitectura y documentación inicial.
- [x] Hardware inicial relevado.
- [x] Git y Python 3.12.10 verificados.
- [x] Entorno virtual creado y ejecutable local verificado.
- [x] CLI, orquestador y memoria SQLite implementados.
- [x] Benchmark determinista y búsqueda de 72 candidatos ejecutados.
- [x] Suite base de 6 tests aprobada localmente antes de esta rama.
- [x] Dos ciclos locales ejecutados: uno aceptó una política mejor en el benchmark sintético y el siguiente no encontró una mejora adicional.
- [x] Health check opcional de Ollama implementado.
- [ ] Instalar y medir Ollama/modelo local (en el último diagnóstico, el comando no estaba disponible y el servidor no respondía).
- [ ] Ejecutar los tests ampliados de la rama de prueba asistida por ChatGPT.
- [ ] Implementar una interfaz mock de generador de propuestas.
- [ ] Implementar adaptador de generación local.
- [ ] Laboratorio de experimentos aislado con tests y rollback.
- [ ] Ciclo programado, monitorizado y con límites de recursos.

Los resultados sintéticos y las pruebas locales no deben presentarse como mejoras de inteligencia o de rendimiento real.

## Límites de seguridad

En las primeras versiones EVO no tendrá permiso para:

- modificar su versión estable directamente;
- ejecutar comandos arbitrarios fuera de un espacio de trabajo autorizado;
- leer secretos, contraseñas o claves privadas;
- realizar compras, contratar servicios o generar gastos;
- publicar mensajes, modificar servicios externos o desplegar a producción sin aprobación;
- desactivar sus registros, evaluaciones o controles de seguridad.

Las propuestas de un modelo se consideran datos no confiables. El modelo no decide su propia aceptación ni puede cambiar los criterios de evaluación.

## Filosofía

**EVO no debe afirmar que mejoró: debe demostrarlo.**
