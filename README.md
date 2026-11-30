# ROS2 Virtual Lab — Instructor Console V0.3

La [aplicación de escritorio del instructor](docs/instructor_application.md) inicia y administra el servidor y CoppeliaSim desde Windows. Se desarrolla en `feature/instructor-desktop`, basada en la versión modular `v0.2.0-rc1`. El inicio por consola sigue disponible para diagnóstico.

Para el relator, abra `instructor_app/release/win-unpacked/ROS2VirtualLab.exe` o instale el paquete de `instructor_app/release`. En Dashboard seleccione **Iniciar laboratorio** y copie el comando ROS 2 correspondiente. Los artefactos se crean con `scripts/build_instructor.ps1`; la [guía de la consola](docs/instructor_application.md) explica el uso y el desarrollo.

## Servidor por consola y versión preservada

La [guía modular para docentes](docs/modular_training.md) describe el cliente ROS 2 dividido en repositorios independientes. La V0.1 funcional está preservada en el tag `v0.1.0`; el cliente anterior permanece como respaldo en `ros2_ws/src`.

Laboratorio LAN para conectar Raspberry Pi con ROS 2 Jazzy a un mundo compartido en CoppeliaSim sobre Windows 11. Cada Pi ejecuta sus propios nodos y sus tópicos locales; el servidor Windows asigna un robot y traduce comandos y sensores por WebSocket. La V0.1 es una prueba de arquitectura, no un sistema de navegación.

## Requisitos

Windows 11, Python 3.12, [CoppeliaSim 4.10](https://www.coppeliarobotics.com/) con ZeroMQ Remote API en el puerto 23000. El cliente Python ZeroMQ es de protocolo 2.x. En Raspberry Pi: ARM64, Ubuntu Server 24.04, ROS 2 Jazzy, Python 3.12 y red LAN. No se instala ROS 2 en Windows ni se requiere Docker o WSL.

## Inicio rápido

En PowerShell, dentro del repositorio y con CoppeliaSim abierto:

```powershell
.\scripts\install_server.ps1
# Opcional al cambiar geometría o reconstruir los binarios incluidos:
.\scripts\generate_scene.ps1
```

Abra `simulation\scenes\virtual_lab.ttt` en CoppeliaSim y deje el programa abierto. En otra terminal:

```powershell
.\scripts\start_server.ps1
```

Para probar solo el protocolo y las sesiones, sin CoppeliaSim:

```powershell
.\scripts\start_server.ps1 --mock
.\.venv\Scripts\python.exe tests\mock_clients.py --count 2
```

En la Raspberry Pi, después de clonar:

```bash
bash scripts/install_raspberry.sh
source /opt/ros/jazzy/setup.bash
source ros2_ws/install/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 launch robot_bringup virtual_robot.launch.py server_host:=192.168.1.100 participant_name:=docente01
```

En otra terminal de la misma Pi, exporte las mismas variables y fuentes y ejecute `ros2 run teleop_twist_keyboard teleop_twist_keyboard`. Sustituya la IP por la del servidor Windows.

## Contenido

- `server/`: protocolo, sesiones, backend simulado y adaptador CoppeliaSim.
- `simulation/`: generador, controlador Lua y archivos reales `.ttt` y `.ttm` generados en CoppeliaSim 4.10.
- `ros2_ws/src/`: cuatro paquetes ROS 2 `ament_python`.
- `config/`: parámetros del servidor y la geometría física.
- `scripts/`: instalación y ejecución repetibles.
- `tests/`: pruebas unitarias, integración simulada y clientes sin ROS.
- `docs/` y `activities/`: instrucciones en español.

Consulte [arquitectura](docs/architecture.md), [protocolo](docs/protocol.md), [Windows](docs/windows_installation.md), [Raspberry](docs/raspberry_installation.md), [primera prueba](docs/first_test.md), [validación](docs/validation.md) y [problemas comunes](docs/troubleshooting.md).

**Seguridad:** utilice una LAN de confianza. El WebSocket no tiene cifrado ni cuentas, y la API ZeroMQ de CoppeliaSim puede escuchar en todas las interfaces por defecto. Bloquee el puerto 23000 con el firewall de Windows para permitir solo localhost y no exponga ninguno de los puertos a Internet.

## Estado de validación

El núcleo simulado pasó tres pruebas y la integración directa con CoppeliaSim 4.10 pasó con dos robots, encoders y LiDAR real. Una lectura LiDAR de diez robots tardó 0,284 s, por lo que la meta de 5 Hz a diez participantes sigue pendiente. El servidor WebSocket completo y los paquetes ROS 2 deben probarse en Python 3.12 y Raspberry Pi Jazzy. Vea [resultados](docs/validation.md).
