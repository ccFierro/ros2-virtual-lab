# Instalación Raspberry Pi

Partimos de Ubuntu Server 24.04 ARM64 con ROS 2 Jazzy instalado mediante las [instrucciones oficiales de paquetes deb](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html). El script comprueba arquitectura y versión, instala dependencias por APT, ejecuta `rosdep` y compila con `colcon`:

```bash
git clone <URL_DEL_REPOSITORIO> ros2-virtual-lab
cd ros2-virtual-lab
bash scripts/install_raspberry.sh
source /opt/ros/jazzy/setup.bash
source ros2_ws/install/setup.bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
bash scripts/check_connection.sh 192.168.1.100 8765
ros2 launch robot_bringup virtual_robot.launch.py server_host:=192.168.1.100 participant_name:=docente01
```

Repita los dos `source` y las dos variables `export` en toda terminal ROS 2, incluso SSH y teleoperación. Cada participante usa una Pi distinta y un nombre distinto. El script se puede volver a ejecutar. No se usa `sudo pip`; `python3-websockets` viene de APT. Si la distribución ROS aún no está instalada, el script indica el enlace oficial y se detiene sin modificar Python del sistema.
