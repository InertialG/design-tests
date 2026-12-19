"""模板：什么参数都不带打开程序，出来一页中文的命令清单（或数字菜单），忘了怎么敲时一看就会。
用法：拷进项目的 tests/manual/，改下面标着 ← 改 的几行；文档串照项目改成“要求 N｜…”和人话的场景、期望。
要数字菜单（按数字一步步办事）的项目，把 COMMANDS 换成菜单上该有的几项，再照 test_offline_no_login.py 用 input= 喂数字走一遍。"""
import unittest, subprocess, sys, os, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app.py")                                  # ← 改：程序文件（照 design/interface.md）
ENV = {"APP_DIR": None}                                             # ← 改：数据目录的环境变量名；值为 None 的填数据目录
COMMANDS = ["新章", "写", "伏笔", "导出", "目录"]                    # ← 改：清单里必须出现的每一条命令（中文词）
MAX_LINES = 60                                                      # ← 改：“一页”最多几行


def run(argv, d):
    env = dict(os.environ)
    env.update({k: (d if v is None else v) for k, v in ENV.items()})
    return subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)


class BareRunHelp(unittest.TestCase):
    def test_bare_run_lists_commands(self):
        """要求 N｜什么都不带打开，就列出全部中文命令，每条带例子
        场景：忘了怎么敲，什么参数都不带直接运行程序。
        期望：打印一页中文的命令清单：……每条命令都在，带例子；没有英文报错，不卡住等输入，不用快捷键。
        """
        r = run([], tempfile.mkdtemp())
        self.assertEqual(r.returncode, 0)
        out = r.stdout
        for c in COMMANDS:
            self.assertRegex(out, r"(^|\s)" + re.escape(c) + r"(\s|$)", f"命令清单里没有「{c}」")
        self.assertNotRegex(out, r"Traceback|Error|usage|Usage|Ctrl|Alt\+")
        self.assertIn("例", out)
        self.assertLess(len(out.splitlines()), MAX_LINES, "清单太长，不像一页")


if __name__ == "__main__":
    unittest.main()
