"""模板：一直开着、一行一行读键盘的模式（讲台模式、数字菜单）——用 input= 喂几行，走完一遍正事，再用命令行查结果。
用法：拷进项目的 tests/manual/，改下面标着 ← 改 的几行；文档串照项目改成“要求 N｜…”和人话的场景、期望。"""
import unittest, subprocess, sys, os, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app.py")                                  # ← 改：程序文件（照 design/interface.md）
ENV = {"APP_DIR": None, "APP_NOW": "2026-03-02 14:00:00"}           # ← 改：数据目录、现在几点的环境变量名；值为 None 的填数据目录
SETUP = [["加学生", "1001", "小明"], ["开课", "实验一"]]              # ← 改：先用命令行铺好的数据
MODE = ["讲台"]                                                     # ← 改：进入这个模式的参数（数字菜单的程序常是 []）
KEYS = "1001\n2\n\nf 95\nq\n"                                     # ← 改：依次敲的几行（空行就是单按回车）
SCREEN = ["正在叫"]                                                 # ← 改：模式里每做一下都该刷新出来的字
AFTER = [(["成绩", "1001", "实验一"], "95")]                         # ← 改：退出以后用命令行查，输出里该有的字

ENGLISH = re.compile(r"Traceback|Error|Exception|error|usage|Usage|invalid|not found|None\b")


def run(argv, d, inp=""):
    env = dict(os.environ)
    env.update({k: (d if v is None else v) for k, v in ENV.items()})
    return subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True, timeout=20, input=inp, cwd=d)


class StdinMode(unittest.TestCase):
    def test_stdin_mode(self):
        """要求 N｜在一直开着的模式里敲几下就把事办完
        场景：……打开……模式，依次敲：……
        期望：每一下都有中文回应、屏幕跟着刷新，没有英文报错，输入完了自己退出不卡住；退出后查……，是……。
        """
        d = tempfile.mkdtemp()
        for argv in SETUP:
            run(argv, d)
        r = run(MODE, d, KEYS)
        self.assertEqual(r.returncode, 0)
        self.assertIsNone(ENGLISH.search(r.stdout + r.stderr), r.stdout + r.stderr)
        for w in SCREEN:
            self.assertGreaterEqual(r.stdout.count(w), 2, f"「{w}」没有跟着刷新")
        for argv, want in AFTER:
            self.assertIn(want, run(argv, d).stdout, argv)


if __name__ == "__main__":
    unittest.main()
