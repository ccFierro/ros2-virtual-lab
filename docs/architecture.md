# Arquitectura V0.1

```text
Pi A: nodos ROS 2 → bridge ─┐
Pi B: nodos ROS 2 → bridge ─┼─ WebSocket LAN → servidor Windows → ZeroMQ localhost → CoppeliaSim
Pi N: nodos ROS 2 → bridge ─┘
```

El servidor reserva 10 posiciones y colores; una sesión tiene token aleatorio de 256 bits. El servidor deriva el robot de la conexión validada. Al perder la conexión, ordena velocidad cero de inmediato, mantiene la sesión durante 30 s y libera el modelo al expirar. El watchdog detiene el robot tras 0,5 s sin comandos. El bridge también convierte en cero un `/cmd_vel` ROS que deja de publicarse tras 0,5 s. La cola del bridge conserva las muestras más recientes.

Un `ThreadPoolExecutor` de un hilo es el único propietario de ZeroMQ. El bucle WebSocket sigue respondiendo mientras ocurren llamadas síncronas al simulador. Una función Lua de la escena agrupa velocidades, encoders y 360 rayos del LiDAR en una sola llamada remota por ciclo. El objetivo de 5–10 participantes depende del tiempo de cálculo de la escena; requiere medición en hardware.

El backend simulado usa integración matemática sin colisiones. Solo valida sesiones, protocolo, límites y transporte. CoppeliaSim ejecuta las ruedas dinámicas, gravedad, colisiones y mediciones reales cuando está disponible.

Cada Pi restringe el descubrimiento DDS con `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` y usa Cyclone DDS. No se establece DDS entre Raspberry Pi. Los nombres absolutos `/cmd_vel`, `/scan`, `/odom`, `/tf` y otros se repiten sin conflictos porque cada Pi tiene su propio grafo local.

El árbol TF es `odom → base_footprint → base_link → {laser_link,left_wheel_link,right_wheel_link}`. El nodo de odometría es el único publicador de `odom → base_footprint`; `robot_state_publisher` publica las demás transformaciones. Se usan ejes ROS X adelante, Y izquierda y Z arriba, metros y radianes.

El modelo dinámico se genera con la API oficial: chasis y ruedas con masa, juntas motorizadas y rueda de apoyo en junta esférica. El sentido de avance, la independencia de dos robots, sus encoders, el LiDAR y una colisión con el muro se comprobaron con CoppeliaSim 4.10. Falta comprobar estabilidad prolongada antes de una clase.
