-- 洗衣房烘干机排队（讨论.md 1–12 句）。状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 一刻最多一个请求。时间只靠“过”往前走；一次“过”里发生的事（烘完、叫人、爽约、过午夜）在这一步里按时间先后一次办完。
-- 没建模：同一刻多个请求；机器坏了以外的停机原因；通知怎么送到手机。

-- 能填的常数。【脚手架】为了求解器跑得动，这里填的是缩小的数，原文的数写在后面（接口.md）；
-- 量模型的脚本会换成它要的数。模型里别处不出现数字常量（除了 0、1）。
fun minutesPerDay: Int { 10 }   -- 原文 1440
fun dryTime: Int { 4 }          -- 原文 60（第 4 句）
fun waitLimit: Int { 3 }        -- 原文 10（第 5 句）
fun maxQueue: Int { 3 }         -- 原文 8（第 7 句）
fun dailyRuns: Int { 2 }        -- 原文 2（第 8 句）
fun noShowLimit: Int { 2 }      -- 原文 2（第 9 句）

-- ═════ 1. 名词和状态 ═════
sig Person {
  var pos: set Int,        -- 在队里的位置，1 是队头；不在队里就没有（“最多一个”由 queueShape 查）
  var runs: one Int,       -- 今天开过几次机
  var noShows: one Int     -- 今天爽约几次
}
sig Admin in Person {}     -- 物业的人（第 11 句）；世界给定，不变
abstract sig Status {}
one sig Waiting, Running extends Status {}       -- 等开机 / 在烘
abstract sig Machine {
  var status: set Status,  -- 空着就没有
  var user: set Person,    -- 等开机的人或正在烘的人
  var began: set Int       -- 等开机：轮到他的时刻；在烘：开机的时刻
}
one sig M1, M2 extends Machine {}                -- 就这两台（第 1 句）
one sig Clock { var now: one Int }               -- 分钟

fun Queued: set Person { pos.Int }               -- 在排、还没轮到的人
fun waiters: set Person { (status.Waiting).user }
fun runners: set Person { (status.Running).user }
fun holders: set Person { Queued + Machine.user } -- 占着位置的人（第 6 句）
fun freeMachines: set Machine { Machine - status.Status }

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                      -- 命令里 Request 的个数要 ≥ 种类数（这里 5）
var lone sig Join extends Request { var who: one Person }
var lone sig Start extends Request { var who: one Person, var machine: one Machine }
var lone sig Leave extends Request { var who: one Person }
var lone sig Remove extends Request { var who: one Person, var target: one Person }   -- who 是下命令的人
var lone sig Tick extends Request { var minutes: one Int }

fact environment { always {
  lone Request                                                       -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.minutes > 0
  all q: Tick | plus[Clock.now, q.minutes] > Clock.now               -- 【脚手架】别让时间绕回去
  all q: Tick | plus[plus[Clock.now, q.minutes], dryTime] > plus[Clock.now, q.minutes]   -- 【脚手架】到点的时刻也不绕回
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Joined, AlreadyHolding, QueueFull, OverQuota, Banned,
        Started, NotYourTurn, WrongMachine,
        Left, AlreadyDrying, NotHolding,
        Removed, NotAdmin extends Outcome {}

pred overQuota[p: Person] { p not in Admin and p.runs >= dailyRuns }   -- 第 8 句；管理员不限（第 11 句）
pred banned[p: Person]    { p.noShows >= noShowLimit }                 -- 第 9 句
fun bannedPeople: set Person { { p: Person | banned[p] } }

-- 几条同时成立时先说哪个：原文没说，是写模型的人定的（问题.md 第 8、12 条）
fun Join.outcome: one Outcome {
  this.who in holders => AlreadyHolding else       -- 第 6 句
  banned[this.who] => Banned else
  overQuota[this.who] => OverQuota else
  #Queued >= maxQueue => QueueFull else Joined     -- 第 7 句
}
fun Start.outcome: one Outcome {
  (Waiting in this.machine.status and this.who in this.machine.user) => Started else
  this.who in waiters => WrongMachine else NotYourTurn     -- 轮到了但按错了机器：原文没有，归“其他拒绝”
}
fun Leave.outcome: one Outcome {
  this.who in Queued + waiters => Left else        -- 第 10 句：没开机之前随时可以退
  this.who in runners => AlreadyDrying else NotHolding
}
fun Remove.outcome: one Outcome {
  this.who not in Admin => NotAdmin else           -- 第 11 句
  this.target in holders => Removed else NotHolding
}

-- ═════ 4. 变化 ═════
fun okJoin:   set Join   { { q: Join   | q.outcome = Joined } }     -- 这一刻办成的请求；没有就是空的
fun okStart:  set Start  { { q: Start  | q.outcome = Started } }
fun okLeave:  set Leave  { { q: Leave  | q.outcome = Left } }
fun okRemove: set Remove { { q: Remove | q.outcome = Removed } }

-- 不是“过”的一步
fun outPerson: set Person { okLeave.who + okRemove.target }        -- 这一步离开的人
fun vacated: set Machine { user.outPerson }                        -- 因此空出来的机器
fun head: set Person { { p: Queued | p.pos = 1 } }
fun firstFree: set Machine { M1 in freeMachines => M1 else M2 in freeMachines => M2 else none }   -- 两台都空先给一号机（第 2 句）
fun called: Machine -> Person {                                    -- 这一步被叫去哪台机器的人
  vacated -> head                                                  -- 腾出的机器叫队头
  + (some freeMachines => firstFree -> okJoin.who else none -> none)   -- 机器空着又没人排，一排上就轮到（第 3 句）
}
fun leftQueue: set Person { (outPerson & Queued) + Machine.called }
fun stepPos: Person -> Int {
  { p: Queued - leftQueue, k: Int | k = minus[p.pos, #{ r: leftQueue & Queued | r.pos < p.pos }] }
  + (okJoin.who - Machine.called) -> plus[#Queued, 1]
}

-- “过”的一步：从现在到时刻 t 之间没有请求。每台忙着的机器从 due 起，每隔 waitLimit 分钟叫一次队头
-- （叫到的人这一段里不可能开机，十分钟到了就爽约、再叫下一个）。两台的叫人时刻按先后合起来，同一分钟一号机先。
pred busy[m: Machine] { some m.status }
fun due[m: Machine]: Int {                                         -- 这台机器下一次空出来的时刻
  Running in m.status => plus[m.began, dryTime] else plus[m.began, waitLimit]
}
fun cnt[m: Machine, t: Int]: Int {                                 -- 到 t 为止（含）这台机器叫过几次人
  (busy[m] and t >= due[m]) => plus[div[minus[t, due[m]], waitLimit], 1] else 0
}
fun nCalled[t: Int]: Int { plus[cnt[M1, t], cnt[M2, t]] }          -- 到 t 为止（含）两台合计叫过几次
fun lastCall[m: Machine, t: Int]: Int {                            -- 到 t 为止这台机器最后一次叫人的时刻
  plus[due[m], mul[div[minus[t, due[m]], waitLimit], waitLimit]]
}
fun rank[m: Machine, t: Int]: Int {                                -- 那一次叫的是队里第几个
  m = M1 => plus[cnt[M1, lastCall[M1, t]], cnt[M2, minus[lastCall[M1, t], 1]]]
       else plus[cnt[M2, lastCall[M2, t]], cnt[M1, lastCall[M2, t]]]
}
pred fires[m: Machine, t: Int]    { busy[m] and due[m] <= t }      -- 到 t 为止这台机器空出来过
pred refilled[m: Machine, t: Int] { fires[m, t] and rank[m, t] <= #Queued }   -- 而且最后一次叫到了人
fun statusAt[t: Int]: Machine -> Status {
  { m: Machine, s: Status | fires[m, t] => (refilled[m, t] and s = Waiting) else s in m.status }
}
fun userAt[t: Int]: Machine -> Person {
  { m: Machine, p: Person | fires[m, t] => (refilled[m, t] and p in Queued and p.pos = rank[m, t]) else p in m.user }
}
fun sinceAt[t: Int]: Machine -> Int {
  { m: Machine, x: Int | fires[m, t] => (refilled[m, t] and x = lastCall[m, t]) else x in m.began }
}
fun posAt[t: Int]: Person -> Int {
  { p: Queued, k: Int | p.pos > nCalled[t] and k = minus[p.pos, nCalled[t]] }
}
fun dayOf[t: Int]: Int { div[t, minutesPerDay] }
fun dayStart[t: Int]: Int { mul[dayOf[t], minutesPerDay] }
pred sameDay[t: Int] { dayOf[t] = dayOf[Clock.now] }
fun noShowersTodayAt[t: Int]: set Person {                         -- 到 t 为止爽约、并且爽约在 t 那一天的人
  { p: Queued | p.pos <= nCalled[minus[t, waitLimit]]                                   -- 叫到时刻 ≤ t − 等候时限
                and p.pos > nCalled[minus[minus[dayStart[t], waitLimit], 1]] }          -- 爽约时刻（叫到 + 等候时限）≥ 当天起点
  + { p: Person | some m: Machine | Waiting in m.status and p in m.user and fires[m, t] and due[m] >= dayStart[t] }
}
fun noShowsAt[t: Int]: Person -> Int {
  { p: Person, v: Int | v = plus[(sameDay[t] => p.noShows else 0), (p in noShowersTodayAt[t] => 1 else 0)] }
}
fun runsAt[t: Int]: Person -> Int { sameDay[t] => runs else Person -> 0 }   -- 过了午夜清零
fun tickEnd: Int { plus[Clock.now, Tick.minutes] }                 -- 只在 some Tick 时用

pred init {
  no pos and no status and no user and no began
  runs = Person -> 0 and noShows = Person -> 0 and Clock.now = 0
}
fact step { always {
  pos'     = (some Tick => posAt[tickEnd] else stepPos)
  status'  = (some Tick => statusAt[tickEnd] else
              status - (vacated + okStart.machine) -> Status + okStart.machine -> Running + called.Person -> Waiting)
  user'    = (some Tick => userAt[tickEnd] else user - vacated -> Person + called)
  began'   = (some Tick => sinceAt[tickEnd] else
              began - (vacated + okStart.machine) -> Int + (called.Person + okStart.machine) -> Clock.now)
  runs'    = (some Tick => runsAt[tickEnd] else runs ++ { p: okStart.who, v: Int | v = plus[p.runs, 1] })
  noShows' = (some Tick => noShowsAt[tickEnd] else noShows)
  Clock.now' = (some Tick => tickEnd else Clock.now)
}}

-- ═════ 5. 应该成立的 ═════
-- 按构造成立、不另查（K8）：回答只有各自列的那几种；“禁排”查看就是会被答“被禁排”的人；队头就是位置 1 的人。
pred queueShape {                                                  -- 位置正好是 1..队长，各一个
  all p: Person | lone p.pos
  all p: Queued | p.pos >= 1 and p.pos <= #Queued
  all disj p, r: Queued | p.pos != r.pos
}
pred queueWithinCap { #Queued <= maxQueue }                        -- 第 7 句
pred machineShape { all m: Machine | (no m.status and no m.user and no m.began) or (one m.status and one m.user and one m.began) }
pred onePlacePerPerson { no Queued & Machine.user and (all p: Person | lone user.p) }   -- 第 6 句
pred freeMeansNoQueue { some freeMachines implies no Queued }       -- 机器空着就不会有人在排（第 2、3 句）
pred timesInOrder { Clock.now >= 0 and (all m: Machine | busy[m] implies (m.began >= 0 and m.began <= Clock.now and Clock.now < due[m])) }
pred countsInRange { all p: Person | p.runs >= 0 and p.noShows >= 0 and p.noShows <= noShowLimit }
pred withinDailyRuns { all p: Person - Admin | p.runs <= dailyRuns }  -- 第 8 句
pred holdersMayJoin {                                              -- 在排和等开机的人，排的时候没被拒，之后也没变
  all p: Queued + waiters | p.noShows < noShowLimit and (p not in Admin implies p.runs < dailyRuns)
}
pred bannedHoldNothing { no bannedPeople & holders }               -- 第 9 句
pred quotaAndBanExclusive { all p: Person - Admin | not (overQuota[p] and banned[p]) }   -- 同一天又烘满又爽约满做不到：两样都要先排上，先满的那样挡住后一次排队（照 K2 为 Banned_OverQuota_never 补的）

pred ranges { plus[Clock.now, dryTime] > Clock.now and plus[Clock.now, waitLimit] > Clock.now and (all p: Admin | plus[p.runs, 1] > p.runs) }   -- 【脚手架】检查的起点里时间不绕回

pred inv { queueShape and queueWithinCap and machineShape and onePlacePerPerson and freeMeansNoQueue
           and timesInOrder and countsInRange and withinDailyRuns and holdersMayJoin and bannedHoldNothing
           and quotaAndBanExclusive }

check queueShape_init        { init implies queueShape }                     for 4 but 6 Int, 1 Request, 1 steps
check queueShape_step        { (inv and ranges) implies after queueShape }   for 4 but 6 Int, 1 Request, 2 steps
check queueWithinCap_init    { init implies queueWithinCap }                 for 4 but 6 Int, 1 Request, 1 steps
check queueWithinCap_step    { (inv and ranges) implies after queueWithinCap } for 4 but 6 Int, 1 Request, 2 steps
check machineShape_init      { init implies machineShape }                   for 4 but 6 Int, 1 Request, 1 steps
check machineShape_step      { (inv and ranges) implies after machineShape } for 4 but 6 Int, 1 Request, 2 steps
check onePlacePerPerson_init { init implies onePlacePerPerson }              for 4 but 6 Int, 1 Request, 1 steps
check onePlacePerPerson_step { (inv and ranges) implies after onePlacePerPerson } for 4 but 6 Int, 1 Request, 2 steps
check freeMeansNoQueue_init  { init implies freeMeansNoQueue }               for 4 but 6 Int, 1 Request, 1 steps
check freeMeansNoQueue_step  { (inv and ranges) implies after freeMeansNoQueue } for 4 but 6 Int, 1 Request, 2 steps
check timesInOrder_init      { init implies timesInOrder }                   for 4 but 6 Int, 1 Request, 1 steps
check timesInOrder_step      { (inv and ranges) implies after timesInOrder } for 4 but 6 Int, 1 Request, 2 steps
check countsInRange_init     { init implies countsInRange }                  for 4 but 6 Int, 1 Request, 1 steps
check countsInRange_step     { (inv and ranges) implies after countsInRange } for 4 but 6 Int, 1 Request, 2 steps
check withinDailyRuns_init   { init implies withinDailyRuns }                for 4 but 6 Int, 1 Request, 1 steps
check withinDailyRuns_step   { (inv and ranges) implies after withinDailyRuns } for 4 but 6 Int, 1 Request, 2 steps
check holdersMayJoin_init    { init implies holdersMayJoin }                 for 4 but 6 Int, 1 Request, 1 steps
check holdersMayJoin_step    { (inv and ranges) implies after holdersMayJoin } for 4 but 6 Int, 1 Request, 2 steps
check bannedHoldNothing_init { init implies bannedHoldNothing }              for 4 but 6 Int, 1 Request, 1 steps
check bannedHoldNothing_step { (inv and ranges) implies after bannedHoldNothing } for 4 but 6 Int, 1 Request, 2 steps
check quotaAndBanExclusive_init { init implies quotaAndBanExclusive }              for 4 but 6 Int, 1 Request, 1 steps
check quotaAndBanExclusive_step { (inv and ranges) implies after quotaAndBanExclusive } for 4 but 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，用自己的话说它改了什么、别的都没动 ═════
pred machinesSame { status' = status and user' = user and began' = began }
pred countsSame   { runs' = runs and noShows' = noShows }
pred unchanged    { pos' = pos and machinesSame and countsSame and Clock.now' = Clock.now }
pred joinedEffect { all q: okJoin | countsSame and Clock.now' = Clock.now and (
  (some freeMachines implies                                       -- 有空机器：直接轮到，空的里头号小的那台
     (let m = (M1 in freeMachines => M1 else M2) |
        m.status' = Waiting and m.user' = q.who and m.began' = Clock.now and pos' = pos
        and (all o: Machine - m | o.status' = o.status and o.user' = o.user and o.began' = o.began)))
  and (no freeMachines implies                                     -- 两台都忙：排到队尾
     (machinesSame and q.who.pos' = plus[#Queued, 1] and (all p: Queued | p.pos' = p.pos) and Queued' = Queued + q.who))) }
pred startedEffect { all q: okStart | pos' = pos and noShows' = noShows and Clock.now' = Clock.now
  and q.machine.status' = Running and q.machine.user' = q.who and q.machine.began' = Clock.now
  and (all o: Machine - q.machine | o.status' = o.status and o.user' = o.user and o.began' = o.began)
  and q.who.runs' = plus[q.who.runs, 1] and (all p: Person - q.who | p.runs' = p.runs) }
-- 退出和移出办成之后一样：这个人什么位置都没了；排在他后面的往前挪一位；他占的机器叫队头（没人就空着）；不算爽约
pred goneEffect[x: Person] { countsSame and Clock.now' = Clock.now and x not in Queued' + Machine.user'
  and (x in Queued implies (machinesSame and (all p: Queued - x | p.pos' = (p.pos > x.pos => minus[p.pos, 1] else p.pos))))
  and (x in Machine.user implies (let m = user.x |
        (all o: Machine - m | o.status' = o.status and o.user' = o.user and o.began' = o.began)
        and (no Queued implies (no m.status' and no m.user' and no m.began' and no pos'))
        and (some Queued implies (m.status' = Waiting and m.began' = Clock.now and (some h: Queued | h.pos = 1 and m.user' = h))
                                  and (all p: Queued | p.pos > 1 implies p.pos' = minus[p.pos, 1])))) }
pred leftEffect    { all q: okLeave | goneEffect[q.who] }
pred removedEffect { all q: okRemove | goneEffect[q.target] }
fun answer: set Outcome {
  { r: Outcome | (some q: Join | q.outcome = r) or (some q: Start | q.outcome = r)
              or (some q: Leave | q.outcome = r) or (some q: Remove | q.outcome = r) }
}
fun refusals: set Outcome { AlreadyHolding + QueueFull + OverQuota + Banned + NotYourTurn + WrongMachine + AlreadyDrying + NotHolding + NotAdmin }
pred refusedChangesNothing { some answer & refusals implies unchanged }
pred quietChangesNothing   { no Request implies unchanged }
-- 过一分钟：用自己的话说一遍（不借 step 里的函数）。到点的机器：在烘的烘完、等开机的爽约；
-- 到点的机器按号叫队头（同一分钟两台都到点，一号机叫第 1 个、二号机叫第 2 个）；没到点的不动；过午夜清零。
pred tickOneEffect { all q: Tick | q.minutes = 1 implies (
  let t = plus[Clock.now, 1], newDay = (div[t, minutesPerDay] != div[Clock.now, minutesPerDay]),
      ends = { m: Machine | (Running in m.status and plus[m.began, dryTime] = t) or (Waiting in m.status and plus[m.began, waitLimit] = t) },
      noShowers = (ends & status.Waiting).user |
    Clock.now' = t
    and (all m: Machine - ends | m.status' = m.status and m.user' = m.user and m.began' = m.began)
    and (all m: ends | let k = ((m = M1 or M1 not in ends) => 1 else plus[1, 1]) |
          (some p: Queued | p.pos = k) => (m.status' = Waiting and m.began' = t and m.user'.pos = k)
                                        else (no m.status' and no m.user' and no m.began'))
    and (all p: Queued | p.pos > #ends implies p.pos' = minus[p.pos, #ends])
    and (all p: Queued | p.pos <= #ends implies no p.pos')
    and (all p: Person | p.runs' = (newDay => 0 else p.runs))
    and (all p: noShowers | p.noShows' = (newDay => 1 else plus[p.noShows, 1]))
    and (all p: Person - noShowers | p.noShows' = (newDay => 0 else p.noShows))) }
check joinedEffect_any          { inv implies joinedEffect }          for 4 but 6 Int, 1 Request, 2 steps
check startedEffect_any         { inv implies startedEffect }         for 4 but 6 Int, 1 Request, 2 steps
check leftEffect_any            { inv implies leftEffect }            for 4 but 6 Int, 1 Request, 2 steps
check removedEffect_any         { inv implies removedEffect }         for 4 but 6 Int, 1 Request, 2 steps
check refusedChangesNothing_any { inv implies refusedChangesNothing } for 4 but 6 Int, 1 Request, 2 steps
check quietChangesNothing_any   { inv implies quietChangesNothing }   for 4 but 6 Int, 1 Request, 2 steps
check tickOneEffect_any         { (inv and ranges) implies tickOneEffect } for 4 but 6 Int, 1 Request, 2 steps
-- 先过 1 分钟再过 b 分钟，和一次过 1+b 分钟走到同一个状态。和上一条合起来（对分钟数归纳），任意长的“过”都由一分钟一分钟的说法定下来。
-- 第一次写成任意 a 再 b，4 个人 590 秒没跑完；a 取 1 就够归纳用。
pred tickTwiceIsTickSum { (some Tick and Tick.minutes = 1 and after some Tick) implies
  (let t = plus[plus[Clock.now, Tick.minutes], (Tick.minutes)'] |
     pos'' = posAt[t] and status'' = statusAt[t] and user'' = userAt[t] and began'' = sinceAt[t]
     and runs'' = runsAt[t] and noShows'' = noShowsAt[t] and Clock.now'' = t) }
check tickTwiceIsTickSum_any    { (inv and ranges) implies tickTwiceIsTickSum } for 3 but 5 Int, 1 Request, 3 steps   -- 【缩了范围】4 人 6 位 400 秒没跑完

-- ═════ 5c. 人说过的先后和边界再说一遍（K7） ═════
pred bothFreeGoesToM1 { all q: Join, p: q.who | (no M1.status and no M2.status and q.outcome = Joined) implies after (M1.user = p and M1.status = Waiting) }   -- 第 2 句
pred freeMachineCallsAtOnce { all q: Join, p: q.who | (some freeMachines and q.outcome = Joined) implies after (p in waiters) }   -- 第 3 句
pred dryEndsAtDryTime { all q: Tick, m: status.Running, p: m.user |                               -- 第 4 句：烘满时长就空出来
  (plus[m.began, dryTime] <= plus[Clock.now, q.minutes] implies p not in holders')
  and (plus[m.began, dryTime] > plus[Clock.now, q.minutes] implies (m.status' = Running and m.user' = p and m.began' = m.began)) }
pred noShowAtWaitLimit { all q: Tick, m: status.Waiting, p: m.user |                              -- 第 5 句：等满时限没开就移出、记爽约（记在爽约那一分钟的那天）
  let t = plus[Clock.now, q.minutes], miss = plus[m.began, waitLimit] |
  (miss <= t implies (p not in holders'
     and p.noShows' = (div[miss, minutesPerDay] = div[t, minutesPerDay]
                       => plus[(div[t, minutesPerDay] = div[Clock.now, minutesPerDay] => p.noShows else 0), 1] else 0)))
  and (miss > t implies (m.status' = Waiting and m.user' = p and m.began' = m.began)) }
pred holderCannotJoin  { all q: Join | q.who in holders implies q.outcome = AlreadyHolding }           -- 第 6 句
pred fullQueueRefuses  { all q: Join | (q.who not in holders + bannedPeople and not overQuota[q.who] and #Queued >= maxQueue) implies q.outcome = QueueFull }   -- 第 7 句
pred quotaRefuses      { all q: Join | (q.who not in holders + bannedPeople + Admin and q.who.runs >= dailyRuns) implies q.outcome = OverQuota }   -- 第 8 句
pred bannedRefused     { all q: Join | (q.who not in holders and q.who.noShows >= noShowLimit) implies q.outcome = Banned }     -- 第 9 句
pred runnerCannotLeave { all q: Leave | q.who in runners implies q.outcome = AlreadyDrying }            -- 第 10 句
pred adminRemovesAnyone { all q: Remove | (q.who in Admin and q.target in holders) implies q.outcome = Removed }   -- 第 11 句，含正在烘的
pred adminNoQuota      { all q: Join | (q.who in Admin and q.who not in holders + bannedPeople and #Queued < maxQueue) implies q.outcome = Joined }   -- 第 11 句
check bothFreeGoesToM1_any      { inv implies bothFreeGoesToM1 }      for 4 but 6 Int, 1 Request, 2 steps
check freeMachineCallsAtOnce_any { inv implies freeMachineCallsAtOnce } for 4 but 6 Int, 1 Request, 2 steps
check dryEndsAtDryTime_any      { (inv and ranges) implies dryEndsAtDryTime }  for 4 but 6 Int, 1 Request, 2 steps
check noShowAtWaitLimit_any     { (inv and ranges) implies noShowAtWaitLimit } for 4 but 6 Int, 1 Request, 2 steps
check holderCannotJoin_any      { inv implies holderCannotJoin }      for 4 but 6 Int, 1 Request, 2 steps
check fullQueueRefuses_any      { inv implies fullQueueRefuses }      for 4 but 6 Int, 1 Request, 2 steps
check quotaRefuses_any          { inv implies quotaRefuses }          for 4 but 6 Int, 1 Request, 2 steps
check bannedRefused_any         { inv implies bannedRefused }         for 4 but 6 Int, 1 Request, 2 steps
check runnerCannotLeave_any     { inv implies runnerCannotLeave }     for 4 but 6 Int, 1 Request, 2 steps
check adminRemovesAnyone_any    { inv implies adminRemovesAnyone }    for 4 but 6 Int, 1 Request, 2 steps
check adminNoQuota_any          { inv implies adminNoQuota }          for 4 but 6 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 要给人看、给驱动用的序列，用 scene 把回答记进 Reply；检查不带它，所以检查的反例里 Reply.given 是乱的，不要看。
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

run Join_Joined          { scene and eventually (some Join and Reply.given = Joined) }          for 4 but 6 Int, 5 Request, 1..3 steps
run Join_AlreadyHolding  { scene and eventually (some Join and Reply.given = AlreadyHolding) }  for 4 but 6 Int, 5 Request, 1..4 steps
run Join_QueueFull       { scene and eventually (some Join and Reply.given = QueueFull) }       for 6 but 6 Int, 5 Request, 7..7 steps   -- 2 台 + 3 个在排 + 第 6 个人
run Join_OverQuota       { scene and eventually (some Join and Reply.given = OverQuota) }       for 4 but 6 Int, 5 Request, 8..8 steps   -- 排、开、过、排、开、过、排
run Join_Banned          { scene and eventually (some Join and Reply.given = Banned) }          for 4 but 6 Int, 5 Request, 6..6 steps   -- 排、过、排、过、排
run Start_Started        { scene and eventually (some Start and Reply.given = Started) }        for 4 but 6 Int, 5 Request, 1..4 steps
run Start_NotYourTurn    { scene and eventually (some Start and Reply.given = NotYourTurn) }    for 4 but 6 Int, 5 Request, 1..4 steps
run Start_WrongMachine   { scene and eventually (some Start and Reply.given = WrongMachine) }   for 4 but 6 Int, 5 Request, 1..4 steps
run Leave_Left           { scene and eventually (some Leave and Reply.given = Left) }           for 4 but 6 Int, 5 Request, 1..4 steps
run Leave_AlreadyDrying  { scene and eventually (some Leave and Reply.given = AlreadyDrying) }  for 4 but 6 Int, 5 Request, 1..4 steps
run Leave_NotHolding     { scene and eventually (some Leave and Reply.given = NotHolding) }     for 4 but 6 Int, 5 Request, 1..4 steps
run Remove_Removed       { scene and eventually (some Remove and Reply.given = Removed) }       for 4 but 6 Int, 5 Request, 1..4 steps
run Remove_NotAdmin      { scene and eventually (some Remove and Reply.given = NotAdmin) }      for 4 but 6 Int, 5 Request, 1..4 steps
run Remove_NotHolding    { scene and eventually (some Remove and Reply.given = NotHolding) }    for 4 but 6 Int, 5 Request, 1..4 steps
run Tick_                { scene and eventually some Tick }                                     for 4 but 6 Int, 5 Request, 1..3 steps

-- 几个要多走几步才看得到的场景
run adminStopsRunning    { scene and eventually (some q: Remove | q.target in runners and Reply.given = Removed) } for 4 but 6 Int, 5 Request, 4..4 steps
run longTickCascade      { scene and eventually (some q: Tick | #(holders - holders') >= 3 and some noShows' & noShows' - noShows) } for 4 but 6 Int, 5 Request, 5..5 steps   -- 一次“过”里接连烘完、爽约好几个
run bothMachinesTie      { scene and eventually (some Tick and some M1.began' and M1.began' = M2.began' and M1.status' = Waiting and M2.status' = Waiting and M1.began != M1.began') } for 4 but 6 Int, 5 Request, 4..6 steps
run quotaLiftsNextDay    { scene and eventually (some q: Join, p: q.who | Reply.given = OverQuota and eventually (some r: Join | r.who = p and Reply.given = Joined)) } for 4 but 6 Int, 5 Request, 10..10 steps
-- 不给骨架时 240 秒没跑完：排、过、排、过（两次爽约）、排（被禁排）、过（到下一天）、排（排上）
run banLiftsNextDay { scene and some x: Person - Admin | Join.who = x and after (Tick.minutes = waitLimit and after (Join.who = x and after (Tick.minutes = waitLimit and after (Join.who = x and Reply.given = Banned and after (some Tick and after (Join.who = x and Reply.given = Joined)))))) } for 4 but 6 Int, 5 Request, 8..8 steps   -- 最后要多一刻原地不动才收得了尾
run adminBeyondQuota     { scene and eventually (some q: Start | q.who in Admin and q.who.runs >= dailyRuns and Reply.given = Started) } for 4 but 6 Int, 5 Request, 9..9 steps   -- 排、开、过 ×2，再排、开

-- 排队的拒绝两条同时成立时答哪个（次序是写模型的人定的，页上看这几条认）
fun joinHolds[q: Join]: set Outcome {
  (q.who in holders => AlreadyHolding else none) + (banned[q.who] => Banned else none)
  + (overQuota[q.who] => OverQuota else none) + (#Queued >= maxQueue => QueueFull else none)
}
pred joinBoth[c: set Outcome] { some q: Join | joinHolds[q] = c }
run AlreadyHolding_OverQuota { scene and eventually joinBoth[AlreadyHolding + OverQuota] } for 4 but 6 Int, 5 Request, 7..7 steps   -- 第二次在烘时再排
run AlreadyHolding_QueueFull { scene and eventually joinBoth[AlreadyHolding + QueueFull] } for 5 but 6 Int, 5 Request, 6..6 steps
-- 被禁排又超次数，非管理员同一天走不到（见 quotaAndBanExclusive）；管理员不算超次数。是一条“绝不发生”。
check Banned_OverQuota_never { inv implies not joinBoth[Banned + OverQuota] } for 4 but 6 Int, 1 Request, 2 steps
-- 下面两条不给骨架时 6 人 5 位 280 秒没跑完；给出请求的骨架（谁在哪一步做什么），由求解器补其余的。
run Banned_QueueFull { scene and some x: Person - Admin | Join.who = x and after (Tick.minutes = waitLimit and after (Join.who = x and after (Tick.minutes = waitLimit and after (some Join and after (some Join and after (some Join and after (some Join and after (some Join and after joinBoth[Banned + QueueFull])))))))) } for 6 but 5 Int, 5 Request, 10..10 steps   -- 排、过、排、过（两次爽约），五个人排满，再排
run OverQuota_QueueFull { scene and some x: Person - Admin | Join.who = x and after (Start.who = x and after (Tick.minutes = dryTime and after (Join.who = x and after (Start.who = x and after (Tick.minutes = dryTime and after (some Join and after (some Join and after (some Join and after (some Join and after (some Join and after joinBoth[OverQuota + QueueFull])))))))))) } for 6 but 5 Int, 5 Request, 12..12 steps   -- 排、开、过 ×2，五个人排满，再排；都在第 0 天
-- 占着位置又被禁排走不到：爽约就被移出队了。这是一条“绝不发生”。
check AlreadyHolding_Banned_never { inv implies not joinBoth[AlreadyHolding + Banned] } for 4 but 6 Int, 1 Request, 2 steps
fun removeHolds[q: Remove]: set Outcome { (q.who not in Admin => NotAdmin else none) + (q.target not in holders => NotHolding else none) }
run Remove_NotAdmin_NotHolding { scene and eventually (some q: Remove | removeHolds[q] = NotAdmin + NotHolding) } for 4 but 6 Int, 5 Request, 1..3 steps
