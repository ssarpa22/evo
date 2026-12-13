# Preparación del entorno en Windows

Esta guía instala las herramientas de desarrollo sin contratar servicios ni usar APIs pagas. Ejecutar cada bloque por separado en una ventana nueva de PowerShell cuando corresponda.

## 1. Verificar Windows

Ollama para Windows requiere Windows 10 versión 22H2 o posterior. El equipo relevado confirma Windows 10 Home Single Language, versión 22H2, compilación 19045; por lo tanto, cumple el requisito mínimo de versión.

Ejecutar:

```powershell
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber
```

Si el equipo no está en Windows 10 22H2 (build 19045) o posterior, no instalar Ollama todavía.

Referencias:
- [Requisitos de Ollama para Windows](https://github.com/ollama/ollama/blob/main/docs/windows.mdx)
- [Estado de soporte de Windows 10](https://www.microsoft.com/windows/extended-security-updates)

Windows 10 terminó su soporte estándar el 14 de octubre de 2025. El programa de actualizaciones de seguridad extendidas para consumidores puede proporcionar actualizaciones críticas hasta el 12 de octubre de 2027 a los equipos elegibles y enrolados. Comprobar el estado del dispositivo en Windows Update; no asumir que el equipo está enrolado.

## 2. Instalar Python

Python no está disponible mediante el comando `python` en la sesión relevada. La documentación oficial recomienda el Python Install Manager para Windows.

Primero comprobar si WinGet está disponible:

```powershell
winget --version
```

Si responde con una versión, instalar el administrador oficial:

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity
```

Después, cerrar PowerShell, abrir una ventana nueva e instalar un runtime estable de Python 3.12:

```powershell
py install 3.12
```

Verificar:

```powershell
py --version
python --version
where.exe python
```

Si WinGet no está disponible, descargar el Python Install Manager desde [python.org/downloads](https://www.python.org/downloads/) o instalarlo desde Microsoft Store. Elegir el publicado por Python Software Foundation.

Documentación oficial: [Using Python on Windows](https://docs.python.org/3/using/windows.html).

## 3. Preparar el proyecto Python

Cuando el repositorio esté clonado en la computadora, abrir PowerShell en su carpeta y ejecutar:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
```

Si PowerShell bloquea la activación del entorno, no cambiar la política de ejecución del sistema a ciegas. Se puede usar directamente el ejecutable del entorno:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
```

## 4. Instalar Ollama (solo después de verificar Windows)

Requisitos publicados para Ollama en Windows: Windows 10 22H2 o posterior. La instalación de la aplicación necesita aproximadamente 4 GB, además del espacio que ocupen los modelos descargados.

Instalador oficial: [ollama.com/download/windows](https://ollama.com/download/windows).

Después de instalar, abrir una nueva ventana de PowerShell y comprobar:

```powershell
ollama --version
ollama list
```

No descargar todavía modelos grandes. Primero ejecutaremos una prueba corta con un modelo pequeño y mediremos latencia, RAM, CPU y temperatura. La HD 620 no se considera acelerador garantizado; el punto de partida será CPU y un solo modelo a la vez.

## 5. Principio de instalación

No instalar n8n, servidores adicionales, bases de datos externas ni paquetes de agentes antes de que el núcleo de EVO los necesite. El MVP debe empezar con Python, SQLite y Git. Ollama es un adaptador opcional y desacoplado.
