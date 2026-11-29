-- Se ejecuta dentro de CoppeliaSim. Una llamada remota agrupa órdenes y lecturas.
local robots = {}

function sysCall_init()
    robots = {}
end

function registerRobot(id, root)
    local base = '/' .. id .. '/'
    for _, other in pairs(robots) do
        sim.addItemToCollection(other.collection, sim.handle_tree, root, 0)
    end
    local collection = sim.createCollection(0)
    sim.addItemToCollection(collection, sim.handle_all, -1, 0)
    sim.addItemToCollection(collection, sim.handle_tree, root, 1)
    robots[id] = {
        left = sim.getObject(base .. 'left_joint'),
        right = sim.getObject(base .. 'right_joint'),
        laser = sim.getObject(base .. 'laser_ray'),
        collection = collection,
    }
end

function stopRobot(id)
    local r = robots[id]
    if r then
        sim.setJointTargetVelocity(r.left, 0)
        sim.setJointTargetVelocity(r.right, 0)
    end
end

function unregisterRobot(id)
    local r = robots[id]
    if r then
        stopRobot(id)
        sim.destroyCollection(r.collection)
        robots[id] = nil
    end
end

function exchange(targets, doLidar, maxRange, samples)
    local output = {}
    for id, r in pairs(robots) do
        local target = targets[id] or {0, 0}
        sim.setJointTargetVelocity(r.left, target[1])
        sim.setJointTargetVelocity(r.right, target[2])
        local row = {
            sim_time = sim.getSimulationTime(),
            wheel_position_rad = {sim.getJointPosition(r.left), sim.getJointPosition(r.right)},
            wheel_velocity_rad_s = {sim.getJointVelocity(r.left), sim.getJointVelocity(r.right)},
        }
        if doLidar then
            local ranges = {}
            for i = 1, samples do
                local angle = -math.pi + (i - 1) * 2 * math.pi / samples
                local s = math.sin(angle / 2) / math.sqrt(2)
                local c = math.cos(angle / 2) / math.sqrt(2)
                -- qz(angle) * qy(pi/2): el eje +Z del sensor apunta en XY.
                sim.setObjectQuaternion(r.laser, {-s, c, s, c}, sim.handle_parent)
                local hit, distance = sim.checkProximitySensorEx(r.laser, r.collection, 3, maxRange, 0)
                ranges[i] = hit == 1 and distance or -1
            end
            row.lidar_ranges_m = ranges
        end
        output[id] = row
    end
    return output
end
