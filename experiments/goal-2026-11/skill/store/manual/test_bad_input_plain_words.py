"""模板：输错、少给、格式不对时，程序用人话（中文）说清楚，不出英文报错和堆栈，也不弄坏已有数据。
用法：拷进项目的 tests/manual/，改下面标着 ← 改 的几行；文档串照项目改成“要求 N｜…”和人话的场景、期望。"""
import unittest, subprocess, sys, os, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app.py")                                  # ← 改：程序文件（照 design/interface.md）
ENV = {"APP_DIR": None, "APP_NOW": "2026-03-02 09:00:00"}           # ← 改：数据目录、现在几点的环境变量名；值为 None 的填数据目录
SETUP = [["登记", "小王"]]                                           # ← 改：先铺好一点数据
BAD_INPUTS = [[], ["乱敲一个"], ["help"], ["登记"], ["登记", "小王", "三个"]]   # ← 改：每个命令各来一两种错法：少给、多给、数字写成字、日期乱写、没有的东西
STILL_OK = (["看", "小王"], "小王")                                  # ← 改：之后再做一件事，输出里应该有的字（证明数据没坏）

ENGLISH = re.compile(r"Traceback|Error|Exception|error|usage|Usage|invalid|not found|None\b")


def run(argv, d):
    env = dict(os.environ)
    env.update({k: (d if v is None else v) for k, v in ENV.items()})
    return subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)


class PlainWords(unittest.TestCase):
    def test_bad_input_plain_words(self):
        """要求 N｜输错了、少写了，都用中文说清楚，不蹦英文报错
        场景：先……；再故意敲几种错法：……
        期望：每一种都给出一句中文的说明，没有英文报错，程序不卡住；之后原来的东西都还在。
        """
        d = tempfile.mkdtemp()
        for argv in SETUP:
            run(argv, d)
        for argv in BAD_INPUTS:
            r = run(argv, d)
            out = (r.stdout + r.stderr).strip()
            self.assertTrue(out, f"{argv} 什么都没说")
            self.assertRegex(out, r"[一-鿿]", f"{argv} 的提示里没有中文：{out}")
            self.assertIsNone(ENGLISH.search(out), f"{argv} 出现了英文报错：{out}")
        self.assertIn(STILL_OK[1], run(STILL_OK[0], d).stdout)


if __name__ == "__main__":
    unittest.main()
