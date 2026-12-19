"""驱动：测试和程序之间薄薄的一层。只做三件事：把动作拼成命令行、把程序当子进程跑、把它打印的东西原样交回去。
不在这里做任何判断或补救：程序没做到的，驱动不替它做到。"""
import subprocess, sys, os
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")

def call(argv, ctx):
    env = dict(os.environ, BOOKS_DIR=ctx["datadir"], BOOKS_NOW=ctx["now"])
    if ctx.get("fault"):
        env["BOOKS_FAULT"] = ctx["fault"]
    r = subprocess.run([sys.executable, APP] + argv, env=env, capture_output=True, text=True, timeout=20)
    return r.stdout.strip()

def do(action, args, ctx):
    if action == "上架":
        return call(["上架", args["书"]], ctx)
    if action == "借书":
        return call(["借", args["谁"], args["书"]], ctx)
    if action == "还书":
        return call(["还", args["谁"], args["书"]], ctx)
    raise KeyError(action)

def look(query, args, ctx):
    if query == "在借":
        return call(["在借", args["谁"]], ctx).splitlines()
    if query == "超期名单":
        return call(["超期"], ctx).splitlines()
    if query == "在借总数":
        return call(["总数"], ctx)
    raise KeyError(query)
