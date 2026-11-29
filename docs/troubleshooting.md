# Problemas comunes

- **No conecta ZeroMQ:** confirme CoppeliaSim abierto, complemento ZeroMQ activo, puerto 23000 y escena cargada. Pruebe `generate_scene.ps1` con simulación detenida.
- **No se crea robot:** confirme `simulation/models/virtual_robot.ttm` real, escena `virtual_lab.ttt` abierta y script `/lab_controller/script` presente.
- **Pi sin conexión:** compruebe IP LAN, firewall Windows TCP 8765, `bash scripts/check_connection.sh IP 8765` y que el servidor muestre la conexión.
- **No aparecen tópicos o TF:** exporte `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` y `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp` en todas las terminales de esa Pi y cargue ambos `setup.bash`.
- **Ruedas giran al revés o el robot no avanza:** revise ejes y fricción del modelo generado en CoppeliaSim. Estas propiedades requieren validación física en la versión instalada.
- **LiDAR muestra `inf`:** indica ausencia de retorno hasta 6 m. En mock todas las muestras son sin retorno por diseño.
- **El robot se detiene al dejar de pulsar teclas:** el bridge y servidor aplican timeout de comandos. Mantenga teleoperación activa para movimiento continuo.
- **Reinicio de tiempo:** reinicie el launch de la Pi tras reiniciar la simulación si observa discontinuidad; el nodo de odometría reinicia pose al retroceder `/clock`.
