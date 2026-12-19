-- 会议室预订。照 rules.md 写：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 时间单位是一刻钟（接口.md）；预订的开始、时长按整点（小时）记。
-- 没建模：存文件和重启（第 12 句：只当成“状态不丢”，模型里状态本来就不丢）；同一刻多个请求；人数（第 9 句）不影响规则。
-- 原文没说、写模型的人定的，见 问题.md；模型里用【定】标出。
-- 没查的（E3、E6）：6 位整数，开始+时长 ≤ 7 个整点（时间到 31 刻）；空位用完就不再来“订”；检查只在 ranges 里成立；
--   每天 3 个整点、每周 2 天（真实 24、7）；人 3 个、空位 4 个（两条禁订的配对 run 用 5、6 个）。

-- 能填的常数（接口.md）。真实是 24、7；这里取小的只为跑得动，量的脚本会换掉函数体。
fun hoursPerDay: Int { 3 }
fun daysPerWeek: Int { 2 }
fun maxHours: Int { 2 }          -- 第 2 句
fun perDay: Int { 2 }            -- 第 4 句
fun releaseQuarters: Int { 1 }   -- 第 6 句
fun banCount: Int { 3 }          -- 第 8 句

-- ═════ 1. 名词和状态 ═════
abstract sig Room {}
one sig Big, Small, Phone extends Room {}                -- 第 1 句：就这三间
sig Person {}
sig Admin in Person {}                                   -- 管理员，世界给定，不变

-- 预订是一排备好的空位（S4）：号和内容是静态的，求解器事先挑好；订到时把下一格变成“在用”，要求内容等于这次订的。
sig Slot {
  num: one Int,
  holder: one Person, place: one Room,
  bstart: one Int,                                       -- 开始：第几个整点
  blen: one Int,                                         -- 时长：几个小时
  -- 下面几项由上面几项在 fact world 里算定（S5：区间存成静态集合）
  occ: set Int,                                          -- 占哪几个整点
  t0: one Int,                                           -- 开始的那一刻（刻钟）
  deadline: one Int,                                     -- 到这一刻还没签到就释放
  day: one Int, week: one Int,                           -- 开始在第几天、第几周
  dayHours: set Int,                                     -- 和它同一天的整点（S5：判定里比集合，不做除法）
  weekQuarters: set Int                                  -- 和它同一周的刻
}
var sig Made in Slot {}                                  -- 订到过的（含后来取消、释放的）
var sig Dropped in Slot {}                               -- 被取消的
var sig Present in Slot {}                               -- 签到了的
one sig Clock { var now: one Int }                       -- 现在是第几刻

-- 释放是算出来的（S2）：订着、没取消、没签到、到点了。时间只往前走，释放了就一直是释放的。
fun released: set Slot { { b: Made - Dropped - Present | Clock.now >= b.deadline } }
fun live: set Slot { Made - Dropped - released }         -- 现在算数的预订

fun weekLen: Int { mul[4, mul[hoursPerDay, daysPerWeek]] }   -- 一周多少刻

fact world {
  all b: Slot | b.num >= 1 and b.num <= #Slot
  all disj b, c: Slot | b.num != c.num
  all b: Slot | b.bstart >= 0 and b.blen >= 0 and plus[b.bstart, b.blen] <= 7   -- 【脚手架】6 位整数（到 31），4×(开始+时长) 不越界；没用的空位也要（S4）
  all b: Slot | b.occ = { x: Int | x >= b.bstart and x < plus[b.bstart, b.blen] }
  all b: Slot | b.t0 = mul[4, b.bstart] and b.deadline = plus[b.t0, releaseQuarters]
  all b: Slot | b.day = div[b.bstart, hoursPerDay] and b.week = div[b.bstart, mul[hoursPerDay, daysPerWeek]]
  all b: Slot | b.dayHours = { x: Int | x >= 0 and div[x, hoursPerDay] = b.day }
  all b: Slot | b.weekQuarters = { t: Int | t >= 0 and div[t, weekLen] = b.week }
}

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                              -- 命令里 Request 的个数要 ≥ 种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

fact environment { always {
  lone Request                                                     -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now            -- 【脚手架】别让时间绕回去
  all q: Book | q.start >= -1 and q.hours >= -1 and plus[q.start, q.hours] <= 7   -- 【脚手架】4×(开始+时长) 不越界
  some Book implies some Slot - Made                               -- 【脚手架】空位够写
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, Taken, TooMany, TooLong, Banned, BadBooking, Past,      -- 订
        CancelDone, AlreadyStarted, NoSuchBooking, NotYours,           -- 取消（NoSuchBooking、NotYours 签到也用）
        CheckedIn, AlreadyCheckedIn, TooEarly extends Outcome {}       -- 签到

fun reqOcc[s: Int, h: Int]: set Int { { x: Int | x >= s and x < plus[s, h] } }
pred taken[r: Room, s: Int, h: Int] { some b: live | b.place = r and some b.occ & reqOcc[s, h] }       -- 第 3 句
pred dayFull[p: Person, s: Int] { #{ b: live | b.holder = p and s in b.dayHours } >= perDay }   -- 第 4 句【定】按预订开始那天、只数现在算数的
fun releasesThisWeek[p: Person]: set Slot { { b: released | b.holder = p and Clock.now in b.weekQuarters } }
pred banned[p: Person] { #releasesThisWeek[p] >= banCount }                                          -- 第 8 句【定】按被释放那条预订的开始所在周，和现在同一周
pred over[s: Int, h: Int] { mul[4, plus[s, h]] <= Clock.now }                                       -- 【定】整段都已过去的不能订
fun target[r: Room, s: Int]: set Slot { { b: live | b.place = r and b.bstart = s } }               -- 取消、签到指定的那条

-- 几条拒绝同时成立时先说哪个：原文没说，【定】请求本身不对的先说，再说人被禁，再说房间被占，最后说次数。
fun Book.outcome: one Outcome {
  (this.start < 0 or this.hours < 1) => BadBooking else
  this.hours > maxHours => TooLong else                          -- 第 2 句
  over[this.start, this.hours] => Past else
  banned[this.who] => Banned else                                -- 第 8 句
  taken[this.room, this.start, this.hours] => Taken else         -- 第 3 句
  dayFull[this.who, this.start] => TooMany else Booked           -- 第 4 句
}
fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who != target[this.room, this.start].holder and this.who not in Admin) => NotYours else   -- 第 7 句
  Clock.now >= target[this.room, this.start].t0 => AlreadyStarted else CancelDone                 -- 第 5 句【定】管理员也不能取消已开始的
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else        -- 已释放的也在这里
  this.who != target[this.room, this.start].holder => NotYours else     -- 【定】只能本人签到
  target[this.room, this.start] in Present => AlreadyCheckedIn else
  Clock.now < target[this.room, this.start].t0 => TooEarly else CheckedIn   -- 【定】开始之后才能签到
}

-- ═════ 4. 变化：每个会变的东西一行 ═════
fun okBook: set Book { { q: Book | q.outcome = Booked } }
fun okCancel: set Cancel { { q: Cancel | q.outcome = CancelDone } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn } }
fun nextSlot: set Slot { { b: Slot | b.num = plus[#Made, 1] } }
fun lateBook: set Book { { q: okBook | mul[4, q.start] < Clock.now } }   -- 【定】订的是已经开始的时段（第 6 句释放后接着订），订到就算签到

pred init { no Made and no Dropped and no Present and Clock.now = 0 }
fact step { always {
  Made' = Made + { b: nextSlot | some okBook }
  all q: okBook | nextSlot.holder = q.who and nextSlot.place = q.room and nextSlot.bstart = q.start and nextSlot.blen = q.hours
  Dropped' = Dropped + { b: Slot | some q: okCancel | b in target[q.room, q.start] }
  Present' = Present + { b: Slot | some q: okCheckIn | b in target[q.room, q.start] } + { b: nextSlot | some lateBook }
  Clock.now' = (some Tick => plus[Clock.now, Tick.quarters] else Clock.now)
}}

-- 查看：预订表（房间、开始、时长、谁），现在算数的，过去了的也算
fun table: Room -> Int -> Int -> Person { { r: Room, s: Int, h: Int, p: Person | some b: live | b.place = r and b.bstart = s and b.blen = h and b.holder = p } }

-- ═════ 5. 应该成立的 ═════
-- 按构造成立、不写检查的（K8）：释放了的不再算数、也不能再签到（live 的定义）；空位内容写进去不变（静态）；号各不相同（world）。
pred madeContiguous { all b: Made | b.num <= #Made }
pred droppedPresentMade { Dropped + Present in Made }
pred madeWellFormed { all b: Made | b.blen >= 1 and b.blen <= maxHours and b.bstart >= 0 }        -- 第 2 句
pred noOverlap { all disj b, c: live | b.place = c.place implies no b.occ & c.occ }                -- 第 3 句
pred withinDayLimit { all b: live | #{ c: live | c.holder = b.holder and c.day = b.day } <= perDay }   -- 第 4 句
pred presentStarted { all b: Present | b.t0 <= Clock.now }
pred droppedNotPresent { no Dropped & Present }                                                    -- 签到了的就开始了，不能取消
pred clockNonNeg { Clock.now >= 0 }

-- 检查的取值范围（E6）：只进前提
pred ranges {
  Clock.now <= 28
  all q: Book | q.start <= 7 and q.hours <= 7
  all q: Cancel | q.start >= -1 and q.start <= 7
  all q: CheckIn | q.start >= -1 and q.start <= 7
}

pred inv { madeContiguous and droppedPresentMade and madeWellFormed and noOverlap and withinDayLimit
           and presentStarted and droppedNotPresent and clockNonNeg }
check madeContiguous_init     { init implies madeContiguous }                         for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check madeContiguous_step     { (inv and ranges) implies after madeContiguous }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check droppedPresentMade_init { init implies droppedPresentMade }                     for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check droppedPresentMade_step { (inv and ranges) implies after droppedPresentMade }   for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check madeWellFormed_init     { init implies madeWellFormed }                         for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check madeWellFormed_step     { (inv and ranges) implies after madeWellFormed }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check noOverlap_init          { init implies noOverlap }                              for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check noOverlap_step          { (inv and ranges) implies after noOverlap }            for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check withinDayLimit_init     { init implies withinDayLimit }                         for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check withinDayLimit_step     { (inv and ranges) implies after withinDayLimit }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check presentStarted_init     { init implies presentStarted }                         for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check presentStarted_step     { (inv and ranges) implies after presentStarted }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check droppedNotPresent_init  { init implies droppedNotPresent }                      for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check droppedNotPresent_step  { (inv and ranges) implies after droppedNotPresent }    for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check clockNonNeg_init        { init implies clockNonNeg }                            for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check clockNonNeg_step        { (inv and ranges) implies after clockNonNeg }          for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：自己数，不借 step 里的函数 ═════
pred unchanged { Made' = Made and Dropped' = Dropped and Present' = Present and Clock.now' = Clock.now }
pred bookedEffect { all q: Book | q.outcome = Booked implies (
    (one b: Made' - Made | b.holder = q.who and b.place = q.room and b.bstart = q.start and b.blen = q.hours)
    and #Made' = plus[#Made, 1] and Made in Made'
    and Dropped' = Dropped and Clock.now' = Clock.now
    and (mul[4, q.start] < Clock.now => Present' = Present + (Made' - Made) else Present' = Present)
    and (some b: Made' - Made | b in live')) }                                  -- 订到的下一刻就在预订表里
pred cancelledEffect { all q: Cancel | q.outcome = CancelDone implies (
    (one b: Dropped' - Dropped | b.place = q.room and b.bstart = q.start)
    and #Dropped' = plus[#Dropped, 1] and Dropped in Dropped'
    and Made' = Made and Present' = Present and Clock.now' = Clock.now
    and no { b: live' | b.place = q.room and b.bstart = q.start }) }
pred checkedInEffect { all q: CheckIn | q.outcome = CheckedIn implies (
    (one b: Present' - Present | b.place = q.room and b.bstart = q.start and b.holder = q.who)
    and #Present' = plus[#Present, 1] and Present in Present'
    and Made' = Made and Dropped' = Dropped and Clock.now' = Clock.now) }
pred tickedEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters] and Made' = Made and Dropped' = Dropped and Present' = Present }
pred refusedLeavesNoTrace { (some q: Book | q.outcome != Booked) or (some q: Cancel | q.outcome != CancelDone)
                            or (some q: CheckIn | q.outcome != CheckedIn) implies unchanged }
pred idleChangesNothing { no Request implies unchanged }
check bookedEffect_any         { (inv and ranges) implies bookedEffect }         for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check cancelledEffect_any      { (inv and ranges) implies cancelledEffect }      for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check checkedInEffect_any      { (inv and ranges) implies checkedInEffect }      for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check tickedEffect_any         { (inv and ranges) implies tickedEffect }         for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check refusedLeavesNoTrace_any { (inv and ranges) implies refusedLeavesNoTrace } for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check idleChangesNothing_any   { (inv and ranges) implies idleChangesNothing }   for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的先后和边界再说一遍（K7） ═════
-- 第 2 句：正好 maxHours 不算超时长，多一小时就算
pred maxHoursBoundary { all q: Book | q.hours = maxHours implies q.outcome != TooLong
                        all q: Book | q.hours > maxHours implies q.outcome != Booked }
-- 第 4 句：当天已有 perDay 次的人，这一天订不到
pred dayLimitBoundary { all q: Book | #{ b: live | b.holder = q.who and b.day = div[q.start, hoursPerDay] } = perDay implies q.outcome != Booked }
-- 第 5 句：开始那一刻起就不能取消；开始前本人能取消（没别的毛病时）
pred cancelBeforeStart { all q: Cancel | all b: live | (b.place = q.room and b.bstart = q.start) implies
                           ((Clock.now >= b.t0 implies q.outcome != CancelDone)
                            and ((Clock.now < b.t0 and q.who = b.holder) implies q.outcome = CancelDone)) }
-- 第 7 句：管理员能取消任何人还没开始的预订
pred adminCancelsAny { all q: Cancel | all b: live | (b.place = q.room and b.bstart = q.start and q.who in Admin and Clock.now < b.t0) implies q.outcome = CancelDone }
-- 第 6 句：开始后过 releaseQuarters 刻还没签到，就让出来：正好到那一刻，同一房间同一整点能订（没别的毛病时）；没到那一刻订不到
pred releasedAtTheQuarter { all q: Book | all b: Made - Dropped - Present |
    (b.place = q.room and q.start = b.bstart and q.hours = 1 and q.who != b.holder
     and no { c: Made - Dropped - b | c.place = q.room and q.start in c.occ }) implies
      ((Clock.now = b.deadline implies q.outcome != Taken)
       and (Clock.now >= b.t0 and Clock.now < b.deadline implies q.outcome != Booked)) }
-- 第 8 句：本周正好被释放 banCount 次就订不到
pred banAtCount { all q: Book | #{ b: Made - Dropped - Present | Clock.now >= b.deadline and b.holder = q.who and b.week = div[Clock.now, weekLen] } = banCount implies q.outcome != Booked }
-- 第 3 句：订到的时段在同一房间没有别的算数的预订
pred bookedIsFree { all q: Book | q.outcome = Booked implies no { b: live | b.place = q.room and some b.occ & { x: Int | x >= q.start and x < plus[q.start, q.hours] } } }
check maxHoursBoundary_any     { (inv and ranges) implies maxHoursBoundary }     for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check dayLimitBoundary_any     { (inv and ranges) implies dayLimitBoundary }     for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check cancelBeforeStart_any    { (inv and ranges) implies cancelBeforeStart }    for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check adminCancelsAny_any      { (inv and ranges) implies adminCancelsAny }      for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check releasedAtTheQuarter_any { (inv and ranges) implies releasedAtTheQuarter } for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check banAtCount_any           { (inv and ranges) implies banAtCount }           for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check bookedIsFree_any         { (inv and ranges) implies bookedIsFree }         for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
one sig Reply { var given: lone Outcome }
fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
pred scene { init and always Reply.given = answer }

run Book_Booked            { scene and eventually (some Book and Reply.given = Booked) }            for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Book_Taken             { scene and eventually (some Book and Reply.given = Taken) }             for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Book_TooMany           { scene and eventually (some Book and Reply.given = TooMany) }           for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Book_TooLong           { scene and eventually (some Book and Reply.given = TooLong) }           for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Book_Banned            { scene and eventually (some Book and Reply.given = Banned) }            for 4 but 3 Person, 6 Int, 4 Request, 1..9 steps  -- 订、过、订、过、订、过、再订：8 步
run Book_BadBooking        { scene and eventually (some Book and Reply.given = BadBooking) }        for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Book_Past              { scene and eventually (some Book and Reply.given = Past) }              for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Cancel_CancelDone      { scene and eventually (some Cancel and Reply.given = CancelDone) }      for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Cancel_AlreadyStarted  { scene and eventually (some Cancel and Reply.given = AlreadyStarted) }  for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Cancel_NoSuchBooking   { scene and eventually (some Cancel and Reply.given = NoSuchBooking) }   for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Cancel_NotYours        { scene and eventually (some Cancel and Reply.given = NotYours) }        for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run CheckIn_CheckedIn      { scene and eventually (some CheckIn and Reply.given = CheckedIn) }      for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run CheckIn_NoSuchBooking  { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) }  for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run CheckIn_NotYours       { scene and eventually (some CheckIn and Reply.given = NotYours) }       for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 4 but 3 Person, 6 Int, 4 Request, 1..5 steps
run CheckIn_TooEarly       { scene and eventually (some CheckIn and Reply.given = TooEarly) }       for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Tick_                  { scene and eventually some Tick }                                       for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
-- 人说过的几件事各走一遍
run adminCancelsOthers     { scene and eventually (some q: Cancel | q.who in Admin and Reply.given = CancelDone and q.who not in Made.holder) } for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run releasedThenRebooked   { scene and eventually (some q: Book | Reply.given = Booked and some b: released | b.place = q.room and b.bstart = q.start and b.holder != q.who) } for 4 but 3 Person, 6 Int, 4 Request, 1..5 steps

-- 订的拒绝两条同时成立时答哪个（原文只举了例子，没定先后；这里钉住，由人来认）
fun bookHolds[q: Book]: set Outcome {
  (q.hours > maxHours => TooLong else none) + (over[q.start, q.hours] => Past else none)
  + (banned[q.who] => Banned else none) + (taken[q.room, q.start, q.hours] => Taken else none)
  + (dayFull[q.who, q.start] => TooMany else none)
}
pred bookBoth[c: set Outcome] { some q: Book | q.start >= 0 and q.hours >= 1 and bookHolds[q] = c and Reply.given = q.outcome }
run TooLong_Past     { scene and eventually bookBoth[TooLong + Past] }     for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run TooLong_Taken    { scene and eventually bookBoth[TooLong + Taken] }    for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run TooLong_TooMany  { scene and eventually bookBoth[TooLong + TooMany] }  for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Past_Taken       { scene and eventually bookBoth[Past + Taken] }       for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Past_TooMany     { scene and eventually bookBoth[Past + TooMany] }     for 4 but 3 Person, 6 Int, 4 Request, 1..5 steps
run Taken_TooMany    { scene and eventually bookBoth[Taken + TooMany] }    for 4 but 3 Person, 6 Int, 4 Request, 1..4 steps
run Banned_Taken     { scene and eventually bookBoth[Banned + Taken] }     for 4 but 3 Person, 6 Int, 4 Request, 5 Slot, 6..6 steps  -- 订三次、再订一次占住、过、再订，正好 6 刻（从 1 步起逐个试太慢）
run Banned_TooMany   { scene and eventually bookBoth[Banned + TooMany] }   for 4 but 3 Person, 6 Int, 4 Request, 6 Slot, 7..7 steps  -- 三条被释放、当天两条算数的、再订一条要一个空位：6 个空位；订五次、过、再订，正好 7 刻（从 1 步起逐个试太慢）
