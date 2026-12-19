"""试验：走X 的形状检查。体要是 some 变量: 整个 sig, … { 可_X[…]；其余每行都带 ' }。不带 ' 的行是藏起来的前置条件；量词域不是 sig 名是变窄。"""
import re,sys,pathlib
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[4] / 'scripts')); import alloy_lib
t=alloy_lib.mask_comments(pathlib.Path(sys.argv[1]).read_text())
sigs=set(re.findall(r"\bsig\s+(\w+)",t))|{"Int","Person","Book"}
bad=[]
for m in re.finditer(r"^pred (走\w+)\s*\{",t,re.M):
    body=t[m.end():alloy_lib.body_end(t,m.end()-1)-1]
    q=re.match(r"\s*some ([^{]*)\{",body)
    if q:
        for d in re.findall(r":\s*([^,{]+)",q.group(1)):
            if d.strip() not in sigs: bad.append(f"{m.group(1)}：量词的域「{d.strip()}」不是整个 sig")
        body=body[q.end():body.rfind("}")]
    for l in body.splitlines():
        l=l.strip()
        if l and "'" not in l and not re.fullmatch(r"可_\w+(\[[^\]]*\])?",l): bad.append(f"{m.group(1)}：这一行不带 '，是前置条件，要进 可_：{l}")
print("\n".join(bad) or "形状都对")
