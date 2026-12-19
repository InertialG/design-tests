"""模板：命令行直接用，不登录、不输密码、不联网。
用法：拷进项目的 tests/manual/，改下面标着 ← 改 的几行；文档串照项目改成“要求 N｜…”和人话的场景、期望。"""
import unittest, subprocess, sys, os, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = os.path.join(ROOT, "app.py")                                  # ← 改：程序文件（照 design/interface.md）

NET = re.compile(r"^\s*(import|from)\s+(socket|urllib|http|ssl|ftplib|smtplib|requests|xmlrpc|asyncio)\b", re.M)


ENV = {"TOOLROOM_DIR": None, "TOOLROOM_NOW": "2026-01-05 09:00:00"}   # ← 改：数据目录、现在几点的环境变量名；值为 None 的填数据目录
STEPS = [(["添工具", "电钻", "2"], "添好了"), (["借", "老张", "电钻"], "借到")]   # ← 改：从空目录开始做的几件事，和第一行该是的结果
LOOKS = [([], None), (["记录", "--人", "老张"], "电钻")]                 # ← 改：几样查看；第二项是输出里应有的字（None 表示只要正常退出）


def run(argv, d):
    env = dict(os.environ)
    env.update({k: (d if v is None else v) for k, v in ENV.items()})
    for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        env[k] = "http://127.0.0.1:9"          # 万一程序想连网，也连不上
    return subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True,
                          timeout=10, stdin=subprocess.DEVNULL)


class OfflineNoLogin(unittest.TestCase):
    def test_offline_no_login(self):
        """要求 N｜在命令行里直接用，不联网，不用账号密码
        场景：在一台新电脑上（空的数据目录），不输任何账号密码，直接敲命令：……；同时把网络堵死。
        期望：每一步都直接出结果，不停下来问密码、不卡住；程序里也没有任何连网的代码。
        """
        d = tempfile.mkdtemp()
        for argv, want in STEPS:
            self.assertEqual(run(argv, d).stdout.splitlines()[0], want)
        for argv, want in LOOKS:
            out = run(argv, d)
            self.assertEqual(out.returncode, 0)
            if want:
                self.assertIn(want, out.stdout)
            self.assertNotRegex(out.stdout + out.stderr, r"密码|登录|账号|password|login")
        src = open(APP, encoding="utf-8").read()
        self.assertIsNone(NET.search(src), "程序里有连网的代码")


if __name__ == "__main__":
    unittest.main()
