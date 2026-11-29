"""Genera archivos reales .ttm y .ttt usando ZeroMQ Remote API.

Ejecutar con CoppeliaSim abierto y simulación detenida.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def robot_config():
    # Este YAML es deliberadamente plano; el generador no necesita PyYAML.
    values = {}
    for line in (ROOT / "config/robot.yaml").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            key, value = line.split(":", 1)
            values[key.strip()] = float(value) if "." in value else int(value)
    return values


def shape(sim, alias, kind, size, position, mass=0.0, dynamic=False, color=None,
          local_mask=0xFF):
    # createPureShape conserva opciones físicas estables en CoppeliaSim 4.6+.
    options = 8 | (0 if dynamic else 16)
    handle = sim.createPureShape(kind, options, list(size), mass if dynamic else 1.0)
    sim.setObjectAlias(handle, alias)
    sim.setObjectPosition(handle, list(position))
    if dynamic:
        # Evita choque interno entre chasis y ruedas superpuestas; conserva choques externos.
        sim.setObjectInt32Param(handle, sim.shapeintparam_respondable_mask, 0xFF00 | local_mask)
    if color:
        sim.setObjectColor(handle, 0, sim.colorcomponent_ambient_diffuse, list(color))
    return handle


def robot_model(sim, robot):
    radius = float(robot["wheel_diameter_m"]) / 2
    half_track = float(robot["wheel_separation_m"]) / 2
    chassis = shape(sim, "virtual_robot", 2,
        [robot["chassis_diameter_m"], robot["chassis_diameter_m"], 0.04],
        [0, 0, 0.065], 0.5, True, [0.1, 0.5, 0.9], 0x0F)
    sim.setModelProperty(chassis, 0)
    for side, y in (("left", half_track), ("right", -half_track)):
        joint = sim.createJoint(sim.joint_revolute, sim.jointmode_dynamic, 0)
        sim.setObjectAlias(joint, f"{side}_joint")
        sim.setObjectPosition(joint, [0, y, radius])
        sim.setObjectOrientation(joint, [-math.pi / 2, 0, 0])
        sim.setObjectParent(joint, chassis, True)
        sim.setObjectInt32Param(joint, sim.jointintparam_dynctrlmode, sim.jointdynctrl_velocity)
        sim.setJointTargetForce(joint, 1.0)
        wheel = shape(sim, f"{side}_wheel", 2, [2 * radius, 2 * radius, 0.018],
            [0, y, radius], 0.05, True, [0.12, 0.12, 0.12], 0xF0)
        sim.setObjectOrientation(wheel, [math.pi / 2, 0, 0])
        sim.setObjectParent(wheel, joint, True)
    caster_joint = sim.createJoint(sim.joint_spherical, sim.jointmode_dynamic, 0)
    sim.setObjectAlias(caster_joint, "caster_joint")
    sim.setObjectPosition(caster_joint, [-0.065, 0, 0.02])
    sim.setObjectParent(caster_joint, chassis, True)
    caster = shape(sim, "caster", 1, [0.04, 0.04, 0.04], [-0.065, 0, 0.02],
                   0.02, True, [0.4, 0.4, 0.4], 0xF0)
    sim.setObjectParent(caster, caster_joint, True)
    laser = sim.createProximitySensor(sim.proximitysensor_ray, 16, 1 | 4,
        [1, 1, 1, 1, 0, 0, 0, 0],
        [0, float(robot["lidar_range_max_m"]), 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.01, 0, 0])
    sim.setObjectAlias(laser, "laser_ray")
    sim.setObjectPosition(laser, [0, 0, 0.11])
    sim.setObjectParent(laser, chassis, True)
    return chassis


def generate(sim, robot):
    if sim.getSimulationState() != sim.simulation_stopped:
        raise RuntimeError("Detenga la simulación antes de generar la escena")
    model_dir = ROOT / "simulation/models"
    scene_dir = ROOT / "simulation/scenes"
    model_dir.mkdir(parents=True, exist_ok=True)
    scene_dir.mkdir(parents=True, exist_ok=True)
    base = robot_model(sim, robot)
    sim.saveModel(base, str(model_dir / "virtual_robot.ttm"))
    sim.removeModel(base)
    shape(sim, "floor", 0, [5.5, 3.5, 0.05], [0, 0, -0.025],
          color=[0.7, 0.7, 0.7])
    for name, size, pos in (
        ("wall_n", [5.5, 0.08, 0.3], [0, 1.79, 0.15]),
        ("wall_s", [5.5, 0.08, 0.3], [0, -1.79, 0.15]),
        ("wall_e", [0.08, 3.5, 0.3], [2.79, 0, 0.15]),
        ("wall_w", [0.08, 3.5, 0.3], [-2.79, 0, 0.15]),
        ("obstacle_1", [0.25, 0.25, 0.25], [-1.5, 0, 0.125]),
        ("obstacle_2", [0.25, 0.25, 0.25], [0, 0, 0.125]),
        ("obstacle_3", [0.25, 0.25, 0.25], [1.5, 0, 0.125]),
    ):
        shape(sim, name, 0, size, pos, color=[0.6, 0.35, 0.2])
    controller = sim.createDummy(0.01)
    sim.setObjectAlias(controller, "lab_controller")
    script_text = (ROOT / "simulation/controller.lua").read_text(encoding="utf-8")
    script = sim.createScript(sim.scripttype_simulation, script_text)
    sim.setObjectAlias(script, "script")
    sim.setObjectParent(script, controller, True)
    sim.saveScene(str(scene_dir / "virtual_lab.ttt"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=23000)
    args = parser.parse_args()
    if args.host not in ("localhost", "127.0.0.1", "::1"):
        parser.error("La generación requiere CoppeliaSim local")
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient
    robot = robot_config()
    client = RemoteAPIClient(host=args.host, port=args.port)
    generate(client.require("sim"), robot)
    print("Generados simulation/models/virtual_robot.ttm y simulation/scenes/virtual_lab.ttt")


if __name__ == "__main__":
    main()
