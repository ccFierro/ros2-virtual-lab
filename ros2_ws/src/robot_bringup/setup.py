from setuptools import setup
from glob import glob
setup(name='robot_bringup', version='0.1.0', packages=['robot_bringup'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/robot_bringup']),
                  ('share/robot_bringup', ['package.xml']),
                  ('share/robot_bringup/launch', glob('launch/*.launch.py')),
                  ('share/robot_bringup/config', glob('config/*.yaml'))])
