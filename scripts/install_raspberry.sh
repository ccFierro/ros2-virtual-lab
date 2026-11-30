#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "$(. /etc/os-release; echo "$ID:$VERSION_ID")" != 'ubuntu:24.04' ]]; then
  echo 'Se requiere Ubuntu Server 24.04 ARM64.' >&2; exit 1
fi
if [[ "$(uname -m)" != 'aarch64' ]]; then
  echo 'Se requiere Raspberry Pi ARM64 (aarch64).' >&2; exit 1
fi
if [[ ! -f /opt/ros/jazzy/setup.bash ]]; then
  echo 'Instale ROS 2 Jazzy antes: https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html' >&2; exit 1
fi
sudo apt-get update
sudo apt-get install -y python3-websockets python3-colcon-common-extensions python3-rosdep \
  ros-jazzy-robot-state-publisher ros-jazzy-teleop-twist-keyboard ros-jazzy-rmw-cyclonedds-cpp
if [[ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]]; then
  sudo rosdep init
fi
rosdep update
# El setup de ROS 2 consulta variables opcionales; nounset causaba
# "AMENT_TRACE_SETUP_FILES: unbound variable" durante source.
set +u
source /opt/ros/jazzy/setup.bash
set -u
if ! rosdep install --from-paths "$ROOT/ros2_ws/src" --ignore-src -y --rosdistro jazzy; then
  echo 'rosdep no pudo resolver todas las dependencias; se cancela la compilación.' >&2
  exit 1
fi
cd "$ROOT/ros2_ws"
colcon build --symlink-install
echo 'Instalación terminada. En cada terminal: source /opt/ros/jazzy/setup.bash && source ros2_ws/install/setup.bash'
echo 'Aislamiento DDS: export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST; export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp'
