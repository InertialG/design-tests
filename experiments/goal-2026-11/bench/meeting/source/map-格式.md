# map.json 的格式

告诉量模型的脚本：接口里的每样东西在你的模型里是什么。脚本会往你的模型后面追加几个 sig 和 fact、去掉你的 run/check，再加自己的 run。

```json
{
  "params":   {"每天整点数": {"fun": "hoursPerDay"}, "...": {}},
  "types":    {"人": "Person"},
  "atoms":    {"大会议室": "Big", "小会议室": "Small", "电话间": "Phone"},
  "admin":    "Admin",
  "init":     "init",
  "scope":    "5",
  "reply_sig": "Outcome",
  "all_requests": "Request",
  "requests": {
    "订":   {"sig": "Book",   "args": {"谁": "who", "房间": "room", "开始": "start", "时长": "hours"}, "reply": "q.outcome"},
    "取消": {"sig": "Cancel", "args": {"谁": "who", "房间": "room", "开始": "start"}, "reply": "q.outcome"},
    "签到": {"sig": "CheckIn","args": {"谁": "who", "房间": "room", "开始": "start"}, "reply": "q.outcome"},
    "过":   {"sig": "Tick",   "args": {"几刻钟": "quarters"}}
  },
  "replies":  {"Booked": "订到", "Taken": "被占了", "...": "..."},
  "queries":  {"预订表": {"expr": "…一个 Room->Int->Int->Person 的式子…", "decl": "Room -> Int -> Int -> Person"}}
}
```

- `params`：每个能填的常数是哪个 `fun 名: Int { … }`，脚本会把函数体换成它要的数。
- `types`：人是哪个 sig。脚本会加 `one sig P0, P1, AD extends Person {}` 并把人数定死。
- `atoms`：三间房各是模型里哪个原子（`one sig`）。
- `admin`：一个式子，算出来是“管理员”这群人。脚本会加 fact 让它正好等于题里给的人。
- `init`：开头那一刻满足的谓词。
- `scope`：除人以外的个数上限（比如 `Request` 要几个）。整数位数和步数由脚本给。
- `requests`：每种请求是哪个 sig（一种请求一个 `var lone sig`，都 `extends` `all_requests`），参数是它的哪个字段；`reply` 是这个请求的回答，用 `q` 表示这个请求。请求的 sig 在某一刻有原子就是这一刻来了这个请求。
- `replies`：`reply_sig` 下面每个回答原子对到接口里的哪一类。
- `queries`：每种查看是一个只看这一刻的式子，`decl` 是它的类型。
