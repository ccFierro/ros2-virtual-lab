"""Comprueba metadatos ament_python sin necesitar ROS 2 instalado."""
from configparser import ConfigParser
from pathlib import Path
import ast
import os
import runpy
import sys
import types
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET


SRC = Path(__file__).resolve().parents[1] / 'ros2_ws' / 'src'
PACKAGES = (
    'virtual_robot_bridge',
    'virtual_robot_description',
    'virtual_robot_odometry',
    'robot_bringup',
)


class PackagingTest(unittest.TestCase):
    def test_ament_python_packages(self):
        for name in PACKAGES:
            with self.subTest(package=name):
                folder = SRC / name
                manifest = ET.parse(folder / 'package.xml').getroot()
                self.assertEqual(manifest.findtext('name'), name)
                self.assertEqual(manifest.findtext('export/build_type'), 'ament_python')
                self.assertNotIn('ament_python', [element.text for element in manifest
                                                  if element.tag.endswith('_depend')])
                self.assertTrue((folder / 'resource' / name).is_file())
                self.assertTrue((folder / name / '__init__.py').is_file())

                cfg = ConfigParser()
                cfg.read(folder / 'setup.cfg')
                self.assertEqual(cfg['develop']['script_dir'], f'$base/lib/{name}')
                self.assertEqual(cfg['install']['install_scripts'], f'$base/lib/{name}')

                captured = {}
                fake_setuptools = types.ModuleType('setuptools')
                fake_setuptools.setup = lambda **kwargs: captured.update(kwargs)
                previous = Path.cwd()
                try:
                    os.chdir(folder)
                    with patch.dict(sys.modules, {'setuptools': fake_setuptools}):
                        runpy.run_path(str(folder / 'setup.py'))
                finally:
                    os.chdir(previous)
                self.assertEqual(captured['name'], name)
                self.assertIn(name, captured['packages'])
                installed = {target: sources for target, sources in captured['data_files']}
                self.assertIn('share/ament_index/resource_index/packages', installed)
                for sources in installed.values():
                    for source in sources:
                        self.assertTrue((folder / source).is_file(), source)
                for entry in captured.get('entry_points', {}).get('console_scripts', []):
                    _, target = entry.split('=', 1)
                    module, function = target.strip().split(':', 1)
                    source = folder / (module.replace('.', '/') + '.py')
                    tree = ast.parse(source.read_text(encoding='utf-8'))
                    self.assertIn(function, [item.name for item in tree.body
                                             if isinstance(item, ast.FunctionDef)])
                if name == 'robot_bringup':
                    self.assertIn('launch/virtual_robot.launch.py',
                                  [Path(p).as_posix() for p in installed['share/robot_bringup/launch']])
                    self.assertIn('config/robot.yaml',
                                  [Path(p).as_posix() for p in installed['share/robot_bringup/config']])
                if name == 'virtual_robot_description':
                    self.assertIn('urdf/virtual_robot.urdf',
                                  [Path(p).as_posix() for p in installed['share/virtual_robot_description/urdf']])


if __name__ == '__main__':
    unittest.main()
