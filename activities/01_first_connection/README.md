# Actividad 01: primer contacto con el robot virtual

Objetivo: conocer nodos y tópicos ROS 2 sin programar. Tiempo estimado: 30–40 minutos. El facilitador inicia CoppeliaSim y el servidor Windows y comunica la IP.

1. En la Raspberry Pi abra una terminal o SSH, ejecute los `source` y `export` de [instalación](../../docs/raspberry_installation.md) y lance `ros2 launch robot_bringup virtual_robot.launch.py server_host:=IP_DEL_SERVIDOR participant_name:=docente01`. Observe la aparición del robot con nombre y color en CoppeliaSim.
2. En otra terminal con el mismo entorno ejecute `ros2 node list` y `ros2 topic list`. Identifique bridge, odometría, `/scan`, `/odom` y `/clock`.
3. Ejecute `ros2 topic echo /scan --once` y `ros2 topic echo /odom --once`. Identifique metros, radianes y `laser_link`.
4. Publique un movimiento breve: `ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.1}, angular: {z: 0.0}}'`. El robot se detiene automáticamente si no llegan nuevos comandos.
5. Para conducir continuamente, ejecute `ros2 run teleop_twist_keyboard teleop_twist_keyboard` en una terminal con el mismo entorno. Observe un obstáculo y gire sin chocar.
6. Detenga con una orden de cero: `ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.0}, angular: {z: 0.0}}'`. Salga de teleop antes de enviar la orden si estaba activo.
7. Presione Ctrl+C en el launch para desconectarse. El servidor detiene ruedas, mantiene la sesión 30 s y luego retira el robot. Anote qué tópicos desaparecieron.

Preguntas para conversar: ¿qué diferencia hay entre `/scan` y `/odom`? ¿Por qué cada Pi puede usar los mismos nombres de tópico? ¿Qué ocurre si se pierde Wi-Fi?
