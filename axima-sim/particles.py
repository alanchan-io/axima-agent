"""粒子系统：带重力与弹性碰撞的轻量二维粒子模拟 / Particle system.

提供 :class:`ParticleSystem`，用显式欧拉积分推进粒子，支持可选重力、
边界弹性反弹与粒子间弹性碰撞。gravity=0 且 restitution=1 时总动能守恒，
便于数值实验验证。

Provide a lightweight 2D particle simulation with optional gravity, elastic
wall bouncing and pairwise elastic collisions via explicit Euler integration.
With gravity=0 and restitution=1 the total kinetic energy is conserved, which
makes energy-conservation experiments easy.

纯标准库 / Pure Python standard library, zero third-party dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import List, Optional, Tuple


@dataclass
class Particle:
    """单个粒子：位置、速度、质量 / A single particle: position, velocity, mass."""

    x: float
    y: float
    vx: float
    vy: float
    mass: float = 1.0


class ParticleSystem:
    """二维粒子系统 / A 2D particle system.

    参数 / Parameters:
        gravity: 沿 -y 方向的重力加速度（默认 9.8，设 0 可关闭）/
                 Downward (-y) gravitational acceleration (default 9.8; 0 disables).
        restitution: 碰撞恢复系数，1.0 为完全弹性 / Restitution; 1.0 = elastic.
        bounds: 可选边界 (min_x, min_y, max_x, max_y)，粒子越界时反弹 /
                Optional (min_x, min_y, max_x, max_y) walls to bounce off.

    用法 / Example::

        ps = ParticleSystem(gravity=0)
        ps.add_particle(0, 0, 1, 0)
        ps.add_particle(3, 0, -1, 0)
        e0 = ps.energy()
        for _ in range(100):
            ps.step(0.01)
        assert abs(ps.energy() - e0) < 1e-9
    """

    def __init__(
        self,
        gravity: float = 9.8,
        restitution: float = 1.0,
        bounds: Optional[Tuple[float, float, float, float]] = None,
    ) -> None:
        self.gravity = float(gravity)
        self.restitution = float(restitution)
        self.bounds = bounds
        self.particles: List[Particle] = []

    def add_particle(
        self, x: float, y: float, vx: float, vy: float, mass: float = 1
    ) -> Particle:
        """加入一个粒子并返回它 / Add a particle and return it."""
        if mass <= 0:
            raise ValueError("mass must be positive / 质量必须为正")
        p = Particle(float(x), float(y), float(vx), float(vy), float(mass))
        self.particles.append(p)
        return p

    def clear(self) -> None:
        """清空所有粒子 / Remove all particles."""
        self.particles.clear()

    def __len__(self) -> int:
        return len(self.particles)

    def energy(self) -> float:
        """总动能 total kinetic energy: Σ ½ m (vx² + vy²)."""
        return sum(
            0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy) for p in self.particles
        )

    def step(self, dt: float) -> None:
        """推进一个时间步 dt / Advance the simulation by one time step dt."""
        if dt <= 0:
            raise ValueError("dt must be positive / dt 必须为正")

        # 1) 施加重力并更新位置 / apply gravity, then integrate positions.
        for p in self.particles:
            p.vy -= self.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt

        # 2) 边界反弹 / bounce off walls.
        if self.bounds is not None:
            self._resolve_walls()

        # 3) 粒子间弹性碰撞 / pairwise elastic collisions.
        self._resolve_particle_collisions()

    def _resolve_walls(self) -> None:
        """边界碰撞：夹回位置并按恢复系数反射法向速度 / Wall collisions."""
        min_x, min_y, max_x, max_y = self.bounds
        e = self.restitution
        for p in self.particles:
            if p.x < min_x:
                p.x = min_x
                p.vx = abs(p.vx) * e
            elif p.x > max_x:
                p.x = max_x
                p.vx = -abs(p.vx) * e
            if p.y < min_y:
                p.y = min_y
                p.vy = abs(p.vy) * e
            elif p.y > max_y:
                p.y = max_y
                p.vy = -abs(p.vy) * e

    def _resolve_particle_collisions(self) -> None:
        """粒子间弹性碰撞（沿连心线的冲量）/ Elastic pairwise collisions."""
        ps = self.particles
        e = self.restitution
        n = len(ps)
        for i in range(n):
            a = ps[i]
            for j in range(i + 1, n):
                b = ps[j]
                dx = b.x - a.x
                dy = b.y - a.y
                dist = math.hypot(dx, dy)
                if dist == 0.0:
                    nx, ny = 1.0, 0.0
                    dist = 1e-12
                else:
                    nx, ny = dx / dist, dy / dist

                # 法向相对速度，>0 表示相互接近 / approaching if > 0.
                rv = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny
                if rv <= 0:
                    continue

                inv_mass_sum = 1.0 / a.mass + 1.0 / b.mass
                # 冲量大小 j = (1+e) * rv / (1/ma + 1/mb) > 0；
                # a 受冲量 -j*n，b 受冲量 +j*n（等大反向，守恒动量与动能）。
                # Impulse j = (1+e)*rv/(1/ma+1/mb) > 0; -j*n on a, +j*n on b.
                impulse = (1.0 + e) * rv / inv_mass_sum
                a.vx -= impulse * nx / a.mass
                a.vy -= impulse * ny / a.mass
                b.vx += impulse * nx / b.mass
                b.vy += impulse * ny / b.mass

                # 轻微分离，避免下一帧重复碰撞 / nudge apart to avoid re-collision.
                overlap = 1e-9
                a.x -= nx * overlap
                a.y -= ny * overlap
                b.x += nx * overlap
                b.y += ny * overlap
