# EVO

**EVO** es un proyecto personal y experimental para construir un sistema local de agentes capaz de observar su propio funcionamiento, detectar oportunidades de mejora, proponer cambios, probarlos en entornos aislados y conservar únicamente los que demuestren resultados mejores.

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

## Arquitectura prevista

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

Ver [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/ROADMAP.md](docs/ROADMAP.md) y [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md).

## Hardware inicial

El primer entorno de desarrollo es una notebook con:

- Intel Core i7-7500U (2 núcleos / 4 hilos).
- 15,92 GB de RAM.
- Intel HD Graphics 620, sin GPU dedicada para IA.
- Windows 10 Home Single Language de 64 bits.
- 170,23 GB libres en la unidad C: al relevar el equipo.

Este hardware permite desarrollar el núcleo, la memoria, las pruebas y la orquestación. La inferencia local será el principal límite de rendimiento; por eso se probarán modelos pequeños y ejecución secuencial.

El relevamiento completo y el estado de las herramientas están en [docs/HARDWARE-BASELINE.md](docs/HARDWARE-BASELINE.md).

## Ejecutar el primer prototipo

Con Python 3.12 instalado, clonar el repositorio y entrar en la rama del prototipo:

```powershell
git clone https://github.com/ssarpa22/evo.git
cd evo
git checkout feat/evo-core-v0.1
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m evo init
.\\.venv\\Scripts\\python.exe -m evo doctor
.\\.venv\\Scripts\\python.exe -m unittest discover -v
.\\.venv\\Scripts\\python.exe -m evo cycle --count 2
.\\.venv\\Scripts\\python.exe -m evo status
.\\.venv\\Scripts\\python.exe -m evo history
```

No se necesitan paquetes externos. Los datos quedan en el directorio de datos del usuario (`%LOCALAPPDATA%\\EVO` en Windows), no dentro del repositorio.

El primer experimento optimiza una política de reintentos sobre una carga **sintética y determinista**. Esto valida el ciclo de hipótesis, búsqueda acotada, evaluación, persistencia y rechazo de cambios sin darle al modelo permiso para editar o ejecutar código. No es todavía una mejora de la inteligencia del modelo ni una medición de rendimiento en producción.

Detalles: [docs/CORE-IMPLEMENTATION.md](docs/CORE-IMPLEMENTATION.md).

## Criterio de éxito del primer MVP

EVO podrá considerarse un prototipo funcional cuando pueda:

- iniciar y finalizar ciclos sin intervención constante;
- guardar eventos y resultados de forma persistente;
- ejecutar una batería de pruebas reproducible;
- generar una propuesta de cambio;
- probarla en aislamiento;
- rechazar cambios que fallen o no mejoren los indicadores;
- conservar un informe de cada experimento;
- recuperarse de una ejecución fallida sin dañar la versión estable.

El primer objetivo operativo será completar **100 ciclos de experimentación controlados**, no realizar 100 modificaciones arbitrarias.

## Estado actual

**Fase:** prototipo de núcleo implementado en la rama `feat/evo-core-v0.1`; pendiente de ejecución y verificación en la notebook.

- [x] Repositorio creado.
- [x] Hardware inicial relevado.
- [x] Git disponible.
- [ ] Python instalado y verificado.
- [ ] Motor local instalado y evaluado.
- [x] CLI y orquestador iniciales (implementados; ejecución local pendiente).
- [x] Memoria SQLite y registro de eventos (implementados; ejecución local pendiente).
- [x] Benchmark determinista y búsqueda acotada de políticas (implementados; validar en Windows).
- [x] Pruebas unitarias escritas (pendiente confirmar resultado local/CI).
- [x] Comprobación de disponibilidad del servidor Ollama (solo health check; generación todavía no integrada).
- [ ] Laboratorio de experimentos.
- [ ] Ciclo programado y monitorizado.

## Límites de seguridad

En las primeras versiones EVO no tendrá permiso para:

- modificar su versión estable directamente;
- ejecutar comandos arbitrarios fuera de un espacio de trabajo autorizado;
- leer secretos, contraseñas o claves privadas;
- realizar compras, contratar servicios o generar gastos;
- publicar mensajes, modificar servicios externos o desplegar a producción sin aprobación;
- desactivar sus registros, evaluaciones o controles de seguridad.

Las capacidades se ampliarán de manera gradual y con pruebas.

## Filosofía

**EVO no debe afirmar que mejoró: debe demostrarlo.**
