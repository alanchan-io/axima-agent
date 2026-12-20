# -*- coding: utf-8 -*-
"""测试驱动闭环 / Test-driven development loop

红灯：写最小重现测试并确认其失败；绿灯：应用修复后确认通过；报告：记录
红→绿全过程。测试执行器可注入，便于用模拟函数验证状态机。标准库实现。
Red: write a minimal repro test and confirm it fails. Green: apply a fix and
confirm it passes. Report: record the red-to-green process. The test runner is
injectable so the state machine can be verified with mock functions.
"""
import time
from typing import Any, Callable, Dict, List, Optional


class TDDLoop:
    """红→绿状态机 / Red-to-green state machine.

    Args:
        test_runner: 可注入的测试执行函数，接收测试代码返回是否通过。
                     An injectable runner: receives test code, returns pass bool.
                     Defaults to exec-based runner.
    """

    def __init__(self, test_runner: Optional[Callable[[str], bool]] = None):
        self.test_runner = test_runner or self._default_test_runner
        self.steps: List[Dict[str, Any]] = []
        self.repro_code: Optional[str] = None
        self.expected_fail = True
        self.fix_fn: Optional[Callable[[], Any]] = None
        self.red_confirmed = False
        self.green_confirmed = False
        self._phase = "init"

    @staticmethod
    def _default_test_runner(test_code: str) -> bool:
        """默认执行器：exec 测试代码，无异常则视为通过。

        Default runner: exec the test code; no exception means pass.
        """
        namespace: Dict[str, Any] = {}
        try:
            exec(test_code, namespace)
            return True
        except Exception:
            return False

    def _record(self, action: str, **kw: Any) -> None:
        step = {"action": action, "phase": self._phase, "ts": round(time.time(), 6)}
        step.update(kw)
        self.steps.append(step)

    def write_repro(self, test_code: str, expected_fail: bool = True) -> "TDDLoop":
        """写下最小重现测试 / Write the minimal reproduction test.

        Args:
            test_code: 测试源码 / test source code
            expected_fail: 是否期望初始失败 / whether failure is expected initially
        Returns:
            self，便于链式调用 / self for chaining
        """
        self.repro_code = test_code
        self.expected_fail = bool(expected_fail)
        self._phase = "repro_written"
        self._record("write_repro", expected_fail=self.expected_fail,
                     code=test_code)
        return self

    def run_red(self) -> bool:
        """红灯：确认重现测试失败 / Confirm the repro test fails.

        Returns:
            是否如预期失败 / whether it failed as expected
        Raises:
            ValueError: 尚未写重现测试 / no repro test written
            RuntimeError: 测试未如预期失败 / test did not fail as expected
        """
        if not self.repro_code:
            raise ValueError("no reproduction test written / 未写重现测试")
        passed = bool(self.test_runner(self.repro_code))
        red_ok = passed != self.expected_fail
        if red_ok:
            self.red_confirmed = True
            self._phase = "red"
        self._record("run_red", passed=passed, ok=red_ok)
        if not red_ok:
            raise RuntimeError(
                "red phase failed: test %s (expected_fail=%s) / "
                "红灯失败：测试结果 %s（期望失败=%s）"
                % (passed, self.expected_fail, passed, self.expected_fail))
        return red_ok

    def apply_fix(self, fix_fn: Callable[[], Any]) -> "TDDLoop":
        """应用修复 / Apply the fix.

        调用 fix_fn() 以执行修复动作（例如改变全局状态供测试执行器读取）。
        Calls fix_fn() to apply the fix (e.g. mutate state read by the runner).
        """
        self.fix_fn = fix_fn
        result = fix_fn()
        self._phase = "fix"
        self._record("apply_fix", result=result)
        return self

    def run_green(self) -> bool:
        """绿灯：确认修复后测试通过 / Confirm the test passes after the fix.

        Returns:
            是否通过 / whether the test passed
        Raises:
            RuntimeError: 测试仍未通过 / test still fails
        """
        if not self.repro_code:
            raise ValueError("no reproduction test written / 未写重现测试")
        passed = bool(self.test_runner(self.repro_code))
        green_ok = passed
        if green_ok:
            self.green_confirmed = True
            self._phase = "green"
        self._record("run_green", passed=passed, ok=green_ok)
        if not green_ok:
            raise RuntimeError(
                "green phase failed: test still fails / 绿灯失败：测试仍失败")
        return green_ok

    def report(self) -> Dict[str, Any]:
        """生成红→绿报告 / Produce the red-to-green report.

        Returns:
            含阶段、确认状态、步骤与总体成功标志的字典。
            A dict with phase, confirmation flags, steps and overall success.
        """
        return {
            "phase": self._phase,
            "red_confirmed": self.red_confirmed,
            "green_confirmed": self.green_confirmed,
            "success": self.red_confirmed and self.green_confirmed,
            "steps": self.steps,
        }


if __name__ == "__main__":
    # 用可注入执行器模拟：修复前失败，修复后通过。
    # Injectable runner: fails before fix, passes after fix.
    state = {"fixed": False}

    def runner(code):
        return state["fixed"]

    loop = TDDLoop(test_runner=runner)
    loop.write_repro("assert add(1, 2) == 3")
    loop.run_red()
    loop.apply_fix(lambda: state.__setitem__("fixed", True))
    loop.run_green()
    rep = loop.report()
    print("phase:", rep["phase"], "success:", rep["success"])
    print("steps:", [s["action"] for s in rep["steps"]])
