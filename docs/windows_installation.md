# Instalación Windows 11

1. Instale Python 3.12 y CoppeliaSim 4.10. En CoppeliaSim confirme que ZeroMQ Remote API escucha en el puerto 23000. El [manual oficial](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm) describe el cliente Python. El paquete `coppeliasim-zmqremoteapi-client` 2.x corresponde al protocolo ZeroMQ 2 (CoppeliaSim 4.6+); esta implementación apunta a 4.10.
2. En PowerShell desde la raíz del repositorio: `./scripts/install_server.ps1`. Crea `.venv` y utiliza `pip` solo dentro de ese entorno.
3. El repositorio incluye binarios reales `.ttm` y `.ttt` creados en CoppeliaSim 4.10. Para reconstruirlos tras cambiar geometría, abra una escena nueva con simulación detenida y ejecute `./scripts/generate_scene.ps1`. La generación sobrescribe esos dos archivos si ya existen; no altera otras escenas.
4. Abra `simulation/scenes/virtual_lab.ttt` en CoppeliaSim y ejecute `./scripts/start_server.ps1` en otra consola. El servidor inicia la simulación si está detenida.
5. Permita entrada TCP 8765 desde la LAN en el firewall. Bloquee TCP 23000 para conexiones externas; el cliente ZeroMQ usa 127.0.0.1. El servidor escucha `0.0.0.0` para la LAN.

Los parámetros están en `config/server.yaml` y `config/robot.yaml`. Si cambia geometría, vuelva a generar modelo y escena. Ajuste el `robot_bringup/config/robot.yaml` de la Pi con las mismas dimensiones antes de compilar.

Para probar sin simulador: `./scripts/start_server.ps1 --mock`. El backend simulado no comprueba física ni LiDAR.
