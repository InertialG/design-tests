-- 会议室预订。照 rules.md 写：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 讨论原文 讨论.md（holo 说的 12 句），对外接口照 接口.md。
-- 没建模：重启和存文件（第 12 句：模型里状态本来就一直在，没有“丢”这件事）；同一刻多个请求；人数（第 9 句只影响规模）。
-- 时间：Clock.now 是从 0 开始的刻钟数；预订的开始、时长按整点（小时）记，第 h 个整点是第 4h 刻。
-- 比较“刻”和“整点”一律用 div[now, 4]（向下取整），不把整点乘 4：乘法会出界绕回（性质 3）。
-- 写法上的取舍（为了求解器跑得动，见 问题.md 末尾）：
--   第一版把预订写成 Room -> Int -> Person（按开始的整点索引），一条 2 步检查 5 位整数要 60 秒以上。
--   第二版改成 S4 的空位、内容是开始和时长两个整数，判“重叠”要对两个整数量词，6 位整数时一条 2 步检查 100 秒没完。
--   现在：一条预订占的是“哪几个整点”这个集合（occupies），重叠就是集合有交；开始、时长从它算出来（S2）。

-- 能填的常数。每天整点数、每周天数在文件里填的是小的，只为求解器跑得动（【脚手架】，真实值见注释）。
fun hoursPerDay: Int { 3 }      -- 真实 24
fun daysPerWeek: Int { 2 }      -- 真实 7
fun maxHours: Int { 2 }         -- 第 2 句：一次最多两个小时
fun perDay: Int { 2 }           -- 第 4 句：同一天最多订两次
fun releaseQuarters: Int { 1 }  -- 第 6 句：开始后过一刻钟没签到就释放
fun banCount: Int { 3 }         -- 第 8 句：被释放过三次，这一周不能再订

-- ═════ 1. 名词和状态 ═════
sig Person {}
sig Admin in Person {}                       -- 管理员：世界给定，不变
abstract sig Room {}
one sig Big, Small, Phone extends Room {}    -- 第 1 句：就这三间，写死
-- 预订是一排有号的空位（号是静态的，见 world）；订到一次就用掉下一个空位，内容是订到那一刻填上的、之后不变。
-- 取消、释放的不删，只是记进 Cancelled / Released：被释放过几次要数它们（S2：次数算出来，不存）。
-- 主人、房间各“最多一个”，占的整点连着、不超过两个，都由第 5 段的规则查（S3）。
sig Booking { num: one Int, owner: one Person, place: one Room, bstart: one Int, blen: one Int, occ: set Int }   -- 【V1b】occ 静态，由 world 定成 bstart 起 blen 个整点   -- 【V1】内容是静态的：求解器事先给每个空位挑好，用掉时要和请求一致
var sig Used in Booking {}                   -- 用过的空位（订到过）
var sig Cancelled in Used {}                 -- 被取消了（本人或管理员）
var sig Released in Used {}                  -- 被自动释放了（第 6 句）
var sig CheckedIn in Used {}                 -- 签到了
one sig Clock { var now: one Int }           -- 刻钟

fact world {
  all b: Booking | b.num >= 1 and b.num <= #Booking               -- 空位的号正好是 1..#Booking，各一个
  all disj b, c: Booking | b.num != c.num
  all b: Booking | b.occ = { x: Int | x >= b.bstart and x < plus[b.bstart, b.blen] }
  all b: Booking | plus[b.bstart, b.blen] > b.bstart                -- 【脚手架】空位的时段不越界（内容是静态的，没用过的空位也一样）
}

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                  -- 命令里 Request 的个数要 ≥ 种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

fact environment { always {
  lone Request                                                     -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now            -- 【脚手架】别让时间绕回去
  all q: Book | plus[q.start, maxHours] > q.start                  -- 【脚手架】开始的整点加上最长时长不出界
  some Book implies some Booking - Used                            -- 【脚手架】空位够写
}}


-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, Taken, TooMany, TooLong, Banned, BadTime,           -- 订
        Cancelled_, AlreadyStarted,                                 -- 取消（Cancelled 已是状态名）
        CheckedIn_, TooEarly, AlreadyCheckedIn,                     -- 签到
        NoSuchBooking, NotYours extends Outcome {}                  -- 取消和签到共用

fun Live: set Booking { Used - Cancelled - Released }              -- 现在算数的预订（已经过去的也算）
fun hourNow: Int { div[Clock.now, 4] }                             -- 现在落在第几个整点里
fun dayOf[h: Int]: Int { div[h, hoursPerDay] }                     -- 第 h 个整点在第几天（h ≥ 0）
fun weekOfHour[h: Int]: Int { div[div[h, hoursPerDay], daysPerWeek] }
fun weekOfQuarter[t: Int]: Int { weekOfHour[div[t, 4]] }
pred started[s: Int] { s <= hourNow }                              -- 4s ≤ now：正好到点就算开始了
-- 4s + 释放刻数 ≤ t：正好过了一刻钟那一刻就放出来
pred deadlinePassed[s: Int, t: Int] { minus[t, releaseQuarters] >= 0 and s <= div[minus[t, releaseQuarters], 4] }
fun span[s: Int, h: Int]: set Int { { x: Int | x >= s and x < plus[s, h] } }   -- 从第 s 个整点起 h 个小时占的整点
fun beginOf[b: Booking]: set Int { b.bstart }
fun lengthOf[b: Booking]: Int { b.blen }

fun strikes[p: Person]: Int {                                      -- 这一周被自动释放过几次（第 8 句）
  #{ b: Released | p = b.owner and weekOfHour[b.bstart] = weekOfQuarter[Clock.now] }
}
pred banned[p: Person] { strikes[p] >= banCount }
pred badTime[q: Book] {                                            -- 原文没说的几种，都归“其他拒绝”
  q.hours < 1 or q.start < 0
  or dayOf[q.start] != dayOf[plus[q.start, minus[q.hours, 1]]]     -- 跨天
  or plus[q.start, q.hours] <= hourNow                             -- 整段都已经过去了（开始了但没结束的可以订：第 6 句放出来的要能接着订）
}
pred taken[q: Book] {                                              -- 第 3 句：同一间、时段有重叠就算占了
  some b: Live | q.room = b.place and some b.occ & span[q.start, q.hours]
}
fun dayCount[p: Person, d: Int]: Int {                             -- 这人在第 d 天的、现在算数的预订
  #{ b: Live | p = b.owner and dayOf[b.bstart] = d }
}
pred full[q: Book] { dayCount[q.who, dayOf[q.start]] >= perDay }   -- 第 4 句

-- 几条同时成立时先说哪个：原文一处也没说，次序是写模型的人定的（被禁订最先，因为它和这次订什么无关）
fun Book.outcome: one Outcome {
  banned[this.who] => Banned else
  this.hours > maxHours => TooLong else
  badTime[this] => BadTime else
  taken[this] => Taken else
  full[this] => TooMany else Booked                                -- 第 11 句：订了就是订了，没有审批
}
fun target[r: Room, s: Int]: set Booking { { b: Live | r = b.place and s = b.bstart } }   -- 取消、签到指的那一条
fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who not in target[this.room, this.start].owner and this.who not in Admin) => NotYours else   -- 第 7 句
  started[this.start] => AlreadyStarted else Cancelled_            -- 第 5 句；管理员也一样
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  this.who not in target[this.room, this.start].owner => NotYours else   -- 只有订的人自己能签到
  not started[this.start] => TooEarly else                         -- 从开始那一刻起才能签
  some target[this.room, this.start] & CheckedIn => AlreadyCheckedIn else CheckedIn_
}

fun answer: set Outcome {                                          -- 这一刻的回答（过没有回答）
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
-- 查看：预订表（房间、开始、时长、谁）；已经过去的也算
fun table: Room -> Int -> Int -> Person {
  { r: Room, s: Int, l: Int, p: Person | some b: Live | r = b.place and s = b.bstart and l = b.blen and p = b.owner }
}

-- ═════ 4. 变化：每个会变的东西一行，下一刻 = 这一刻 + 进来的 − 出去的 ═════
fun okBook:    set Book    { { q: Book    | q.outcome = Booked } }
fun okCancel:  set Cancel  { { q: Cancel  | q.outcome = Cancelled_ } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn_ } }

fun nextNow: Int { some Tick => plus[Clock.now, Tick.quarters] else Clock.now }
fun newSlot: set Booking { { b: Booking | some okBook and b.num = plus[#Used, 1] } }
fun dropped: set Booking {                                         -- 这一步被自动释放的（第 6 句）：时间走过了期限还没签到
  { b: Live - CheckedIn | some Tick and (some s: beginOf[b] | deadlinePassed[s, nextNow]) }
}

pred init { no Used and no Cancelled and no Released and no CheckedIn
            and Clock.now = 0 }
fact step { always {
  Used'      = Used + newSlot
  all q: okBook | newSlot.owner = q.who and newSlot.place = q.room and newSlot.bstart = q.start and newSlot.blen = q.hours   -- 【V1】用掉的空位内容就是这次请求
  Cancelled' = Cancelled + { b: Booking | some q: okCancel | b in target[q.room, q.start] }
  Released'  = Released + dropped
  CheckedIn' = CheckedIn + { b: Booking | some q: okCheckIn | b in target[q.room, q.start] }
  Clock.now' = nextNow
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
pred nowNonNeg        { Clock.now >= 0 }
pred usedContiguous   { all b: Used | b.num <= #Used }                                    -- 用过的空位连着排
pred emptySlotsBlank  { }   -- 【V1】按构造成立
pred oneContentEach   { }   -- 【V1】按构造成立
pred hoursContiguous  { }   -- 【V1】按构造成立
pred lengthsInRange   { all b: Used | lengthOf[b] <= maxHours }                          -- 第 2 句
pred inOneDay         { all b: Used | b.bstart >= 0 and b.blen >= 1 and dayOf[b.bstart] = dayOf[plus[b.bstart, minus[b.blen, 1]]] }   -- 不跨天
pred noOverlap        { all disj b, c: Live | b.place = c.place implies no b.occ & c.occ }   -- 第 3 句
pred checkedHaveStarted { all b: CheckedIn, s: beginOf[b] | started[s] }
pred goneNotBoth      { no Cancelled & Released and no Released & CheckedIn }             -- 签到过的不会被释放
pred withinPerDay     { all b: Live | dayCount[b.owner, dayOf[b.bstart]] <= perDay }   -- 第 4 句


-- 【V4】取值范围只进检查的前提，不进 fact：检查被剪小，run 不受限制。检查只在这个范围里成立，算进“没查的”。
pred ranges {
  Clock.now >= 0 and Clock.now <= 28
  all b: Booking | b.bstart >= 0 and b.bstart <= 7 and b.blen >= 1 and b.blen <= 3
  all q: Book | q.start >= 0 and q.start <= 7 and q.hours >= 0 and q.hours <= 3
  all q: Cancel | q.start >= 0 and q.start <= 7
  all q: CheckIn | q.start >= 0 and q.start <= 7
  all q: Tick | q.quarters <= 4
}
pred inv { nowNonNeg and usedContiguous and emptySlotsBlank and oneContentEach and hoursContiguous and lengthsInRange
           and inOneDay and noOverlap and checkedHaveStarted and goneNotBoth and withinPerDay }
-- 归纳：开头成立（1 步）；全部规则成立的任意一刻走一步还成立（2 步）。
check nowNonNeg_init          { init implies nowNonNeg }                for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check nowNonNeg_step          { (inv and ranges) implies after nowNonNeg }           for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check usedContiguous_init     { init implies usedContiguous }           for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check usedContiguous_step     { (inv and ranges) implies after usedContiguous }      for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check emptySlotsBlank_init    { init implies emptySlotsBlank }          for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check emptySlotsBlank_step    { (inv and ranges) implies after emptySlotsBlank }     for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check oneContentEach_init     { init implies oneContentEach }           for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check oneContentEach_step     { (inv and ranges) implies after oneContentEach }      for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check hoursContiguous_init    { init implies hoursContiguous }          for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check hoursContiguous_step    { (inv and ranges) implies after hoursContiguous }     for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check lengthsInRange_init     { init implies lengthsInRange }           for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check lengthsInRange_step     { (inv and ranges) implies after lengthsInRange }      for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check inOneDay_init           { init implies inOneDay }                 for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check inOneDay_step           { (inv and ranges) implies after inOneDay }            for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check noOverlap_init          { init implies noOverlap }                for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check noOverlap_step          { (inv and ranges) implies after noOverlap }           for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check checkedHaveStarted_init { init implies checkedHaveStarted }       for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check checkedHaveStarted_step { (inv and ranges) implies after checkedHaveStarted }  for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check goneNotBoth_init        { init implies goneNotBoth }              for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check goneNotBoth_step        { (inv and ranges) implies after goneNotBoth }         for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check withinPerDay_init       { init implies withinPerDay }             for 4 but 3 Person, 5 Booking, 6 Int, 1 steps
check withinPerDay_step       { (inv and ranges) implies after withinPerDay }        for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps

-- 提到请求的规则（不归纳，2 步）
pred bannedCannotBook { all q: Book | banned[q.who] implies q.outcome != Booked }       -- 第 8 句
pred startedCannotBeCancelled { all q: Cancel | started[q.start] implies q.outcome != Cancelled_ }   -- 第 5 句
pred onlyOwnerOrAdminCancels { all q: Cancel | q.outcome = Cancelled_ implies q.who in target[q.room, q.start].owner + Admin }   -- 第 7 句
pred oneTargetEach { all r: Room, s: Int | lone target[r, s] }     -- 房间加开始的整点正好指一条（第 3 句的推论）
check bannedCannotBook_any         { (inv and ranges) implies bannedCannotBook }         for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check startedCannotBeCancelled_any { (inv and ranges) implies startedCannotBeCancelled } for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check onlyOwnerOrAdminCancels_any  { (inv and ranges) implies onlyOwnerOrAdminCancels }  for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check oneTargetEach_any            { (inv and ranges) implies oneTargetEach }            for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，说它改了什么、别的都没动 ═════
pred contentSame { }   -- 【V1】内容是静态的
pred unchanged   { Used' = Used and contentSame and Cancelled' = Cancelled and Released' = Released
                   and CheckedIn' = CheckedIn and Clock.now' = Clock.now }
pred bookedEffect { all q: okBook | #Used' = plus[#Used, 1]
  and (one b: Used' - Used | b.owner = q.who and b.place = q.room and b.bstart = q.start and b.blen = q.hours)
  and Cancelled' = Cancelled and Released' = Released and CheckedIn' = CheckedIn and Clock.now' = Clock.now }
pred cancelledEffect { all q: okCancel |
  (one b: Cancelled' - Cancelled | q.room = b.place and q.start = b.bstart)
  and (no b: Used - Cancelled' - Released' | q.room = b.place and q.start = b.bstart)   -- 这一条不再算数
  and Used' = Used and contentSame and Released' = Released and CheckedIn' = CheckedIn and Clock.now' = Clock.now }
pred checkedInEffect { all q: okCheckIn |
  (one b: CheckedIn' - CheckedIn | q.room = b.place and q.start = b.bstart and q.who = b.owner)
  and Used' = Used and contentSame and Cancelled' = Cancelled and Released' = Released and Clock.now' = Clock.now }
pred tickEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters]
  and Used' = Used and contentSame and Cancelled' = Cancelled and CheckedIn' = CheckedIn
  and (all b: Live | b in Released' iff (b not in CheckedIn and (some s: beginOf[b] | deadlinePassed[s, Clock.now'])))
  and Released in Released'
  and (all b: Live' - CheckedIn, s: beginOf[b] | not deadlinePassed[s, Clock.now']) }      -- 走完以后没有过了期限还没签到的
fun refusals: set Outcome { Taken + TooMany + TooLong + Banned + BadTime + AlreadyStarted + TooEarly + AlreadyCheckedIn + NoSuchBooking + NotYours }
pred refusedChangesNothing { some answer & refusals implies unchanged }
check bookedEffect_any          { (inv and ranges) implies bookedEffect }          for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check cancelledEffect_any       { (inv and ranges) implies cancelledEffect }       for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check checkedInEffect_any       { (inv and ranges) implies checkedInEffect }       for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check tickEffect_any            { (inv and ranges) implies tickEffect }            for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check refusedChangesNothing_any { (inv and ranges) implies refusedChangesNothing } for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的边界再说一遍（K7）。这里用乘法写“第 4s 刻”，和判定里的 div 是两种说法 ═════
pred noWrap[s: Int] { div[mul[s, 4], 4] = s }                      -- 【脚手架】乘 4 不出界（只用在这一段）
-- 第 5 句：正好开始那一刻已经不能取消；前一刻本人还能
pred cancelAtStartRefused { all q: Cancel | (some target[q.room, q.start] and noWrap[q.start] and Clock.now = mul[q.start, 4]) implies q.outcome in AlreadyStarted + NotYours }
pred cancelJustBeforeOk { all q: Cancel | (q.who in target[q.room, q.start].owner and noWrap[q.start] and plus[Clock.now, 1] = mul[q.start, 4]) implies q.outcome = Cancelled_ }
-- 第 6 句：正好过了一刻钟那一刻没签到的就放出来；差一刻还在
pred releasedAtTheQuarter { all q: Tick, b: Live - CheckedIn, s: beginOf[b] |
  (noWrap[s] and plus[Clock.now, q.quarters] = plus[mul[s, 4], releaseQuarters]) implies b in Released' }
pred keptJustBefore { all q: Tick, b: Live, s: beginOf[b] |
  (noWrap[s] and plus[plus[Clock.now, q.quarters], 1] = plus[mul[s, 4], releaseQuarters]) implies b not in Released' }
-- 第 2 句：两个小时可以，三个小时不行
pred twoHoursNotTooLong { all q: Book | q.hours = maxHours implies q.outcome != TooLong }
pred overTwoHoursRefused { all q: Book | q.hours > maxHours implies q.outcome != Booked }
-- 第 4 句：同一天已有两次，第三次订不到；只有一次，不是“超次数”
pred thirdOfDayRefused { all q: Book | dayCount[q.who, dayOf[q.start]] = perDay implies q.outcome != Booked }
pred secondOfDayNotTooMany { all q: Book | dayCount[q.who, dayOf[q.start]] = minus[perDay, 1] implies q.outcome != TooMany }
-- 第 8 句：两次还能订（不是“被禁订”）；第三次以后订不了由 bannedCannotBook 查
pred twoStrikesNotBanned { all q: Book | strikes[q.who] = minus[banCount, 1] implies q.outcome != Banned }
check cancelAtStartRefused_any  { (inv and ranges) implies cancelAtStartRefused }  for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check cancelJustBeforeOk_any    { (inv and ranges) implies cancelJustBeforeOk }    for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check releasedAtTheQuarter_any  { (inv and ranges) implies releasedAtTheQuarter }  for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check keptJustBefore_any        { (inv and ranges) implies keptJustBefore }        for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check twoHoursNotTooLong_any    { (inv and ranges) implies twoHoursNotTooLong }    for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check overTwoHoursRefused_any   { (inv and ranges) implies overTwoHoursRefused }   for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check thirdOfDayRefused_any     { (inv and ranges) implies thirdOfDayRefused }     for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check secondOfDayNotTooMany_any { (inv and ranges) implies secondOfDayNotTooMany } for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
check twoStrikesNotBanned_any   { (inv and ranges) implies twoStrikesNotBanned }   for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps

-- 按构造成立、不写检查的（K8）：
--   每种请求只有它 outcome 里列的那几种回答；过没有回答；
--   预订表里每条正好是一条现在算数的预订（table 就是这样定义的）；
--   被释放的次数按“现在这一周”数，所以禁订在同一周里一直有效、换周自动解除（strikes 就是这样定义的）；
--   取消、释放过的不再回来（Cancelled、Released 那两行只加不减）。

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 检查不带 scene，所以检查的反例里 Reply.given 是乱的，不要看。
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

run Book_Booked        { scene and eventually (some Book and Reply.given = Booked) }        for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Book_Taken         { scene and eventually (some Book and Reply.given = Taken) }         for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Book_TooMany       { scene and eventually (some Book and Reply.given = TooMany) }       for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps   -- 订两次再订第三次：3 步
run Book_TooLong       { scene and eventually (some Book and Reply.given = TooLong) }       for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Book_Banned        { scene and eventually (some Book and Reply.given = Banned) }        for 4 but 3 Person, 5 Booking, 6 Int, 1..7 steps   -- 订三次、过一次放出来三条、再订：5 步
run Book_BadTime       { scene and eventually (some Book and Reply.given = BadTime) }       for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Cancel_Cancelled   { scene and eventually (some Cancel and Reply.given = Cancelled_) }  for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Cancel_AlreadyStarted { scene and eventually (some Cancel and Reply.given = AlreadyStarted) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run Cancel_NoSuchBooking  { scene and eventually (some Cancel and Reply.given = NoSuchBooking) }  for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Cancel_NotYours    { scene and eventually (some Cancel and Reply.given = NotYours) }    for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Cancel_ByAdmin     { scene and eventually (some q: Cancel | q.outcome = Cancelled_ and q.who not in target[q.room, q.start].owner) } for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps   -- 第 7 句
run CheckIn_CheckedIn  { scene and eventually (some CheckIn and Reply.given = CheckedIn_) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run CheckIn_TooEarly   { scene and eventually (some CheckIn and Reply.given = TooEarly) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run CheckIn_NoSuchBooking { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) } for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run CheckIn_NotYours   { scene and eventually (some CheckIn and Reply.given = NotYours) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run Tick_              { scene and eventually some Tick }                                  for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
-- 第 6 句走通：订了没来，过了一刻钟放出来，别人接着订到同一个时段
run releasedThenRebooked { scene and eventually (some q: Book | q.outcome = Booked
      and (some b: Released | q.room in b.place and q.start in beginOf[b] and q.who not in b.owner)) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
-- 换了一周禁订解除
run banLiftsNextWeek   { scene and eventually (some q: Book | q.outcome = Booked and once banned[q.who]) } for 4 but 3 Person, 5 Booking, 6 Int, 1..8 steps

-- 两条拒绝同时成立时答哪个（次序是写模型的人定的，由人来认）
fun bookHolds[q: Book]: set Outcome {
  (banned[q.who] => Banned else none) + (q.hours > maxHours => TooLong else none)
  + (badTime[q] => BadTime else none) + (taken[q] => Taken else none) + (full[q] => TooMany else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
run Banned_TooLong  { scene and eventually (bookBoth[Banned + TooLong] and Reply.given = Banned) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..7 steps
run Banned_BadTime  { scene and eventually (bookBoth[Banned + BadTime] and Reply.given = Banned) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..7 steps
run Banned_Taken    { scene and eventually (bookBoth[Banned + Taken] and Reply.given = Banned) }     for 4 but 3 Person, 5 Booking, 6 Int, 1..8 steps
run Banned_TooMany  { scene and eventually (bookBoth[Banned + TooMany] and Reply.given = Banned) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..9 steps
run TooLong_BadTime { scene and eventually (bookBoth[TooLong + BadTime] and Reply.given = TooLong) } for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run TooLong_Taken   { scene and eventually (bookBoth[TooLong + Taken] and Reply.given = TooLong) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run TooLong_TooMany { scene and eventually (bookBoth[TooLong + TooMany] and Reply.given = TooLong) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run BadTime_Taken   { scene and eventually (bookBoth[BadTime + Taken] and Reply.given = BadTime) }   for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run BadTime_TooMany { scene and eventually (bookBoth[BadTime + TooMany] and Reply.given = BadTime) } for 4 but 3 Person, 5 Booking, 6 Int, 1..6 steps
run Taken_TooMany   { scene and eventually (bookBoth[Taken + TooMany] and Reply.given = Taken) }     for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run Cancel_NotYours_AlreadyStarted { scene and eventually (some q: Cancel | some target[q.room, q.start] and q.who not in target[q.room, q.start].owner + Admin and started[q.start] and Reply.given = NotYours) } for 4 but 3 Person, 5 Booking, 6 Int, 1..5 steps
run CheckIn_NotYours_TooEarly { scene and eventually (some q: CheckIn | some target[q.room, q.start] and q.who not in target[q.room, q.start].owner and not started[q.start] and Reply.given = NotYours) } for 4 but 3 Person, 5 Booking, 6 Int, 1..4 steps
run CheckIn_NotYours_AlreadyCheckedIn { scene and eventually (some q: CheckIn | some target[q.room, q.start] & CheckedIn and q.who not in target[q.room, q.start].owner and Reply.given = NotYours) } for 4 but 3 Person, 5 Booking, 6 Int, 1..6 steps
-- 签到太早又已签到：走不到（签到过的一定已经开始，时间不倒退）。用合法状态证明
check TooEarly_AlreadyCheckedIn_never { (inv and ranges) implies no q: CheckIn | some target[q.room, q.start] & CheckedIn and not started[q.start] } for 4 but 3 Person, 5 Booking, 6 Int, 1 Request, 2 steps
