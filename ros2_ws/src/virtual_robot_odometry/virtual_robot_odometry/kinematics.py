"""Integración diferencial aislada de ROS para pruebas en cualquier Python."""
import math


def integrate(x, y, yaw, left_ticks, right_ticks, ticks_per_rev, radius, separation):
    dl = 2 * math.pi * radius * left_ticks / ticks_per_rev
    dr = 2 * math.pi * radius * right_ticks / ticks_per_rev
    distance = (dl + dr) / 2
    turn = (dr - dl) / separation
    middle = yaw + turn / 2
    return (x + distance * math.cos(middle), y + distance * math.sin(middle),
            ((yaw + turn + math.pi) % (2 * math.pi)) - math.pi, distance, turn)
