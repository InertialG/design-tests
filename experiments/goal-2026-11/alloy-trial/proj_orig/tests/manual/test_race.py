import unittest, subprocess, sys, os, tempfile
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "app.py")

class Race(unittest.TestCase):
    def test_last_copy(self):
        """要求 7｜两个人同时借最后一本，只有一个借到
        场景：书架上只有一本《三体》，小明和小红在同一瞬间各自来借（重复 10 回）。
        期望：每一回都是恰好一个人借到，另一个被告知被人借走了。
        """
        for _ in range(10):
            d = tempfile.mkdtemp()
            env = dict(os.environ, BOOKS_DIR=d)
            subprocess.run([sys.executable, APP, "上架", "三体"], env=env, capture_output=True)
            ps = [subprocess.Popen([sys.executable, APP, "借", w, "三体"], env=env, stdout=subprocess.PIPE, text=True) for w in ("小明", "小红")]
            outs = sorted(p.communicate()[0].strip() for p in ps)
            self.assertEqual(outs, ["借到", "被人借走了"])
