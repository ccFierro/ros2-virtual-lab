# Validación realizada el 29 de noviembre de 2026

Entorno disponible: Windows y CoppeliaSim Edu 4.10.0 rev. 0. El simulador se inició en modo sin interfaz `-H` con ZeroMQ en el puerto 23000. Un Python 3.14.7 embebido en otro programa, con el cliente ZeroMQ disponible, ejecutó el generador y las pruebas directas. La configuración de destino sigue siendo Python 3.12. El proceso de Coppelia mostró un aviso de que su *wrapper* Python no encuentra `zmq`, pero el servidor ZeroMQ y el controlador Lua sí funcionaron.

En Raspberry Pi se verificó Ubuntu Server 24.04.5 ARM64, Python 3.12.3, ROS 2 Jazzy y `websockets` 10.4 desde APT.

Comprobaciones ejecutadas:

- `python -m compileall -q server simulation ros2_ws/src tests`: pasó; verifica sintaxis Python.
- `python tests/smoke_core.py`: 3 pruebas pasaron; protocolo, sesiones, backend simulado y cinemática.
- Los 3 scripts PowerShell pasaron el parser; 5 archivos XML/URDF se analizaron correctamente.
- `python simulation/generate_scene.py`: creó `simulation/models/virtual_robot.ttm` y `simulation/scenes/virtual_lab.ttt` reales. La escena se abrió de nuevo por ZeroMQ.
- `python tests/check_coppelia.py`: pasó con dos robots físicos independientes. El primero avanzó con comando, el segundo permaneció casi inmóvil; hubo ticks de encoder y 360 retornos LiDAR entre 0,75 y 5,43 m. Al conducirlo contra el muro este, el centro quedó en x=2,66 m sin atravesarlo. `stopRobot` dejó ambos objetivos de velocidad de rueda en cero.
- `python tests/check_coppelia_load.py --count N`: todos los conteos 1, 2, 5 y 10 cargaron y devolvieron 360 muestras por robot. Latencia de un barrido agrupado: 0,056 s (1), 0,073 s (2), 0,141 s (5) y 0,284 s (10). Son mediciones de esta máquina, no garantía en otro computador.
- En la Raspberry, `python3 tests/test_ros_packaging.py` pasó; `colcon list` identificó los cuatro paquetes como `ros.ament_python` y `rosdep check` informó todas las dependencias satisfechas.
- Tras borrar `ros2_ws/build`, `install` y `log`, `bash scripts/install_raspberry.sh` terminó con `Summary: 4 packages finished [20.2s]`. ROS 2 encontró los ejecutables `bridge` y `odometry`, el launch y los archivos YAML/URDF instalados.

La meta de LiDAR 5 Hz exige un período de 0,20 s. Con diez robots, 0,284 s por barrido excede ese período y también retrasa el ciclo de comandos/odometría de 20 Hz. La capacidad funcional de diez modelos quedó comprobada; **la frecuencia objetivo con diez participantes no**. Se requiere optimizar la medición y volver a medir.

No ejecutado: suite `pytest` completa, transporte WebSocket de punta a punta con CoppeliaSim, publicación de `/scan`, `/odom` y TF con telemetría real en Raspberry Pi, reconexión sobre red real, colisiones entre robots, estabilidad prolongada y latencia LAN. Use la [guía de primera prueba](first_test.md) para completar estas comprobaciones.
