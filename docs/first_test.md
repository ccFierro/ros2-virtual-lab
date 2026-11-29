# Primera prueba y criterios de aceptación

1. En Windows ejecute `./scripts/install_server.ps1`. Para la prueba del protocolo, ejecute `./scripts/start_server.ps1 --mock`.
2. En otra consola ejecute `./.venv/Scripts/python.exe tests/mock_clients.py --count 2 --duration 5`. Cada cliente debe recibir un identificador distinto y telemetría. Repita con `--count 10`. Esto no certifica rendimiento físico.
3. Instale las dependencias de prueba con `./.venv/Scripts/python.exe -m pip install -r server/requirements-dev.txt` y ejecute `./.venv/Scripts/python.exe -m pytest -q`. Incluye límites, reconexión, watchdog, cinemática e independencia de dos clientes.
4. Para integración real genere escena/modelo, abra la escena, inicie servidor sin `--mock` y conecte una Pi con el launch. Compruebe visualmente robot, sentido de avance, giros, colisiones, LiDAR, ticks y TF.
   También puede ejecutar `./.venv/Scripts/python.exe tests/check_coppelia.py` y `./.venv/Scripts/python.exe tests/check_coppelia_load.py --count 10` con CoppeliaSim abierto para repetir la validación directa.
5. En Pi: `ros2 topic hz /scan`, `ros2 topic hz /odom`, `ros2 topic echo /encoders --once`, `ros2 run tf2_tools view_frames`. Compruebe 5 Hz y 20 Hz respectivamente y ausencia de TF duplicados.
6. Envíe `/cmd_vel` durante 1 s y déjelo sin publicar; las ruedas deben detenerse en hasta 0,5 s más latencia de red/simulación. Corte Wi-Fi y confirme parada y reconexión dentro de 30 s.

La prueba directa con CoppeliaSim se ejecutó para dos robots y carga de diez modelos. Las etapas con ROS 2, red, TF y colisiones siguen pendientes. La lectura de diez LiDAR tardó 0,284 s en esta máquina; no alcanza 5 Hz con diez participantes.
