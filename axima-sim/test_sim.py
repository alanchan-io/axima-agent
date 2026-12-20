"""统一测试入口 / Unified test entry point.

运行 axima-sim 全部模块的测试，全部通过则打印
``[PASS] axima-sim all tests passed``。纯标准库，断言式测试，零第三方依赖。

Runs all axima-sim module tests; prints ``[PASS] axima-sim all tests passed``
when every test succeeds. Pure standard library, assertion-style tests.

运行方式 / Run::

    py test_sim.py
    python test_sim.py
"""

from __future__ import annotations

import math
import os
import sys
import traceback
from typing import Callable, List, Tuple

# 目录名含连字符，不能作为包名；把同目录加入 sys.path 以便直接导入。
# Directory name contains a hyphen so it is not a package; add it to sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from particles import ParticleSystem
from mechanics import projectile, orbit_velocity
from algorithm_viz import bubble_sort_steps, ascii_chart


def test_particles() -> None:
    """粒子系统：位置更新、无重力动能守恒、碰撞与重力 / Particle tests."""
    # 加两个粒子，step 后位置改变 / adding two particles, step changes position.
    ps = ParticleSystem(gravity=0)
    ps.add_particle(0.0, 0.0, 1.0, 0.0)
    ps.add_particle(5.0, 0.0, -0.5, 0.0)
    x0 = ps.particles[0].x
    x1 = ps.particles[1].x
    ps.step(0.1)
    assert ps.particles[0].x != x0, "粒子 1 位置未改变"
    assert ps.particles[1].x != x1, "粒子 2 位置未改变"

    # 无重力时总动能守恒（含一次弹性碰撞）/ kinetic energy conserved without gravity.
    ps2 = ParticleSystem(gravity=0)
    ps2.add_particle(0.0, 0.0, 1.0, 0.0)
    ps2.add_particle(2.0, 0.0, -1.0, 0.0)
    e0 = ps2.energy()
    for _ in range(2):
        ps2.step(0.5)  # 两步后两粒子相遇并弹性碰撞 / collide after two steps.
    assert abs(ps2.energy() - e0) < 1e-9, (e0, ps2.energy())

    # 重力使竖直速度下降 / gravity pulls vy downward.
    ps3 = ParticleSystem(gravity=9.8)
    p = ps3.add_particle(0.0, 10.0, 0.0, 0.0)
    ps3.step(0.1)
    assert p.vy < 0, "重力未生效 / gravity had no effect"


def test_mechanics() -> None:
    """力学：45 度抛体射程合理、圆轨道速度为正 / Mechanics tests."""
    # 45 度射程 v0²/g，落回发射高度 / 45-degree range is v0²/g.
    v0, g = 20.0, 9.8
    flight_time = 2.0 * v0 * math.sin(math.radians(45)) / g
    x_land, y_land = projectile(v0, 45, g, flight_time)
    assert abs(y_land) < 1e-6, y_land
    assert 35.0 < x_land < 45.0, x_land  # v0²/g ≈ 40.8

    # 一秒时抛物线位置为正 / positive position after one second.
    x1, y1 = projectile(v0, 45, g, 1.0)
    assert x1 > 0 and y1 > 0, (x1, y1)

    # 圆轨道速度 v = √(GM/r) 为正 / circular orbit speed is positive.
    v = orbit_velocity(4.0, G=1, M=1)
    assert v > 0, v
    assert abs(v - 0.5) < 1e-12, v


def test_algorithm_viz() -> None:
    """演算法视觉化：排序快照正确收尾、ASCII 图含字符 / Visualization tests."""
    # 冒泡排序每步快照，末项已排序 / final snapshot equals sorted array.
    arr = [5, 3, 8, 1, 2]
    steps = bubble_sort_steps(arr)
    assert steps[0] == arr, "首项应为初始数组"
    assert steps[-1] == sorted(arr), "末项应已排好序"
    assert arr == [5, 3, 8, 1, 2], "不应修改输入数组"
    assert len(steps) >= 2, "应记录至少一次交换"

    # ASCII 柱状图输出含 '#' 且行数正确 / chart contains '#' and right line count.
    chart = ascii_chart([3, 1, 2], width=10)
    assert "#" in chart, chart
    assert len(chart.splitlines()) == 3, chart


def main() -> int:
    """运行所有测试 / Run all tests."""
    tests: List[Tuple[str, Callable[[], None]]] = [
        ("particles", test_particles),
        ("mechanics", test_mechanics),
        ("algorithm_viz", test_algorithm_viz),
    ]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"[PASS] {name}")
        except Exception:  # 测试入口需捕获全部异常以汇总 / catch-all for summary.
            failed += 1
            print(f"[FAIL] {name}")
            traceback.print_exc()

    if failed:
        print(f"[FAIL] axima-sim: {failed}/{len(tests)} tests failed")
        return 1

    print("[PASS] axima-sim all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
