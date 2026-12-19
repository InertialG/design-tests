# map.json 的格式

告诉量模型的脚本：接口里的每样东西在你的模型里是什么。脚本会往你的模型后面追加几个 sig 和 fact、去掉你的 run/check，再加自己的 run。

```json
{
  "params":   {"每天分钟数": {"fun": "minutesPerDay"}, "...": {}},
  "types":    {"人": "Person"},
  "atoms":    {"一号机": "M1", "二号机": "M2", "等开机": "Waiting", "在烘": "Running"},
  "admin":    "Admin",
  "init":     "init",
  "scope":    "5",
  "reply_sig": "Outcome",
  "all_requests": "Request",
  "requests": {
    "排队": {"sig": "Join",  "args": {"谁": "who"}, "reply": "q.outcome"},
    "开机": {"sig": "Start", "args": {"谁": "who", "机器": "machine"}, "reply": "q.outcome"},
    "...":  {},
    "过":   {"sig": "Tick",  "args": {"几分钟": "minutes"}}
  },
  "replies":  {"Joined": "排上了", "...": "..."},
  "queries":  {
    "队":   {"expr": "…一个 Int->Person 的式子…", "decl": "Int -> Person"},
    "机器": {"expr": "…", "decl": "Machine -> Status -> Person -> Int"},
    "禁排": {"expr": "…", "decl": "set Person"}
  }
}
```

- `params`：每个能填的常数是哪个 `fun 名: Int { … }`，脚本会把函数体换成它要的数。
- `types`：人是哪个 sig。脚本会加 `one sig P0, P1, … , AD extends Person {}` 并把人数定死。
- `atoms`：接口里写死的名字（两台机器、两种状态）各是模型里哪个原子（`one sig`）。
- `admin`：一个式子，算出来是“管理员”这群人。脚本会加 fact 让它正好等于题里给的人。
- `init`：开头那一刻满足的谓词。
- `scope`：除人以外的个数上限（比如 `Request` 要几个）。整数位数和步数由脚本给。
- `requests`：每种请求是哪个 sig（一种请求一个 `var lone sig`，都 `extends` `all_requests`），参数是它的哪个字段；`reply` 是这个请求的回答，用 `q` 表示这个请求。请求的 sig 在某一刻有原子就是这一刻来了这个请求。
- `replies`：`reply_sig` 下面每个回答原子对到接口里的哪一类。
- `queries`：每种查看是一个只看这一刻的式子，`decl` 是它的类型。四列的查看，前两列在任何一刻都要能唯一确定一行。
