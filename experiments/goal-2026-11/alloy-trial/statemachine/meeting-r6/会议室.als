-- 会议室预订（讨论.md 的 12 句话）。状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 时间单位是一刻钟（Clock.now），第 h 个整点是第 4h 刻。预订是一排备好的空位（S4）。
-- 没建模：第 9 句（人数，模型里人数不定）；第 12 句（存文件、重启不丢：模型里状态本来就不丢）；第 11 句（没有审批，订到就算数，见 bookedEffect）。
-- 没查的（检查只在这些范围里成立）：
--   【脚手架】常数填小（每天 3 整点、每周 2 天）；整数 7 位；最晚只能订到第 lastHour 个整点（开始加时长换成刻不越界）；时钟不绕回；
--   空位数（检查 4 个、run 5 个，Banned_OverLimit 6 个）用完后“订”整个来不了；检查的前提 ranges：时钟 ≥ 0，请求的开始 ≥ -2、时长在 -1..maxHours+2。
--   tickSplits_any（C5）只在 4 个空位、3 步里查。
open util/integer

-- 能填的常数。原文的数写在注释里；模型里填小的，好在几步之内走到边界【脚手架】
fun hoursPerDay: Int { 3 }        -- 原文 24
fun daysPerWeek: Int { 2 }        -- 原文 7
fun maxHours: Int { 2 }           -- 第 2 句
fun perDay: Int { 2 }             -- 第 4 句
fun releaseQuarters: Int { 1 }    -- 第 6 句，一刻钟
fun banCount: Int { 3 }           -- 第 8 句

fun quartersPerWeek: Int { mul[mul[hoursPerDay, daysPerWeek], 4] }
-- 【脚手架】预订最晚能从哪个整点开始：开始加最长小时、换成刻、再加释放刻数，都不超过整数上限
fun lastHour: Int { minus[div[minus[max, releaseQuarters], 4], maxHours] }

-- ═════ 1. 名词和状态 ═════
sig Person {}
sig Admin in Person {}                       -- 管理员（世界给定，不变）
abstract sig Room {}
one sig Big, Small, Phone extends Room {}    -- 第 1 句：就这三间

-- 预订是一排有号的空位；内容静态（S4），写进去的那一刻要和这次订的一致（见 step）
sig Booking {
  num: one Int,
  bwho: one Person, broom: one Room, bstart: one Int, blen: one Int,   -- 谁、哪间、第几个整点开始、几个小时
  madeAt: one Int,                                                      -- 订的那一刻
  -- 下面由内容算定一次（S5），在 fact world 里
  occ: set Int,          -- 占的整点
  bend: one Int,         -- 结束的整点（不含）
  dayHours: set Int,     -- 和开始同一天的整点
  startQ: one Int,       -- 开始的那一刻
  openQ: one Int,        -- 从哪一刻起可以签到：开始和订的那一刻里晚的那个
  dueQ: one Int,         -- 到这一刻还没签到就释放
  dueWeek: set Int       -- 和 dueQ 同一周的刻
}
var sig Used in Booking {}       -- 写过的空位（取消、释放的也在）
var sig Live in Booking {}       -- 现在算数的预订（没取消、没释放；过去了的也算）
var sig Attended in Booking {}   -- 签了到的
var sig Released in Booking {}   -- 被自动释放的
one sig Clock { var now: one Int }

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}      -- 命令里 Request 的个数要 ≥ 种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

fact world {
  all b: Booking | b.num >= 1 and b.num <= #Booking
  all disj b, c: Booking | b.num != c.num
  all b: Booking | b.bstart >= 0 and b.bstart <= lastHour and b.blen >= 1 and b.blen <= maxHours   -- 【脚手架】空位内容别越界
  all b: Booking | b.madeAt >= 0 and b.madeAt <= mul[plus[b.bstart, 1], 4]                          -- 【脚手架】同上
  all b: Booking | b.occ = { x: Int | x >= b.bstart and x < plus[b.bstart, b.blen] }
  all b: Booking | b.bend = plus[b.bstart, b.blen]
  all b: Booking | let d0 = mul[div[b.bstart, hoursPerDay], hoursPerDay] | b.dayHours = { x: Int | x >= d0 and minus[x, d0] < hoursPerDay }
  all b: Booking | b.startQ = mul[b.bstart, 4]
  all b: Booking | b.openQ = (b.madeAt > b.startQ => b.madeAt else b.startQ)
  all b: Booking | b.dueQ = plus[b.openQ, releaseQuarters]
  all b: Booking | let w0 = mul[div[b.dueQ, quartersPerWeek], quartersPerWeek] | b.dueWeek = { x: Int | x >= w0 and minus[x, w0] < quartersPerWeek }   -- 不写 x < w0 + 一周：最后一周加完会绕回
}

fact environment { always {
  lone Request                                                     -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now            -- 【脚手架】别让时钟绕回去
  all q: Book | q.start <= lastHour                                -- 【脚手架】订的整点别让刻数越界
  some Book implies some Booking - Used                            -- 【脚手架】空位够写
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, Taken, OverLimit, TooLong, Banned, BadLength, TooLate,
        Cancelled, AlreadyStarted, NoSuchBooking, NotYours,
        CheckedIn, AlreadyCheckedIn, TooEarly extends Outcome {}

pred banned[p: Person]     { #{ b: Released | b.bwho = p and Clock.now in b.dueWeek } >= banCount }   -- 第 8 句：这一周被放过的
pred badLength[h: Int]     { h < 1 }
pred tooLong[h: Int]       { h > maxHours }                                -- 第 2 句：正好 maxHours 可以
pred tooLate[s: Int]       { s < 0 or plus[mul[s, 4], 4] <= Clock.now }                                 -- 这个整点已经过完了；正在进行的整点还能订（第 6 句后半）
pred taken[r: Room, s: Int, h: Int] { some b: Live | b.broom = r and b.bstart < plus[s, h] and s < b.bend }   -- 第 3 句
pred overLimit[p: Person, s: Int] { #{ b: Live | b.bwho = p and s in b.dayHours } >= perDay }       -- 第 4 句：按开会那天、只数算数的
fun target[r: Room, s: Int]: set Booking { { b: Live | b.broom = r and b.bstart = s } }

-- 几条同时成立时先说哪个：原文没说，写模型的人定的（两两的 run 在第 6 段钉住）
fun Book.outcome: one Outcome {
  banned[this.who] => Banned else
  badLength[this.hours] => BadLength else
  tooLong[this.hours] => TooLong else
  tooLate[this.start] => TooLate else
  taken[this.room, this.start, this.hours] => Taken else
  overLimit[this.who, this.start] => OverLimit else Booked
}
fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who not in target[this.room, this.start].bwho + Admin) => NotYours else   -- 第 7 句：管理员可以取消任何人的
  (some b: target[this.room, this.start] | Clock.now >= b.startQ) => AlreadyStarted else Cancelled   -- 第 5 句：正好开始那一刻算已开始
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who not in target[this.room, this.start].bwho) => NotYours else
  some target[this.room, this.start] & Attended => AlreadyCheckedIn else
  (some b: target[this.room, this.start] | Clock.now < b.openQ) => TooEarly else CheckedIn
}

-- ═════ 4. 变化：每个会变的东西一行 ═════
fun okBook: set Book { { q: Book | q.outcome = Booked } }
fun okCancel: set Cancel { { q: Cancel | q.outcome = Cancelled } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn } }
fun nextSlot: set Booking { { b: Booking | b.num = plus[#Used, 1] } }
fun written: set Booking { { b: nextSlot | some okBook } }
fun cancelled: set Booking { { b: Live | some q: okCancel | b.broom = q.room and b.bstart = q.start } }
fun attending: set Booking { { b: Live | some q: okCheckIn | b.broom = q.room and b.bstart = q.start } }
fun later: Int { (some Tick => plus[Clock.now, Tick.quarters] else Clock.now) }
fun lapsed[t: Int]: set Booking { { b: Live - Attended | b.dueQ <= t } }   -- 到刻 t 时该放掉的（C5）

pred init { no Used and no Live and no Attended and no Released and Clock.now = 0 }
fact step { always {
  Used' = Used + written
  all q: okBook | nextSlot.bwho = q.who and nextSlot.broom = q.room and nextSlot.bstart = q.start
                  and nextSlot.blen = q.hours and nextSlot.madeAt = Clock.now
  Live' = Live + written - cancelled - lapsed[later]
  Attended' = Attended + attending
  Released' = Released + lapsed[later]
  Clock.now' = later
}}

-- ═════ 5. 应该成立的 ═════
pred noDoubleBooking   { all disj b, c: Live | b.broom = c.broom implies no b.occ & c.occ }      -- 第 3 句
pred withinDaily       { all b: Live | #{ c: Live | c.bwho = b.bwho and b.bstart in c.dayHours } <= perDay }   -- 第 4 句
pred withinLength      { all b: Used | b.blen >= 1 and b.blen <= maxHours }                     -- 第 2 句（空位范围也给了，这里写给人看）
pred slotsContiguous   { all b: Used | b.num <= #Used }
pred statesNested      { Live + Released in Used and no Live & Released and Attended in Live }
pred noOverdueUnattended { all b: Live - Attended | Clock.now < b.dueQ }                       -- 第 6 句：该放的都放了
pred attendedOpened    { all b: Attended | b.openQ <= Clock.now }
pred madeInPast        { all b: Used | b.madeAt <= Clock.now }
pred releasedUnattended { no Released & Attended }

pred inv { noDoubleBooking and withinDaily and withinLength and slotsContiguous and statesNested
           and noOverdueUnattended and attendedOpened and madeInPast and releasedUnattended }
-- 取值范围（E6）：只进检查的前提
pred ranges {
  Clock.now >= 0
  all q: Book | q.start >= -2 and q.hours >= -1 and q.hours <= plus[maxHours, 2]
  all q: Cancel | q.start >= -2 and q.start <= lastHour
  all q: CheckIn | q.start >= -2 and q.start <= lastHour
}
pred I { inv and ranges }

check noDoubleBooking_init { init implies noDoubleBooking } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check noDoubleBooking_step { I implies after noDoubleBooking } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check withinDaily_init { init implies withinDaily } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check withinDaily_step { I implies after withinDaily } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check withinLength_init { init implies withinLength } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check withinLength_step { I implies after withinLength } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check slotsContiguous_init { init implies slotsContiguous } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check slotsContiguous_step { I implies after slotsContiguous } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check statesNested_init { init implies statesNested } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check statesNested_step { I implies after statesNested } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check noOverdueUnattended_init { init implies noOverdueUnattended } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check noOverdueUnattended_step { I implies after noOverdueUnattended } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check attendedOpened_init { init implies attendedOpened } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check attendedOpened_step { I implies after attendedOpened } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check madeInPast_init { init implies madeInPast } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check madeInPast_step { I implies after madeInPast } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check releasedUnattended_init { init implies releasedUnattended } for 4 but 3 Person, 7 Int, 1 Request, 1 steps
check releasedUnattended_step { I implies after releasedUnattended } for 4 but 3 Person, 7 Int, 1 Request, 2 steps

-- 按构造成立、不写检查的（K8）：每种请求只答自己那几种回答（判定的 => else 只落到这几个）；
-- 写进去的预订内容不再变（内容静态）；空位号各不相同（fact world）。

-- 提到请求的
pred bannedCannotBook { all q: Book | banned[q.who] implies q.outcome != Booked }               -- 第 8 句
check bannedCannotBook_any { I implies bannedCannotBook } for 4 but 3 Person, 7 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6） ═════
pred unchanged { Used' = Used and Live' = Live and Attended' = Attended and Released' = Released and Clock.now' = Clock.now }
pred bookedEffect { all q: okBook | some b: Used' - Used | Used' = Used + b and Live' = Live + b    -- 第 11 句：订了就算数
                      and b.bwho = q.who and b.broom = q.room and b.bstart = q.start and b.blen = q.hours
                      and Attended' = Attended and Released' = Released and Clock.now' = Clock.now }
pred cancelledEffect { all q: okCancel | some b: Live | b.broom = q.room and b.bstart = q.start and Live' = Live - b
                      and Used' = Used and Attended' = Attended and Released' = Released and Clock.now' = Clock.now }
pred checkedInEffect { all q: okCheckIn | some b: Live - Attended | b.broom = q.room and b.bstart = q.start and b.bwho = q.who
                      and Attended' = Attended + b and Used' = Used and Live' = Live and Released' = Released and Clock.now' = Clock.now }
pred tickedEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters] and Used' = Used and Attended' = Attended
                      and (all b: Live | b not in Live' iff (b not in Attended and plus[b.openQ, releaseQuarters] <= Clock.now'))
                      and Live' in Live and Released' = Released + (Live - Live') }
fun refusals: set Outcome { Outcome - Booked - Cancelled - CheckedIn }
fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
pred refusedChangesNothing { some answer & refusals implies unchanged }
check bookedEffect_any { I implies bookedEffect } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check cancelledEffect_any { I implies cancelledEffect } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check checkedInEffect_any { I implies checkedInEffect } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check tickedEffect_any { I implies tickedEffect } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check refusedChangesNothing_any { I implies refusedChangesNothing } for 4 but 3 Person, 7 Int, 1 Request, 2 steps

-- C5：“过 1 再过 b”等于“过 1 + b”（释放的和时钟一样）。从任意合法状态出发，比两条路走完的结果。
-- let 只是替换，不能拿来记住前一刻的值；按每个预订、用量词绑住时刻 t0
check tickSplits_any { I implies all q: Tick | q.quarters = 1 implies (all b: Booking | some t0: Int | t0 = Clock.now and
    (b in Released => after after b in Released
     else b in Live - Attended => after (all q2: Tick | (after b in Released) iff b.dueQ <= plus[plus[t0, 1], q2.quarters])
     else after after b not in Released)) } for 4 but 3 Person, 7 Int, 1 Request, 3 steps

-- ═════ 5c. 人说过的先后和边界再说一遍（K7） ═════
-- 第 2 句：正好最长小时可以，多一小时是超时长
pred maxHoursBoundary { all q: Book | q.hours = maxHours implies q.outcome != TooLong
                        all q: Book | q.hours = plus[maxHours, 1] and not banned[q.who] implies q.outcome = TooLong }
-- 第 5 句：开始之前能取消；正好开始那一刻起就不能了
pred cancelBeforeStart { all q: Cancel | (some b: target[q.room, q.start] | b.bwho = q.who and Clock.now < b.startQ) implies q.outcome = Cancelled }
pred noCancelOnceStarted { all q: Cancel | (some b: target[q.room, q.start] | Clock.now >= b.startQ) implies q.outcome != Cancelled }
-- 第 6 句：开始后正好一刻钟还没签到就放掉（订在开始之前的）
pred releasedAtQuarter { all b: Live - Attended | (b.madeAt <= b.startQ and plus[b.startQ, releaseQuarters] <= Clock.now') implies b in Released' }
-- 第 7 句：管理员可以取消任何人的（没开始的）
pred adminCanCancel { all q: Cancel | (q.who in Admin and some b: target[q.room, q.start] | Clock.now < b.startQ) implies q.outcome = Cancelled }
-- 第 3 句：占了的订不到
pred takenNotBooked { all q: Book | taken[q.room, q.start, q.hours] implies q.outcome != Booked }
check maxHoursBoundary_any { I implies maxHoursBoundary } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check cancelBeforeStart_any { I implies cancelBeforeStart } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check noCancelOnceStarted_any { I implies noCancelOnceStarted } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check releasedAtQuarter_any { I implies releasedAtQuarter } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check adminCanCancel_any { I implies adminCanCancel } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
-- 第 8 句：这一周被放过 banCount 次的人订不到（用自己的话算周，不借 dueWeek）
pred releasesBan { all q: Book | #{ b: Released | b.bwho = q.who and div[b.dueQ, quartersPerWeek] = div[Clock.now, quartersPerWeek] } >= banCount implies q.outcome != Booked }
check releasesBan_any { I implies releasesBan } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
check takenNotBooked_any { I implies takenNotBooked } for 4 but 3 Person, 7 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

run Book_Booked        { scene and eventually (some Book and Reply.given = Booked) }        for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Book_BookedMax     { scene and eventually (some q: Book | q.hours = maxHours and Reply.given = Booked) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Book_Taken         { scene and eventually (some Book and Reply.given = Taken) }         for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Book_OverLimit     { scene and eventually (some Book and Reply.given = OverLimit) }     for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run Book_TooLong       { scene and eventually (some Book and Reply.given = TooLong) }       for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Book_BadLength     { scene and eventually (some Book and Reply.given = BadLength) }     for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Book_TooLate       { scene and eventually (some Book and Reply.given = TooLate) }       for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
-- 请求骨架（跑得慢）：p 订三次、过、再来订
pred bk[p: Person] { some q: Book | q.who = p }
pred banSkeleton[p: Person] { bk[p] and after (bk[p] and after (bk[p] and after (some Tick and after bk[p]))) }
run Book_Banned        { scene and some p: Person | banSkeleton[p] and after after after after Reply.given = Banned } for 5 but 3 Person, 7 Int, 4 Request, 6..6 steps  -- 6 步
run Cancel_Cancelled   { scene and eventually (some Cancel and Reply.given = Cancelled) }   for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Cancel_ByAdmin     { scene and eventually (some q: Cancel | q.who in Admin and q.who not in target[q.room, q.start].bwho and Reply.given = Cancelled) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Cancel_AlreadyStarted { scene and eventually (some Cancel and Reply.given = AlreadyStarted) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Cancel_AtStart     { scene and eventually (some q: Cancel | Reply.given = AlreadyStarted and Clock.now = target[q.room, q.start].startQ) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps   -- 正好开始那一刻
run Cancel_NoSuchBooking { scene and eventually (some Cancel and Reply.given = NoSuchBooking) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Cancel_NotYours    { scene and eventually (some Cancel and Reply.given = NotYours) }    for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run CheckIn_CheckedIn  { scene and eventually (some CheckIn and Reply.given = CheckedIn) }  for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run CheckIn_NoSuchBooking { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run CheckIn_NotYours   { scene and eventually (some CheckIn and Reply.given = NotYours) }   for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run CheckIn_TooEarly   { scene and eventually (some CheckIn and Reply.given = TooEarly) }   for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run Tick_              { scene and eventually some Tick }                                    for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
-- 第 6 句后半：甲没来被放掉，乙接着订同一时段订到，再过一刻乙的还在
run Tick_Released      { scene and some disj a, b: Person | bk[a] and after (some Tick and after (
                           (some q: Book | q.who = b and Reply.given = Booked and some r: Released | r.broom = q.room and q.start in r.occ)
                           and after ((some q: CheckIn | q.who = b) and Reply.given = CheckedIn))) } for 5 but 3 Person, 7 Int, 4 Request, 5..5 steps
-- 被禁订这周过完，下一周又能订
run Book_AfterBanWeek  { scene and some p: Person | banSkeleton[p] and after after after after (Reply.given = Banned and after (some Tick and after (bk[p] and Reply.given = Booked))) } for 5 but 3 Person, 7 Int, 4 Request, 8..8 steps

-- 订的拒绝两条同时成立时答哪个（badLength 和 tooLong 按定义互斥，另有 _never）
fun bookHolds[q: Book]: set Outcome {
  (banned[q.who] => Banned else none) + (badLength[q.hours] => BadLength else none)
  + (tooLong[q.hours] => TooLong else none) + (tooLate[q.start] => TooLate else none)
  + (taken[q.room, q.start, q.hours] => Taken else none) + (overLimit[q.who, q.start] => OverLimit else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
check BadLength_TooLong_never { I implies not (some q: Book | BadLength + TooLong in bookHolds[q]) } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
run Banned_BadLength { scene and some p: Person | banSkeleton[p] and after after after after (bookBoth[Banned + BadLength] and Reply.given = Banned) } for 5 but 3 Person, 7 Int, 4 Request, 6..6 steps
run Banned_TooLong { scene and some p: Person | banSkeleton[p] and after after after after (bookBoth[Banned + TooLong] and Reply.given = Banned) } for 5 but 3 Person, 7 Int, 4 Request, 6..6 steps
run Banned_TooLate { scene and some p: Person | banSkeleton[p] and after after after after (bookBoth[Banned + TooLate] and Reply.given = Banned) } for 5 but 3 Person, 7 Int, 4 Request, 6..6 steps
run Banned_Taken { scene and some p: Person | after banSkeleton[p] and after after after after after (bookBoth[Banned + Taken] and Reply.given = Banned) } for 5 but 3 Person, 7 Int, 4 Request, 7..7 steps  -- 先有别人订一个
-- p 订五次（三次后来被放掉，两次还算数）、过、再来订：8 步，要 6 个空位
pred bk5[p: Person] { bk[p] and after (bk[p] and after banSkeleton[p]) }
run Banned_OverLimit { scene and some p: Person | bk5[p] and after after after after after after (bookBoth[Banned + OverLimit] and Reply.given = Banned) } for 5 but 6 Booking, 3 Person, 7 Int, 4 Request, 8..8 steps
run BadLength_TooLate  { scene and eventually (bookBoth[BadLength + TooLate] and Reply.given = BadLength) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run BadLength_Taken    { scene and eventually (bookBoth[BadLength + Taken] and Reply.given = BadLength) }   for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run BadLength_OverLimit { scene and eventually (bookBoth[BadLength + OverLimit] and Reply.given = BadLength) } for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run TooLong_TooLate    { scene and eventually (bookBoth[TooLong + TooLate] and Reply.given = TooLong) }   for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run TooLong_Taken      { scene and eventually (bookBoth[TooLong + Taken] and Reply.given = TooLong) }     for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
run TooLong_OverLimit  { scene and eventually (bookBoth[TooLong + OverLimit] and Reply.given = TooLong) } for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run TooLate_Taken      { scene and eventually (bookBoth[TooLate + Taken] and Reply.given = TooLate) }     for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run TooLate_OverLimit  { scene and eventually (bookBoth[TooLate + OverLimit] and Reply.given = TooLate) } for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run Taken_OverLimit    { scene and eventually (bookBoth[Taken + OverLimit] and Reply.given = Taken) }     for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps

-- 取消：没有这个预订和其余两条按定义互斥；不是你的 和 已经开始
pred cancelBoth { some q: Cancel | some b: target[q.room, q.start] | q.who not in b.bwho + Admin and Clock.now >= b.startQ }
run NotYours_AlreadyStarted { scene and eventually (cancelBoth and Reply.given = NotYours) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
-- 签到：没有这个预订和其余按定义互斥
fun checkInHolds[q: CheckIn]: set Outcome {
  ((some b: target[q.room, q.start] | q.who not in b.bwho) => NotYours else none)
  + ((some target[q.room, q.start] & Attended) => AlreadyCheckedIn else none)
  + ((some b: target[q.room, q.start] | Clock.now < b.openQ) => TooEarly else none)
}
pred checkInBoth[c: set Outcome] { some q: CheckIn | checkInHolds[q] = c }
run CheckIn_NotYours_AlreadyCheckedIn { scene and eventually (checkInBoth[NotYours + AlreadyCheckedIn] and Reply.given = NotYours) } for 5 but 3 Person, 7 Int, 4 Request, 1..5 steps
run CheckIn_NotYours_TooEarly { scene and eventually (checkInBoth[NotYours + TooEarly] and Reply.given = NotYours) } for 5 but 3 Person, 7 Int, 4 Request, 1..4 steps
check AlreadyCheckedIn_TooEarly_never { I implies not (some q: CheckIn | AlreadyCheckedIn + TooEarly in checkInHolds[q]) } for 4 but 3 Person, 7 Int, 1 Request, 2 steps
