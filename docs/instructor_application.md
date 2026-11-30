# ROS2 Virtual Lab — Instructor Console V0.3

Aplicación de escritorio Windows 11 para administrar el servidor Python 3.12 y CoppeliaSim 4.10. La rama `feature/instructor-desktop` deriva de `feature/modular-ros-client`. El protocolo V1 y V2 de los participantes permanece compatible con los nueve repositorios modulares `v0.2.0`. `main` y el tag `v0.1.0` conservan la versión anterior.

## Arquitectura

- React, Vite, TypeScript, Tailwind y Lucide presentan los estados y controles. El renderer no accede a Node.js.
- Electron Main inicia y detiene Python, detecta CoppeliaSim, guarda preferencias en AppData, enumera interfaces IPv4 y captura registros. El preload expone únicamente operaciones IPC concretas.
- El servidor Python conserva WebSocket de participantes en `0.0.0.0:8765` por defecto. Un canal WebSocket administrativo separado escucha únicamente en `127.0.0.1:8766` y requiere un token aleatorio nuevo en cada inicio. El token no se entrega al renderer.
- Todas las consultas de pose y operaciones sobre CoppeliaSim usan el ejecutor serializado del servidor. La consola no abre otra conexión ZeroMQ.

## Uso

1. Instale CoppeliaSim 4.10 Edu y abra `ROS2VirtualLab.exe`.
2. En Configuración, seleccione el ejecutable de CoppeliaSim si no se detecta. La escena incluida `virtual_lab.ttt` está seleccionada por defecto.
3. En Dashboard, compruebe la IPv4 de la interfaz correcta y pulse **Iniciar laboratorio**. Si CoppeliaSim ya estaba abierto, la consola intentará conectarse a su escena actual sin reemplazarla. Si lo abre la consola, carga la escena seleccionada mediante `-f`.
4. Comparta los comandos ROS 2 de conexión o bringup. El puerto y la IP de la consola corresponden a los launch files reales de los módulos.
5. Observe robots, pose global, watchdog y registros. **Detener laboratorio** ordena detener ruedas y conexiones antes de cerrar Python. CoppeliaSim abierto por el usuario permanece abierto.

Una IPv4 visible no demuestra que la Raspberry tenga ruta a Windows. Si están en subredes sin enrutamiento, cambie la red o configure manualmente la conectividad. La aplicación no altera el firewall ni crea túneles.

## Desarrollo

Desde la raíz del repositorio en PowerShell:

```powershell
.\scripts\install_instructor.ps1
.\scripts\start_instructor.ps1
```

`start_server.ps1` sigue disponible para diagnóstico independiente. Para pruebas Python:

```powershell
.\.venv\Scripts\python.exe -m pip install -r server\requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

## Distribución

```powershell
.\scripts\build_instructor.ps1
```

El script construye Python con PyInstaller en modo `onedir`, luego Electron Builder genera la carpeta ejecutable y, cuando el entorno lo permite, el instalador NSIS y la versión portable. Artefactos esperados:

- `instructor_app/release/win-unpacked/ROS2VirtualLab.exe`
- `instructor_app/release/ROS2VirtualLab-Setup-0.3.0.exe`
- `instructor_app/release/ROS2VirtualLab-Portable-0.3.0.exe`

El ejecutable incluye backend, escena, modelo, Lua y YAML; CoppeliaSim sigue siendo externo. Las preferencias, copia editable de YAML y registros rotativos se guardan en la carpeta de datos del usuario de Electron. El proyecto no versiona `node_modules`, `.venv` ni binarios de construcción.

## Alcance y límites

La vista 2D usa los límites y obstáculos conocidos de `virtual_lab.ttt` y las poses globales reales obtenidas de CoppeliaSim. Para otras escenas compatibles, la visualización 2D de geometría queda deshabilitada hasta disponer de metadatos reales. Un archivo `.ttt` seleccionado se verifica al conectar al controlador de laboratorio; la consola no reemplaza automáticamente escenas ajenas abiertas.

La telemetría del servidor indica los datos enviados, no prueba que `/scan`, `/odom` u otros nodos se estén ejecutando en la Raspberry. El bloqueo descarta comandos recibidos durante el bloqueo y requiere un comando nuevo después de habilitar. No se incluye reinicio de posición ni edición física avanzada.

## Validación realizada el 30 de noviembre de 2026

- `pytest tests -q`: 20 pruebas y 4 subpruebas aprobadas. `npm run build`: TypeScript y Vite aprobados.
- PyInstaller inició el backend empaquetado en modo simulado; un cliente V2 apareció en el estado administrativo, se bloqueó y el proceso terminó con código 0.
- La Raspberry física `192.168.0.136`, con Jazzy y los módulos `v0.2.0`, ejecutó bringup sobre un túnel SSH manual porque Windows y la Raspberry estaban en subredes diferentes. Se observaron `/scan`, `/odom` y `/encoders`.
- Publicar `/cmd_vel` generó velocidades de rueda medidas de aproximadamente 2,55 rad/s y desplazamiento global en CoppeliaSim. El bloqueo global, con el publicador activo, redujo las velocidades medidas a prácticamente cero. Tras parar el publicador y desbloquear, no se reanudó el movimiento sin comandos nuevos.
- La desconexión administrativa retiró el participante. El servidor permaneció activo con cero participantes y pudo detenerse y reiniciarse limpiamente.
- Electron Builder generó carpeta ejecutable, instalador NSIS y versión portable. La versión portable se copió a `%TEMP%` y abrió procesos de Electron desde esa ruta, fuera del repositorio. No se completó una inspección visual automatizada ni una prueba manual de clics en las cinco páginas porque el servicio de control de ventanas no estaba disponible. El instalador NSIS no se ejecutó.

La escena de CoppeliaSim estaba inicialmente abierta con otro contenido; no fue reemplazada por la aplicación. Se probó el servidor cuando el usuario abrió `virtual_lab.ttt`.
