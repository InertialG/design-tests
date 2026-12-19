#!/bin/bash
# 不限步数引擎（Electrod + NuSMV 或 nuXmv）的带上限跑法。2026-11-27 没加上限跑过一次，把机器内存吃光了。
# 用法：run.sh 模型.als 命令名 [秒数上限] [内存上限] [引擎：electrod.nusmv（默认）或 electrod.nuxmv]
# 放在一个临时的 systemd 服务里跑：内存封顶、不许用交换、到时或结束时整组进程一起杀。
# 要求：引擎在 $ALLOY_TOOLS/nusmv/bin 或 $ALLOY_TOOLS/nuxmv/bin（各有一层包装，见那里的脚本）。
model=$(realpath "$1"); cmd=$2; secs=${3:-180}; mem=${4:-4G}; solver=${5:-electrod.nusmv}
work=/tmp/unb; mkdir -p "$work"
out=$work/out_$(basename "$model" .als)_$cmd; jt=$(mktemp -d "$work/jt.XXXX"); rm -rf "$out"
start=$(date +%s.%N)
systemd-run --wait --pipe --collect \
  -p MemoryMax=$mem -p MemorySwapMax=0 -p RuntimeMaxSec=$secs -p KillMode=control-group \
  -E PATH=$ALLOY_TOOLS/nusmv/bin:$ALLOY_TOOLS/nuxmv/bin:/usr/bin:/bin --working-directory="$work" \
  "${ALLOY_JAVA:-java}" -XX:ActiveProcessorCount=1 -Djava.io.tmpdir=$jt \
  -jar "${ALLOY_JAR:-alloy.jar}" exec -f -s $solver -t xml -c "$cmd" -o "$out" "$model" > "$out.log" 2>&1
rc=$?
end=$(date +%s.%N); rm -rf "$jt"
sol=$(ls "$out"/*solution-0.xml 2>/dev/null | wc -l)
printf '%-28s 退出码 %-3s 用时 %5.1f 秒  实例文件 %s  ' "$cmd" "$rc" "$(echo "$end - $start" | bc)" "$sol"
grep -E "SAT|rror|xception|Memory peak|result:" "$out.log" | tr '\n' ' ' | cut -c1-160; echo
