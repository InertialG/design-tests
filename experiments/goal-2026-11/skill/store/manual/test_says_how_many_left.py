"""模板：数量不够被拦下时，回答里明说“只剩几个”，不只是一句“不够”。
用法：拷进项目的 tests/manual/，改下面标着 ← 改 的几行；文档串照项目改成“要求 N｜…”和人话的场景、期望。"""
import unittest, subprocess, sys, os, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app.py")                                  # ← 改：程序文件（照 design/interface.md）
ENV = {"APP_DIR": None, "APP_NOW": "2026-03-02 16:00:00"}           # ← 改：数据目录、现在几点的环境变量名；值为 None 的填数据目录
SETUP = [["放", "鸭脖", "2"]]                                        # ← 改：铺好“手上正好有 N 个”
TOO_MUCH = [["用", "鸭脖", "3"]]                                     # ← 改：一两种要得比有的多的敲法（单样、一单多样里的一样）
BLOCKED = "不够"                                                     # ← 改：被拦下时第一行的结果名
SAYS = "鸭脖只剩 2"                                                  # ← 改：回答里必须出现的话（照 interface.md 约定的说法）


def run(argv, d):
    env = dict(os.environ)
    env.update({k: (d if v is None else v) for k, v in ENV.items()})
    return subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)


class SaysHowManyLeft(unittest.TestCase):
    def test_says_how_many_left(self):
        """要求 N｜不够时，回答里明说只剩几个
        场景：……只有 2 个，敲要 3 个……
        期望：被拦下，回答里明说“……只剩 2 ……”。
        """
        d = tempfile.mkdtemp()
        for argv in SETUP:
            run(argv, d)
        for argv in TOO_MUCH:
            out = run(argv, d).stdout
            self.assertEqual(out.splitlines()[0], BLOCKED, argv)
            self.assertIn(SAYS, out, argv)


if __name__ == "__main__":
    unittest.main()
