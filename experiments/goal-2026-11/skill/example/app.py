#!/usr/bin/env python3
"""图书角：python3 app.py 上架|借|还|在借|超期|总数 …  数据在 $BOOKS_DIR/books.json"""
import sys, os, json, fcntl, datetime
DIR = os.environ.get("BOOKS_DIR", os.path.expanduser("~/.books"))
PATH = os.path.join(DIR, "books.json")

def now():
    s = os.environ.get("BOOKS_NOW")
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S") if s else datetime.datetime.now()

def save(d):
    if os.environ.get("BOOKS_FAULT") == "存不进去":
        raise OSError("disk")
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, PATH)

def overdue(d, who):
    return any(l["who"] == who and (now() - datetime.datetime.fromisoformat(l["at"])).total_seconds() >= 14 * 86400 for l in d["loans"])

def main(a):
    os.makedirs(DIR, exist_ok=True)
    lock = open(os.path.join(DIR, "lock"), "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    d = json.load(open(PATH)) if os.path.exists(PATH) else {"books": [], "loans": []}
    cmd = a[0]
    try:
        if cmd == "上架":
            if a[1] in d["books"]: print("已经有了"); return 3
            d["books"].append(a[1]); save(d); print("上架了"); return 0
        if cmd == "借":
            who, book = a[1], a[2]
            if book not in d["books"]: print("没这本书"); return 3
            if any(l["book"] == book for l in d["loans"]): print("被人借走了"); return 3
            if overdue(d, who): print("有书超期未还"); return 3
            if sum(l["who"] == who for l in d["loans"]) >= 3: print("借满了"); return 3
            d["loans"].append({"who": who, "book": book, "at": now().isoformat()}); save(d); print("借到"); return 0
        if cmd == "还":
            who, book = a[1], a[2]
            keep = [l for l in d["loans"] if not (l["who"] == who and l["book"] == book)]
            if len(keep) == len(d["loans"]): print("没借过"); return 3
            d["loans"] = keep; save(d); print("还了"); return 0
        if cmd == "在借":
            for l in d["loans"]:
                if l["who"] == a[1]: print(l["book"])
            return 0
        if cmd == "超期":
            for w in sorted({l["who"] for l in d["loans"] if overdue(d, l["who"])}): print(w)
            return 0
        if cmd == "总数":
            print(len(d["loans"])); return 0
    except OSError:
        print("没存上"); return 4
    return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
