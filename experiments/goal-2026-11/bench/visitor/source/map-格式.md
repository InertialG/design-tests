# map.json 的格式

告诉量模型的脚本：接口里的每样东西在你的模型里是什么。脚本会往你的模型后面追加几个 sig 和 fact、去掉你的 run/check，再加自己的 run。

```json
{
  "params":   {"每天小时数": {"fun": "hoursPerDay"}, "...": {}},
  "types":    {"员工": "Staff", "客人": "Guest"},
  "atoms":    {"已批": "Approved", "待批": "Pending"},
  "admin":    "Desk",
  "init":     "init",
  "scope":    "5",
  "reply_sig": "Outcome",
  "all_requests": "Request",
  "requests": {
    "申请": {"sig": "Apply", "args": {"谁": "who", "客人": "guest", "开始": "start", "时长": "hours"}, "reply": "q.outcome"},
    "...":  {},
    "过":   {"sig": "Tick",  "args": {"几小时": "hours"}}
  },
  "replies":  {"Waiting": "等批", "...": "..."},
  "queries":  {
    "通行证表": {"decl": "Guest -> Int -> Staff -> Int -> Status -> Int",
                 "rows": "…还挂着的证的集合…", "cols": ["r.guest", "r.start", "r.who", "r.hours", "(r in Ok => Approved else Pending)", "r.swipes"]},
    "进门记录": {"expr": "…", "decl": "Guest -> Int"}
  }
}
```

- `params`：每个能填的常数是哪个 `fun 名: Int { … }`，脚本会把函数体换成它要的数。
- `types`：员工、客人各是哪个 sig。脚本会加 `one sig E0, E1, FD extends Staff {}`、`one sig G0, G1 extends Guest {}` 并把个数定死。
- `atoms`：接口里写死的名字（“已批”“待批”）各是模型里哪个原子（`one sig`）。
- `admin`：一个式子，算出来是“前台”这群人。脚本会加 fact 让它正好等于题里给的人。
- `init`：开头那一刻满足的谓词。
- `scope`：除人以外的个数上限（比如 `Request` 要几个）。整数位数和步数由脚本给；新建的东西要几个，脚本按序列自己加。
- `requests`：每种请求是哪个 sig（一种请求一个 `var lone sig`，都 `extends` `all_requests`），参数是它的哪个字段；`reply` 是这个请求的回答，用 `q` 表示这个请求。请求的 sig 在某一刻有原子就是这一刻来了这个请求。
- `replies`：`reply_sig` 下面每个回答原子对到接口里的哪一类。
- `queries`：每种查看是一个只看这一刻的式子，`decl` 是它的类型（一元的写 `set X`）。四列及以上的查看，前两列在任何一刻都要能唯一确定一行。
- 五列及以上的查看（这里的通行证表）不要写成一个多元关系：Alloy 表示不了六元的。写 `rows`（哪些行，一个集合）和 `cols`（每列一个式子，用 `r` 指这一行），脚本按列拼。
