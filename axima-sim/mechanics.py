"""力学运动：抛体轨迹与圆轨道速度 / Mechanics: projectile motion & circular orbits.

两个纯函数：:func:`projectile` 计算抛体在时刻 t 的位置，
:func:`orbit_velocity` 计算圆轨道环绕速度。角度用「度」，长度/时间用 SI。

Two pure functions: :func:`projectile` gives a projectile's position at time t,
:func:`orbit_velocity` gives the speed of a circular orbit. Angles in degrees,
lengths/times in SI units.

纯标准库 / Pure Python standard library, zero third-party dependencies.
"""

from __future__ import annotations

import math
from typing import Tuple


def projectile(v0: float, angle: float, g: float = 9.8, t: float = 1.0) -> Tuple[float, float]:
    """抛体运动在时刻 t 的 (x, y) / Position (x, y) of a projectile at time t.

    发射点取原点，angle 为与水平方向的夹角（度），忽略空气阻力：

        x(t) = v0·cos(angle)·t
        y(t) = v0·sin(angle)·t − ½·g·t²

    Launched from the origin; ``angle`` is in degrees above horizontal, no air
    resistance. Negative y means the projectile has fallen below launch height.
    """
    theta = math.radians(angle)
    x = v0 * math.cos(theta) * t
    y = v0 * math.sin(theta) * t - 0.5 * g * t * t
    return x, y


def orbit_velocity(r: float, G: float = 1, M: float = 1) -> float:
    """圆轨道速度 v = √(G·M / r) / Circular orbit speed v = sqrt(G*M/r).

    r 为轨道半径（须 > 0），G 为引力常数，M 为中心天体质量。
    由向心力 m·v²/r = G·M·m/r² 推出。

    ``r`` must be positive; ``G`` is the gravitational constant and ``M`` the
    central mass. Derived from equating centripetal and gravitational force.
    """
    if r <= 0:
        raise ValueError("orbit radius r must be positive / 轨道半径 r 必须为正")
    return math.sqrt(G * M / r)
