from setuptools import setup

setup(name='virtual_robot_bridge', version='0.1.0', packages=['virtual_robot_bridge'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/virtual_robot_bridge']),
                  ('share/virtual_robot_bridge', ['package.xml'])],
      entry_points={'console_scripts': ['bridge = virtual_robot_bridge.bridge:main']})
