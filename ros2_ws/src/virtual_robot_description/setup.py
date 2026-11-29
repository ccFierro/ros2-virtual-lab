from setuptools import setup
from glob import glob
setup(name='virtual_robot_description', version='0.1.0', packages=['virtual_robot_description'],
      data_files=[('share/ament_index/resource_index/packages', ['resource/virtual_robot_description']),
                  ('share/virtual_robot_description', ['package.xml']),
                  ('share/virtual_robot_description/urdf', glob('urdf/*.urdf'))])
