from setuptools import setup
setup(name='virtual_robot_odometry', version='0.1.0', packages=['virtual_robot_odometry'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/virtual_robot_odometry']),
                  ('share/virtual_robot_odometry', ['package.xml'])],
      entry_points={'console_scripts': ['odometry = virtual_robot_odometry.odometry:main']})
