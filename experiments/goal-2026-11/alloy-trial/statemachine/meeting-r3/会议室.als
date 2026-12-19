-- 会议室预订。照 rules.md 写：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存；释放也是算出来的。
-- 时间单位是一刻钟（Clock.now），整点 h 是 4h；预订的开始、时长按整点、小时。
-- 没建模：第 9 句（人数，只影响命令里的个数）；第 11 句（无审批，订到就算，模型里本来就没有审批）；
--         第 12 句（存一个文件、重启不丢）；同一刻多个请求。
-- 没查的（【脚手架】和范围）：每天整点数、每周天数填的是小数（4、2，真实 24、7）；检查用 6 位整数（时间只到第一周的 31 刻）；
--         「下一周解禁」（第 8 句的边界）没走到：run Banned_then_next_week { scene and some p: Person | eventually (some q: Book | q.who = p and Reply.given = Booked and #{ b: released | b.owner = p } >= banAfter) and always (all q: Book | q.hours = 1) } for 4 but 2 Person, 5 Booking, 7 Int, 2 Request, 7..7 steps   -- 订、订、过、订、过到下一周、订到、停一刻；释放满三次的人下一周照样订到。时长钉成 1 只是给求解器的提示（只会少解）；7 位
--         订的参数要能算而不绕回；空位用完了不再来订；检查只在 ranges 里成立。

fun hoursPerDay: Int { 4 }      -- 【脚手架】真实是 24；为求解器填小的（要 > maxHours）
fun daysPerWeek: Int { 2 }      -- 【脚手架】真实是 7；为求解器填小的（要 ≥ 2，才分得开“同一天”和“同一周”）
fun maxHours: Int { 2 }         -- 第 2 句：一次最多两个小时
fun perDay: Int { 2 }           -- 第 4 句：每人同一天最多两次
fun releaseQuarters: Int { 1 }  -- 第 6 句：开始后一刻钟没签到就释放
fun banAfter: Int { 3 }         -- 第 8 句：一周被释放三次就禁订

-- ═════ 1. 名词和状态 ═════
abstract sig Room {}
one sig Big, Small, Phone extends Room {}      -- 第 1 句：就这三间
sig Person {}
sig Admin in Person {}                         -- 管理员，世界给定

-- 预订是一排备好的空位（S4）：号静态；内容静态，写进去那一刻要等于这次订的
sig Booking {
  num: one Int,
  place: one Room, hour: one Int, len: one Int, owner: one Person,
  madeAt: one Int,                             -- 下单那一刻（刻钟）
  -- 下面几样由 fact world 从上面算一次（S5）
  occ: set Int,                                -- 占的整点
  startQ: one Int,                             -- 开始的刻钟 = 4·hour
  deadline: one Int,                           -- 到这一刻还没签到就释放 = max(开始, 下单) + 释放刻数
  dayHours: set Int,                           -- 和它同一天的整点
  weekQ: set Int                               -- 和它同一周的刻钟
}
var sig Used in Booking {}                     -- 写过的空位（订到过的，含后来取消、释放的）
var sig Withdrawn in Booking {}                -- 被取消的
var sig Attended in Booking {}                 -- 签过到的
one sig Clock { var now: one Int }

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                    -- 命令里 Request 的个数要 ≥ 一条序列里的种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

-- 【脚手架】一条预订的算术不绕回：开始×4、开始+时长、max(开始, 下单)+释放刻数
pred fits[h: Int, l: Int, m: Int] {
  div[mul[h, 4], 4] = h
  l > 0 implies plus[h, l] > h
  let s = mul[h, 4], base = (m > s => m else s) | plus[base, releaseQuarters] > base
}
fun hoursPerWeek: Int { mul[hoursPerDay, daysPerWeek] }

fact world {
  all b: Booking | b.num >= 1 and b.num <= #Booking        -- 空位的号正好是 1..#Booking
  all disj b, c: Booking | b.num != c.num
  all b: Booking | fits[b.hour, b.len, b.madeAt]           -- 【脚手架】空位内容的算术不绕回
  all b: Booking {
    b.occ = { x: Int | x >= b.hour and x < plus[b.hour, b.len] }
    b.startQ = mul[b.hour, 4]
    b.deadline = plus[(b.madeAt > b.startQ => b.madeAt else b.startQ), releaseQuarters]
    b.dayHours = { x: Int | x >= 0 and div[x, hoursPerDay] = div[b.hour, hoursPerDay] }
    b.weekQ = { t: Int | t >= 0 and div[div[t, 4], hoursPerWeek] = div[b.hour, hoursPerWeek] }
  }
}

fact environment { always {
  lone Request                                             -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0                             -- 接口：过的是正整数
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now    -- 【脚手架】别让时间绕回去
  all q: Book | fits[q.start, q.hours, Clock.now]          -- 【脚手架】订的参数算起来不绕回（和空位用同一条）
  some Book implies some Booking - Used                    -- 【脚手架】空位够写
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, Taken, OverLimit, TooLong, Banned, InPast, BadHours,     -- 订
        Cancelled, AlreadyStarted,                                      -- 取消
        CheckedIn, NotYet, AlreadyCheckedIn,                            -- 签到
        NoSuchBooking, NotYours extends Outcome {}                      -- 取消、签到共用

-- 已释放：订到了、没取消、没签到，时间到了 deadline（算出来的，第 6 句）
fun released: set Booking { { b: Used - Withdrawn - Attended | Clock.now >= b.deadline } }
-- 现在算数的预订：没取消、没释放（已经过去的也算）
fun live: set Booking { Used - Withdrawn - released }
fun nowHour: Int { div[Clock.now, 4] }

fun reqHours[q: Book]: set Int { { x: Int | x >= q.start and x < plus[q.start, q.hours] } }
pred badHours[q: Book]  { q.hours < 1 }
pred tooLong[q: Book]   { q.hours > maxHours }                           -- 第 2 句：正好两小时可以
pred inPast[q: Book]    { q.start < nowHour }                            -- 这个整点已经过完了（当前这个整点还能订，第 6 句）
pred banned[p: Person]  { #{ b: released | b.owner = p and Clock.now in b.weekQ } >= banAfter }   -- 第 8 句
pred overLimit[q: Book] { #{ b: live | b.owner = q.who and q.start in b.dayHours } >= perDay }    -- 第 4 句：按预订开始那天算
pred taken[q: Book]     { some b: live | b.place = q.room and some b.occ & reqHours[q] }       -- 第 3 句

-- 几条同时成立时先说哪个：人没说，是写模型的人定的（参数错 → 禁订 → 超次数 → 被占）
fun Book.outcome: one Outcome {
  badHours[this] => BadHours else
  tooLong[this] => TooLong else
  inPast[this] => InPast else
  banned[this.who] => Banned else
  overLimit[this] => OverLimit else
  taken[this] => Taken else Booked
}

-- 取消、签到用房间加开始的整点找一条现在算数的预订（同一间同一整点算数的最多一条，见 noOverlap）
fun target[r: Room, s: Int]: set Booking { { b: live | b.place = r and b.hour = s } }

fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who != target[this.room, this.start].owner and this.who not in Admin) => NotYours else   -- 第 7 句：管理员能取消任何人的
  Clock.now >= target[this.room, this.start].startQ => AlreadyStarted else Cancelled             -- 第 5 句：正好开始那一刻算已开始
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  this.who != target[this.room, this.start].owner => NotYours else         -- 只有订的人能签到
  Clock.now < target[this.room, this.start].startQ => NotYet else         -- 开始前不能签到
  target[this.room, this.start] in Attended => AlreadyCheckedIn else CheckedIn
}

-- ═════ 4. 变化：每个会变的东西一行 ═════
fun okBook: set Book { { q: Book | q.outcome = Booked } }
fun okCancel: set Cancel { { q: Cancel | q.outcome = Cancelled } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn } }
fun nextSlot: set Booking { { b: Booking | b.num = plus[#Used, 1] } }
fun cancelledNow: set Booking { { b: Booking | some q: okCancel | b in target[q.room, q.start] } }
fun attendedNow: set Booking { { b: Booking | some q: okCheckIn | b in target[q.room, q.start] } }

pred init { no Used and no Withdrawn and no Attended and Clock.now = 0 }
fact step { always {
  Used' = Used + { b: nextSlot | some okBook }
  all q: okBook | nextSlot.place = q.room and nextSlot.hour = q.start and nextSlot.len = q.hours
                  and nextSlot.owner = q.who and nextSlot.madeAt = Clock.now
  Withdrawn' = Withdrawn + cancelledNow
  Attended' = Attended + attendedNow
  Clock.now' = (some Tick => plus[Clock.now, Tick.quarters] else Clock.now)
}}

-- 查看：预订表（房间、开始、时长、谁）
fun table: Room -> Int -> Int -> Person { { r: Room, s: Int, l: Int, p: Person | some b: live | b.place = r and b.hour = s and b.len = l and b.owner = p } }

-- 按构造成立（K8）：没用的空位没有内容、每条预订内容正好一个、写进去不再变（S4）；
--   释放了的不会回来（released 只看不减的 Used、Withdrawn、Attended 和只增的 now）——仍写了一条 staysReleased 去查；
--   每种请求只有它列出的几种回答（outcome 的分支）。

-- ═════ 5. 应该成立的 ═════
pred ranges { Clock.now >= 0 }                              -- 时间从 0 起；别的范围由【脚手架】fits 管
pred usedContiguous   { all b: Used | b.num <= #Used }
pred marksOnUsed      { Withdrawn + Attended in Used }
pred noCancelAttended { no Withdrawn & Attended }
pred madeInPast       { all b: Used | b.madeAt <= Clock.now and b.madeAt >= 0 }
pred lengthsOk        { all b: Used | b.len >= 1 and b.len <= maxHours }               -- 第 2 句
pred notBookedLate    { all b: Used | b.hour >= 0 and div[b.madeAt, 4] <= b.hour }     -- 订的都是当时还没过完的整点
pred attendedStarted  { all b: Attended | Clock.now >= b.startQ and b.madeAt <= Clock.now }
pred noOverlap        { all disj b, c: live | b.place = c.place implies no b.occ & c.occ }   -- 第 3 句
pred withinDaily      { all b: live | #{ c: live | c.owner = b.owner and c.hour in b.dayHours } <= perDay }   -- 第 4 句

pred inv { usedContiguous and marksOnUsed and noCancelAttended and madeInPast and lengthsOk
           and notBookedLate and attendedStarted and noOverlap and withinDaily }

check usedContiguous_init   { init implies usedContiguous }                 for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check usedContiguous_step   { (inv and ranges) implies after usedContiguous }   for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check marksOnUsed_init      { init implies marksOnUsed }                    for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check marksOnUsed_step      { (inv and ranges) implies after marksOnUsed }      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check noCancelAttended_init { init implies noCancelAttended }               for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check noCancelAttended_step { (inv and ranges) implies after noCancelAttended } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check madeInPast_init       { init implies madeInPast }                     for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check madeInPast_step       { (inv and ranges) implies after madeInPast }       for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check lengthsOk_init        { init implies lengthsOk }                      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check lengthsOk_step        { (inv and ranges) implies after lengthsOk }        for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check notBookedLate_init    { init implies notBookedLate }                  for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check notBookedLate_step    { (inv and ranges) implies after notBookedLate }    for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check attendedStarted_init  { init implies attendedStarted }                for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check attendedStarted_step  { (inv and ranges) implies after attendedStarted }  for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check noOverlap_init        { init implies noOverlap }                      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check noOverlap_step        { (inv and ranges) implies after noOverlap }        for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check withinDaily_init      { init implies withinDaily }                    for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 1 steps
check withinDaily_step      { (inv and ranges) implies after withinDaily }      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps

-- 说一步、提到请求的（不用归纳，2 步）
pred unchanged { Used' = Used and Withdrawn' = Withdrawn and Attended' = Attended and Clock.now' = Clock.now }
fun refusals: set Outcome { Taken + OverLimit + TooLong + Banned + InPast + BadHours + AlreadyStarted + NoSuchBooking + NotYours + NotYet + AlreadyCheckedIn }
pred refusedChangesNothing {
  (all q: Book | q.outcome in refusals implies unchanged)
  (all q: Cancel | q.outcome in refusals implies unchanged)
  (all q: CheckIn | q.outcome in refusals implies unchanged)
}
pred staysReleased { released in released' }               -- 释放了的下一刻还是释放的（本周次数不会减）
check refusedChangesNothing_any { (inv and ranges) implies refusedChangesNothing } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check staysReleased_any         { (inv and ranges) implies staysReleased }         for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：改了什么，别的都没动 ═════
pred bookedEffect { all q: okBook | Clock.now' = Clock.now and Withdrawn' = Withdrawn and Attended' = Attended
    and #Used' = plus[#Used, 1]
    and (one b: Used' - Used | b.place = q.room and b.hour = q.start and b.len = q.hours and b.owner = q.who)
    and (some b: live' | b.place = q.room and b.hour = q.start and b.owner = q.who) }   -- 订到的马上在预订表里
pred cancelledEffect { all q: okCancel | Clock.now' = Clock.now and Used' = Used and Attended' = Attended
    and (one b: Withdrawn' - Withdrawn | b.place = q.room and b.hour = q.start)
    and no { b: live' | b.place = q.room and b.hour = q.start } }
pred checkedInEffect { all q: okCheckIn | Clock.now' = Clock.now and Used' = Used and Withdrawn' = Withdrawn
    and (one b: Attended' - Attended | b.place = q.room and b.hour = q.start and b.owner = q.who) }
pred tickEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters] and Used' = Used and Withdrawn' = Withdrawn and Attended' = Attended
    and live - live' = { b: live - Attended | plus[Clock.now, q.quarters] >= b.deadline } }   -- 预订表只少了到点没签到的
check bookedEffect_any    { (inv and ranges) implies bookedEffect }    for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check cancelledEffect_any { (inv and ranges) implies cancelledEffect } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check checkedInEffect_any { (inv and ranges) implies checkedInEffect } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check tickEffect_any      { (inv and ranges) implies tickEffect }      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的先后和边界（K7） ═════
pred twoHoursMax { all q: Book | q.hours > maxHours implies q.outcome != Booked }                    -- 第 2 句
pred thirdSameDayRefused { all q: Book | #{ b: live | b.owner = q.who and q.start in b.dayHours } >= perDay implies q.outcome != Booked }   -- 第 4 句
pred startedNotCancellable { all q: Cancel, b: live | (b.place = q.room and b.hour = q.start and Clock.now >= b.startQ) implies q.outcome != Cancelled }   -- 第 5 句：正好开始那一刻也不行
pred notStartedCancellable { all q: Cancel, b: live | (b.place = q.room and b.hour = q.start and Clock.now < b.startQ and q.who = b.owner) implies q.outcome = Cancelled }   -- 第 5 句
pred adminCancelsAny { all q: Cancel, b: live | (b.place = q.room and b.hour = q.start and Clock.now < b.startQ and q.who in Admin) implies q.outcome = Cancelled }   -- 第 7 句
pred releasedAtQuarter { all b: Used - Withdrawn - Attended | (b.madeAt <= b.startQ and Clock.now >= plus[b.startQ, releaseQuarters]) implies b not in live }   -- 第 6 句：过了一刻钟就放
pred notReleasedBefore { all b: Used - Withdrawn | (b.madeAt <= b.startQ and Clock.now < plus[b.startQ, releaseQuarters]) implies b in live }            -- 第 6 句：一刻钟之内还在
pred bannedCannotBook { all q: Book | #{ b: released | b.owner = q.who and Clock.now in b.weekQ } >= banAfter implies q.outcome != Booked }   -- 第 8 句
check twoHoursMax_any           { (inv and ranges) implies twoHoursMax }           for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check thirdSameDayRefused_any   { (inv and ranges) implies thirdSameDayRefused }   for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check startedNotCancellable_any { (inv and ranges) implies startedNotCancellable } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check notStartedCancellable_any { (inv and ranges) implies notStartedCancellable } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check adminCancelsAny_any       { (inv and ranges) implies adminCancelsAny }       for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check releasedAtQuarter_any     { (inv and ranges) implies releasedAtQuarter }     for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check notReleasedBefore_any     { (inv and ranges) implies notReleasedBefore }     for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
check bannedCannotBook_any      { (inv and ranges) implies bannedCannotBook }      for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
pred oldWeeksDontBan { all q: Book | (no b: released | b.owner = q.who and Clock.now in b.weekQ) implies q.outcome != Banned }   -- 第 8 句：只数这一周的（只是 banned 定义的反面，证明不了下一周能再订）
check oldWeeksDontBan_any       { (inv and ranges) implies oldWeeksDontBan }       for 4 but 3 Person, 4 Booking, 7 Int, 1 Request, 2 steps   -- 7 位：时间要能到第二周

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
one sig Reply { var given: lone Outcome }
fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
pred scene { init and always Reply.given = answer }

run Book_Booked        { scene and eventually (some Book and Reply.given = Booked) }        for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run Book_Taken         { scene and eventually (some Book and Reply.given = Taken) }         for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run Book_OverLimit     { scene and eventually (some Book and Reply.given = OverLimit) }     for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..5 steps
run Book_TooLong       { scene and eventually (some Book and Reply.given = TooLong) }       for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run Book_Banned        { scene and eventually (some Book and Reply.given = Banned) }        for 4 but 2 Person, 4 Booking, 6 Int, 2 Request, 6..6 steps   -- 订两间、过、订、过、订：第 5 刻答
run Book_InPast        { scene and eventually (some Book and Reply.given = InPast) }        for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run Book_BadHours      { scene and eventually (some Book and Reply.given = BadHours) }      for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run Cancel_Cancelled   { scene and eventually (some Cancel and Reply.given = Cancelled) }   for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run Cancel_AlreadyStarted { scene and eventually (some Cancel and Reply.given = AlreadyStarted) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run Cancel_NoSuchBooking  { scene and eventually (some Cancel and Reply.given = NoSuchBooking) }  for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run Cancel_NotYours    { scene and eventually (some Cancel and Reply.given = NotYours) }    for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_CheckedIn  { scene and eventually (some CheckIn and Reply.given = CheckedIn) }  for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_NoSuchBooking { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run CheckIn_NotYours   { scene and eventually (some CheckIn and Reply.given = NotYours) }   for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_NotYet     { scene and eventually (some CheckIn and Reply.given = NotYet) }     for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..5 steps
run Tick_              { scene and eventually some Tick }                                   for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps

-- 人说过的边界，走一遍给人看
run Book_TwoHours      { scene and eventually (some q: Book | q.hours = maxHours and Reply.given = Booked) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..3 steps
run Admin_cancels_other { scene and eventually (some q: Cancel | q.who in Admin and q.who != target[q.room, q.start].owner and Reply.given = Cancelled) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
-- 第 6 句：A 订到、过一刻没签到被释放，B 接着订同一间同一时段订到，然后签到
run Rebook_after_release { scene and some disj a, b: Person | eventually ( (some q: Book | q.who = a and Reply.given = Booked and q.room = Big and q.start = 0) and eventually (some q: Book | q.who = b and Reply.given = Booked and q.room = Big and q.start = 0 and eventually (some q2: CheckIn | q2.who = b and Reply.given = CheckedIn))) } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 5..5 steps
-- 第 8 句：本周被释放两次还能订
run Two_releases_not_banned { scene and some p: Person | eventually ( #{ b: released | b.owner = p and Clock.now in b.weekQ } = minus[banAfter, 1] and (some q: Book | q.who = p and Reply.given = Booked)) } for 4 but 2 Person, 4 Booking, 6 Int, 2 Request, 5..5 steps   -- 订两条、过、再订（订到后要多一刻才能绕回）
-- 第 8 句：被禁的人到了下一周能再订。【没跑完】原写法 9 步 400 秒、收窄后 7 步 300 秒都没出结果（下一周解禁目前没走到）
run Banned_then_next_week { scene and some p: Person | eventually ( (some q: Book | q.who = p and Reply.given = Banned) and eventually (some q: Book | q.who = p and Reply.given = Booked)) } for 4 but 2 Person, 5 Booking, 7 Int, 2 Request, 9..9 steps   -- 订两条、过、订、过、被禁、过到下周、订、再停一刻；7 位：要走到第二周（刻钟 32 起）

-- 订的拒绝两条同时成立时答哪个（人没说，写模型的人定的，由人来认）
fun bookHolds[q: Book]: set Outcome {
  (tooLong[q] => TooLong else none) + (inPast[q] => InPast else none) + (banned[q.who] => Banned else none)
  + (overLimit[q] => OverLimit else none) + (taken[q] => Taken else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
run TooLong_InPast     { scene and eventually bookBoth[TooLong + InPast] }     for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run TooLong_Banned     { scene and eventually bookBoth[TooLong + Banned] }     for 4 but 2 Person, 4 Booking, 6 Int, 2 Request, 6..6 steps
run TooLong_OverLimit  { scene and eventually bookBoth[TooLong + OverLimit] }  for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run TooLong_Taken      { scene and eventually bookBoth[TooLong + Taken] }      for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run InPast_Banned      { scene and eventually bookBoth[InPast + Banned] }      for 4 but 2 Person, 4 Booking, 6 Int, 2 Request, 6..6 steps
run InPast_OverLimit   { scene and eventually bookBoth[InPast + OverLimit] }   for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..5 steps
run InPast_Taken       { scene and eventually bookBoth[InPast + Taken] }       for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..5 steps
run Banned_OverLimit   { scene and eventually bookBoth[Banned + OverLimit] and always (all q: Tick | q.quarters = 1) and always (all q: Book | q.hours = 1) }   for 4 but 2 Person, 7 Booking, 6 Int, 2 Request, 8..8 steps   -- 订两条、过（释放两次）、订一条、在另一天订两条、过（第三次）、在那天再订；过和时长钉成 1 只是提示
run Banned_Taken       { scene and eventually bookBoth[Banned + Taken] and always (all q: Tick | q.quarters = 1) and always (all q: Book | q.hours = 1) }       for 4 but 2 Person, 5 Booking, 6 Int, 2 Request, 7..7 steps   -- 别人先订一条；过钉成 1 刻、时长钉成 1 只是给求解器的提示
run OverLimit_Taken    { scene and eventually bookBoth[OverLimit + Taken] }    for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps

-- 取消、签到的拒绝两两（找不到的和其余互斥，不配对）
pred cancelBoth { some q: Cancel | some target[q.room, q.start] and q.who != target[q.room, q.start].owner and q.who not in Admin
                                   and Clock.now >= target[q.room, q.start].startQ }
pred checkInBoth[c: set Outcome] { some q: CheckIn | let t = target[q.room, q.start] | some t and
    c = (q.who != t.owner => NotYours else none) + (Clock.now < t.startQ => NotYet else none) + (t in Attended => AlreadyCheckedIn else none) }
run Cancel_NotYours_AlreadyStarted   { scene and eventually cancelBoth }                          for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_NotYours_NotYet          { scene and eventually checkInBoth[NotYours + NotYet] }       for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..4 steps
run CheckIn_NotYours_AlreadyCheckedIn { scene and eventually checkInBoth[NotYours + AlreadyCheckedIn] } for 4 but 3 Person, 4 Booking, 6 Int, 4 Request, 1..5 steps
-- 还没开始就已签到走不到：签到要已开始（attendedStarted）
check NotYet_AlreadyCheckedIn_never { (inv and ranges) implies not (some q: CheckIn | let t = target[q.room, q.start] | some t and Clock.now < t.startQ and t in Attended) } for 4 but 3 Person, 4 Booking, 6 Int, 1 Request, 2 steps
