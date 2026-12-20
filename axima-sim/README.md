# Axima Sim

物理与数值模拟沙盒 / Physics & Numerical Simulation Sandbox

把「粒子系统、力学运动、轨道计算、演算法视觉化」做成可直接运行的轻量模块，
新概念可开一个模拟场景跑跑看。纯 Python 3 标准库，零外部依赖。

Lightweight, runnable modules for particle systems, mechanics, orbit computation
and algorithm visualization — open a simulation and just try a new idea.
Python 3 standard library only, zero external dependencies.

---

## 模块 / Modules

### 1. `particles.py` — 粒子系统 / Particle System

| API | 作用 / Purpose |
| --- | --- |
| `ParticleSystem(gravity=9.8, restitution=1.0, bounds=None)` | 创建二维粒子系统 / Create a 2D particle system |
| `add_particle(x, y, vx, vy, mass=1)` | 加入粒子 / Add a particle |
| `step(dt)` | 推进一个时间步（重力 + 边界反弹 + 粒子间弹性碰撞）/ Advance one step |
| `energy()` | 总动能 Σ½m(vx²+vy²) / Total kinetic energy |

显式欧拉积分；`gravity=0` 且 `restitution=1` 时总动能守恒，可用于数值实验。
提供可选边界 `(min_x, min_y, max_x, max_y)`，粒子越界时弹性反弹。
Explicit Euler integration; energy is conserved with no gravity and elastic
collisions. Optional rectangular walls bounce particles back.

```py
from particles import ParticleSystem

ps = ParticleSystem(gravity=0)
ps.add_particle(0, 0, 1, 0)
ps.add_particle(2, 0, -1, 0)
e0 = ps.energy()
for _ in range(2):
    ps.step(0.5)
assert abs(ps.energy() - e0) < 1e-9
```

### 2. `mechanics.py` — 力学运动 / Mechanics

| API | 作用 / Purpose |
| --- | --- |
| `projectile(v0, angle, g=9.8, t=1.0)` | 抛体在 t 时刻的 `(x, y)`（角度为度）/ Projectile position at time t |
| `orbit_velocity(r, G=1, M=1)` | 圆轨道速度 √(GM/r) / Circular orbit speed |

抛体：从原点发射，忽略空气阻力，`x = v0·cosθ·t`，`y = v0·sinθ·t − ½gt²`。
`angle` 用度，负值 y 表示落到发射高度以下。轨道速度由向心力等于引力推出。
Projectile is launched from the origin without air resistance; angle in degrees,
negative y means below launch height. Orbit speed comes from centripetal = gravity.

```py
from mechanics import projectile, orbit_velocity

x, y = projectile(20, 45, t=1.0)   # ≈ (14.14, 9.24)
v = orbit_velocity(4)             # = 0.5
```

### 3. `algorithm_viz.py` — 演算法视觉化 / Algorithm Visualization

| API | 作用 / Purpose |
| --- | --- |
| `bubble_sort_steps(arr)` | 冒泡排序每步快照列表（首项初始、末项已排序）/ Snapshots per swap |
| `ascii_chart(values, width=40)` | ASCII 柱状图多行字符串 / ASCII bar chart string |

把抽象演算法变成「看得见」的过程，便于教学与调试；输入不被修改。
Turns abstract algorithms into something watchable; inputs are never mutated.

```py
from algorithm_viz import bubble_sort_steps, ascii_chart

steps = bubble_sort_steps([5, 3, 8, 1, 2])
print(steps[-1])                       # [1, 2, 3, 5, 8]
print(ascii_chart([3, 1, 2], width=10))
```

---

## 测试 / Tests

```bash
py test_sim.py
# 全部通过输出 / all-pass output:
# [PASS] axima-sim all tests passed
```

`test_sim.py` 覆盖：粒子位置更新与无重力动能守恒、45° 抛体射程与圆轨道速度、
排序快照收尾与 ASCII 图字符输出。全部断言式测试，真实运行通过。
Covering particle motion & energy conservation, projectile range & orbit speed,
sort snapshots & ASCII chart output — all assertion-based and verified.
