# Protocolo WebSocket JSON v1

Puerto inicial 8765, una conexión por participante. UTF-8, mensajes de texto de hasta 4096 bytes. El servidor rechaza JSON inválido, `NaN`, `Infinity`, valores no finitos, tipos incorrectos y versiones distintas de 1. Los comandos se saturan en ±0,30 m/s y ±2,0 rad/s; el servidor vuelve a limitar aunque el cliente valide. No se acepta un `robot_id` como autoridad de control.

Primero se envía `{"type":"join","protocol_version":1,"participant_name":"docente01"}`. El nombre usa 1–24 caracteres ASCII alfanuméricos, `_` o `-`. La respuesta `welcome` contiene `robot_id`, `session_token` (hexadecimal, secreto), `color_rgb`, `spawn_xy_m`, `resumed` y versión. Para reconectar, repetir `join` con el mismo nombre y `session_token` antes de 30 s. No se permite tomar una sesión aún conectada.

`cmd_vel`: `{"type":"cmd_vel","linear_x":0.20,"angular_z":0.50}` en m/s y rad/s. Se aplica al robot asociado a ese WebSocket. `heartbeat`: `{"type":"heartbeat"}`; respuesta con tiempo de simulación, pero no renueva el watchdog de movimiento. `leave`: `{"type":"leave"}` cierra la conexión y detiene las ruedas. `error` contiene `code` y `detail`.

`telemetry` incluye `sequence` creciente por conexión, `sim_time` en segundos, `wheel_position_rad` [izquierda,derecha], `wheel_velocity_rad_s` [izquierda,derecha], `encoder_ticks` acumulados [izquierda,derecha] y `lidar_ranges_m`. El LiDAR llega a 5 Hz; en mensajes intermedios `lidar_ranges_m` es `null`. Una muestra LiDAR sin retorno es `null`, que el bridge publica como `+inf` válido en `LaserScan`. Cuando hay LiDAR, `lidar` contiene ángulo mínimo (−π), incremento (2π/360), distancia mínima y máxima y cantidad de muestras. La odometría usa los ticks y el reloj de simulación, nunca la posición global exacta.

En ROS 2 se publican `/scan` (`sensor_msgs/LaserScan`, QoS sensor), `/odom` (`nav_msgs/Odometry`), `/joint_states` (`sensor_msgs/JointState`), `/encoders` (`std_msgs/Int64MultiArray`), `/clock` (`rosgraph_msgs/Clock`), `/robot/status` (`std_msgs/String`), `/tf` y `/tf_static`. `/cmd_vel` recibe `geometry_msgs/Twist`. Los encoders siempre tienen orden izquierdo, derecho.
