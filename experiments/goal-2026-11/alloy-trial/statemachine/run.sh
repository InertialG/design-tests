#!/bin/bash
# 跑一个 Alloy 模型的全部命令（或一条），在共享机器上的跑法：
#   内核要杀进程时先杀求解器（choom）；到时整组一起杀（timeout），再按临时目录名查一遍有没有剩下的；临时目录放磁盘上、跑完就删。
# 用法：run.sh 模型.als [秒数上限，默认 600] [命令名 | checks | runs，默认全部]
#   checks / runs：只跑全部检查 / 全部 run（整文件超过一次的时限时分两份跑）。
# 输出在模型旁边的 _out_<模型名>/（每个实例一个 .txt，用 show.py 看），最后打印每条命令 SAT / UNSAT 和总用时。同时最多跑两个。
model=$(realpath "$1"); secs=${2:-600}; cmd=$3
dir=$(dirname "$model"); name=$(basename "$model" .als)
out=$dir/_out_$name${cmd:+_$cmd}; jt=$(mktemp -d "$dir/_jt.XXXX"); rm -rf "$out"
src=$model
if [ "$cmd" = checks ] || [ "$cmd" = runs ]; then
  # 另存一份只留一种命令的副本（命令可以跨行：范围写在下一行也算）
  keep=$([ "$cmd" = checks ] && echo check || echo run)
  src="$jt/$name.als"
  python3 - "$model" "$keep" > "$src" <<'PY'
import re, sys
text = open(sys.argv[1], encoding="utf-8").read(); keep = sys.argv[2]
m_ = re.sub(r"--[^\n]*|//[^\n]*", lambda m: " " * len(m.group(0)), text)
spans = []
for m in re.finditer(r"^[ \t]*(check|run)\b", m_, re.M):
    if m.group(1) == keep: continue
    i, d = m.start(), 0
    while i < len(m_):
        c = m_[i]; d += (c == "{") - (c == "}")
        if c == "\n" and d == 0 and not re.match(r"[ \t]+(for|expect)\b", m_[i + 1:i + 40]): break
        i += 1
    spans.append((m.start(), min(i + 1, len(text))))
for a, b in reversed(spans): text = text[:a] + text[b:]
sys.stdout.write(text)
PY
  cmdarg=""
else
  cmdarg=$cmd
fi
start=$(date +%s)
# timeout 自己成一个进程组，到时对整组发信号；java 的子进程（外部求解器）在同一组里。
choom -n 1000 -- timeout -k 10 "$secs" \
  "${ALLOY_JAVA:-java}" -Xmx1500m -Djava.io.tmpdir="$jt" \
  -jar "${ALLOY_JAR:-alloy.jar}" exec -f -t text ${cmdarg:+-c "$cmdarg"} -o "$out" "$src" 2>&1 | tee "$dir/_log_$name${cmd:+_$cmd}.txt"
rc=${PIPESTATUS[0]}
pkill -KILL -u "$(id -u)" -f -- "-Djava.io.tmpdir=$jt" 2>/dev/null && echo "还有进程没退，已杀"
rm -rf "$jt"
echo "退出码 $rc（124 = 到时被杀），用时 $(( $(date +%s) - start )) 秒，输出 $out"
