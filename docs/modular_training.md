# Guía modular ROS 2 para docentes

Ubuntu Server 24.04 ARM64, ROS 2 Jazzy y Python 3.12 nativos. En Windows permanecen el servidor y CoppeliaSim 4.10. La V0.1 funcional está preservada en `v0.1.0`; su cliente monolítico permanece en `ros2_ws/src` del repositorio principal. Los módulos nuevos usan WebSocket V2 y el servidor conserva V1.

## Preparación común

En cada terminal Linux nueva ejecute:

```bash
source /opt/ros/jazzy/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
```

Después de compilar, ejecute además `source ~/ros2_ws/install/setup.bash`. No cargue a la vez el workspace V0.1, no agregue el nuevo setup a `.bashrc` y no use `set -u` al cargar setup de Jazzy. En Windows seleccione la rama modular, abra `simulation/scenes/virtual_lab.ttt` en CoppeliaSim y, desde la raíz del repositorio principal, ejecute:

```powershell
git fetch origin
git switch feature/modular-ros-client
git pull --ff-only
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_server.ps1
```

Consulte `ipconfig` para conocer la IP Windows; los ejemplos usan `192.168.1.130` y debe sustituirla si cambia. Mantenga la terminal del servidor abierta. Si la Raspberry no puede alcanzar esa IP (por ejemplo, Windows está en `192.168.1.x` y la Raspberry en `192.168.0.x`), abra una segunda terminal en Windows y mantenga activo este túnel SSH:

```powershell
ssh -tt -o ExitOnForwardFailure=yes -R 127.0.0.1:8765:127.0.0.1:8765 cear1@192.168.0.136
```

En ese caso, sustituya `server_host:=192.168.1.130` por `server_host:=127.0.0.1` en los comandos `ros2 launch` de esta guía. La conexión a `127.0.0.1:8765` de la Raspberry llegará al servidor Windows mientras el túnel permanezca abierto. Si cambia la IP de la Raspberry, actualice también la dirección del comando SSH.

## Dependencias entre repositorios

| Repositorio GitHub | Paquete ROS 2 | Requiere antes | Resultado |
| --- | --- | --- | --- |
| [virtual-robot-interfaces](https://github.com/ccFierro/virtual-robot-interfaces) | virtual_robot_interfaces | ROSIDL, std_msgs | Mensaje `EncoderRaw` |
| [virtual-robot-connection](https://github.com/ccFierro/virtual-robot-connection) | virtual_robot_connection | interfaces, servidor V2 | `/clock`, `/hw/lidar_raw`, `/hw/encoder_raw`, `/robot/status` |
| [virtual-robot-description](https://github.com/ccFierro/virtual-robot-description) | virtual_robot_description | xacro, robot_state_publisher | URDF, TF fijo |
| [virtual-robot-motors](https://github.com/ccFierro/virtual-robot-motors) | virtual_robot_motors | connection para mover | `/hw/wheel_cmd` |
| [virtual-robot-teleop](https://github.com/ccFierro/virtual-robot-teleop) | virtual_robot_teleop | motors para mover | `/cmd_vel` |
| [virtual-robot-lidar](https://github.com/ccFierro/virtual-robot-lidar) | virtual_robot_lidar | connection para datos | `/scan` |
| [virtual-robot-encoders](https://github.com/ccFierro/virtual-robot-encoders) | virtual_robot_encoders | interfaces, connection | `/encoders`, `/joint_states` |
| [virtual-robot-odometry](https://github.com/ccFierro/virtual-robot-odometry) | virtual_robot_odometry | encoders | `/odom`, TF odom → base_footprint |
| [virtual-robot-bringup](https://github.com/ccFierro/virtual-robot-bringup) | virtual_robot_bringup | todos salvo teleop | launch integral |

### Compatibilidad de versiones

| Servidor | Cliente | Estado |
| --- | --- | --- |
| `v0.1.0` V1 | Monolítico V0.1 | Validado anteriormente |
| `feature/modular-ros-client` V2 | Monolítico V0.1 | El servidor conserva el contrato V1 |
| `feature/modular-ros-client` V2 (`v0.2.0-rc1`) | Módulos `v0.2.0` | Contrato V2; compilación de 9 paquetes y pruebas progresivas en Raspberry realizadas |
| `v0.1.0` V1 | Módulos 0.2.0 | Incompatible: ingreso V2 rechazado |

Cada repositorio contiene un paquete y ningún workspace anidado. Tras cada descarga, desde `~/ros2_ws`:

```bash
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
```

Si `rosdep check` falla, resuelva el error antes de compilar. Cada nodo que debe continuar activo necesita su propia terminal.

## 00 — Workspace vacío

**Objetivo:** reconocer `src`, `build`, `install`, `log` y el efecto de `source`. **Repositorios y nodos:** ninguno. **Terminales:** servidor Windows y una Raspberry. **Tópicos:** ninguno. **Robot:** ausente.

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws
colcon list
```

**Comprobación:** `colcon list` no muestra paquetes. **Actividad:** explique dónde queda el código y dónde se instalan ejecutables.

## 01 — Conexión

**Objetivo:** crear un robot sin habilitar movimiento ni sensores procesados. **Repositorios:** interfaces y connection. **Nodos:** connection. **Terminales:** servidor, connection y diagnóstico. **Tópicos:** `/clock`, `/robot/status`, `/hw/lidar_raw`, `/hw/encoder_raw`, `/hw/wheel_cmd`. **Robot:** aparece inmóvil.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-interfaces.git src/virtual-robot-interfaces
git clone https://github.com/ccFierro/virtual-robot-connection.git src/virtual-robot-connection
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_connection connection.launch.py server_host:=192.168.1.130 participant_name:=docente01
```

En diagnóstico: `ros2 topic list` y `ros2 topic echo --once /hw/encoder_raw`. Publique `/cmd_vel`: todavía no debe mover el robot. **Actividad:** `ros2 interface show virtual_robot_interfaces/msg/EncoderRaw`.

## 02 — Descripción y personalización

**Objetivo:** editar YAML y generar URDF/Xacro. **Repositorio nuevo:** description. **Nodos:** connection y robot_state_publisher. **Terminales:** servidor, ambos nodos y diagnóstico. **Tópicos nuevos:** `/robot_description`, `/tf_static`. **Robot:** cambia forma/color visual y posición LiDAR al reiniciar connection con el mismo YAML.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-description.git src/virtual-robot-description
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_description description.launch.py robot_config_path:=/home/$USER/ros2_ws/src/virtual-robot-description/config/robot_green_rect.yaml
```

**Comprobación:** `ros2 topic echo --once /robot_description`. **Actividad:** compare `robot_red_round.yaml` y `robot_green_rect.yaml`; use el mismo archivo en connection. La geometría física sigue en V0.1.

## 03 — Motores

**Objetivo:** convertir Twist a velocidades de rueda. **Repositorio nuevo:** motors. **Nodos:** connection y motors. **Terminales:** servidor, ambos nodos y diagnóstico. **Tópicos nuevos:** `/cmd_vel`, `/hw/wheel_cmd`. **Robot:** se mueve solo con comandos recientes.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-motors.git src/virtual-robot-motors
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_motors motors.launch.py
```

**Comprobación:** `ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.1}, angular: {z: 0.0}}'`; Ctrl+C detiene. **Actividad:** calcule `0.1 / 0.0325 ≈ 3.08 rad/s` y compare `/hw/wheel_cmd`.

## 04 — Control remoto

**Objetivo:** manejar Twist desde teclado. **Repositorio nuevo:** teleop. **Nodos:** connection, motors, teleop. **Terminales:** servidor, los dos primeros nodos y una terminal interactiva para teleop. **Tópico nuevo:** ninguno; teleop publica `/cmd_vel`. **Robot:** `w/s` avanzan/retroceden, `a/d` giran, espacio detiene.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-teleop.git src/virtual-robot-teleop
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 run virtual_robot_teleop teleop --ros-args --params-file /home/$USER/ros2_ws/src/virtual-robot-teleop/config/teleop.yaml
```

**Comprobación:** `ros2 topic echo --once /cmd_vel` en otra terminal. **Actividad:** cambie `linear_speed_m_s` y compare.

## 05 — LiDAR

**Objetivo:** interpretar el sensor crudo. **Repositorio nuevo:** lidar. **Nodos:** connection y lidar; motors es opcional. **Terminales:** servidor, connection, lidar y diagnóstico. **Tópico nuevo:** `/scan`. **Robot:** puede medir quieto.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-lidar.git src/virtual-robot-lidar
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_lidar lidar.launch.py
```

**Comprobación:** `ros2 topic echo --once /scan`, `ros2 topic hz /scan`, `ros2 topic info /scan -v`. **Actividad:** reduzca el sector angular y observe rayos `inf`.

## 06 — Encoders

**Objetivo:** interpretar ticks y publicar articulaciones estampadas. **Repositorio nuevo:** encoders. **Nodos:** connection y encoders. **Terminales:** servidor, ambos nodos y diagnóstico. **Tópicos nuevos:** `/encoders`, `/joint_states`. **Robot:** el movimiento disponible no cambia.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-encoders.git src/virtual-robot-encoders
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_encoders encoders.launch.py
```

**Comprobación:** `ros2 topic echo --once /encoders` y `/joint_states`. **Actividad:** cambie solo `output_ticks_per_rev` a 1024; la fuente física conserva 4096.

## 07 — Odometría

**Objetivo:** integrar desplazamiento de las ruedas. **Repositorio nuevo:** odometry. **Nodos:** connection, encoders y odometry. **Terminales:** servidor, tres nodos y diagnóstico. **Tópicos nuevos:** `/odom`, `/tf`. **Robot:** la pose estimada cambia con las ruedas y puede derivar.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-odometry.git src/virtual-robot-odometry
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_odometry odometry.launch.py
```

**Comprobación:** `ros2 topic echo --once /odom` y `ros2 topic info /tf -v`. **Actividad:** compare odometría y desplazamiento visible.

## 08 — Integración completa

**Objetivo:** un launch con módulos opcionales y un YAML físico compartido. **Repositorio nuevo:** bringup. **Nodos:** connection, description, motors, lidar, encoders, odometry; teleop aparte. **Terminales:** servidor, bringup, diagnóstico y teleop opcional. **Tópicos:** todos los anteriores. **Robot:** control y sensores completos.

```bash
cd ~/ros2_ws
git clone https://github.com/ccFierro/virtual-robot-bringup.git src/virtual-robot-bringup
rosdep install --from-paths src --ignore-src -y
rosdep check --from-paths src --ignore-src
colcon build --symlink-install
source install/setup.bash
ros2 launch virtual_robot_bringup bringup.launch.py server_host:=192.168.1.130 participant_name:=docente01
```

**Comprobación:** `ros2 node list`, `ros2 topic list`, `/scan`, `/encoders`, `/odom`, `/tf`. **Actividad:** lance con `enable_lidar:=false` y compruebe que `/scan` desaparece.

## Contratos y límites

V2 acepta `wheel_cmd` con izquierda/derecha en rad/s, finitos y limitados a ±15 rad/s. V1 conserva `cmd_vel`. El servidor aplica watchdog a 0,5 s y detiene ruedas al desconectar. Connection no habilita motores ni publica `/scan`, `/encoders` o `/odom`.

`EncoderRaw` contiene header en tiempo de simulación y arrays `[izquierda, derecha]` de radianes, rad/s y ticks enteros. `/hw/lidar_raw` y `/scan` son `LaserScan` en metros/radianes; `inf` indica sin retorno. `/hw/wheel_cmd` usa `JointState.velocity` en rad/s con nombres exactos. `/encoders` contiene ticks; `/joint_states` es la salida estampada. Odometry publica solo `odom → base_footprint`; robot_state_publisher publica los TF desde `base_footprint`.

V2 permite nombre, color RGBA, chasis circular/rectangular, dimensiones visuales y posición LiDAR dentro de límites. Se valida al ingresar y se aplica al crear el robot. Ruedas, masa, inercia y colisión conservan V0.1; Bringup rechaza parámetros físicos contradictorios hasta una segunda etapa validada. El servidor no acepta rutas ni código del cliente.
