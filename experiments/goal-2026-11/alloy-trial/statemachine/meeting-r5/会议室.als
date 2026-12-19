-- 会议室预订。照 rules.md 写：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 时间是整数，单位一刻钟；第 h 个整点是时间 4h。
-- 没建模：存文件、重启不丢（句 12，只是实现要求）；审批（句 11，本来就没有）；“十来个人”（句 9，人数由命令给）；同一刻多个请求。

-- 能填的常数。原文：每天 24 个整点、每周 7 天；模型里填小的【脚手架】，量的人会换成他要的数。
fun hoursPerDay: Int { 3 }      -- 【脚手架】原文 24；要大于最长小时
fun daysPerWeek: Int { 2 }      -- 【脚手架】原文 7
fun maxHours: Int { 2 }         -- 句 2
fun perDay: Int { 2 }           -- 句 4
fun releaseQ: Int { 1 }         -- 句 6：一刻钟
fun banCount: Int { 3 }         -- 句 8

-- ═════ 1. 名词和状态 ═════
abstract sig Room {}
one sig Big, Small, Phone extends Room {}        -- 句 1：就这三间
sig Person {}
sig Admin in Person {}                           -- 句 7：管理员，世界给定

-- 预订是一排备好的空位（S4）：号和内容是静态的，写进去的那些在 Used 里。
sig Booking {
  num: one Int,
  broom: one Room, bstart: one Int, blen: one Int, owner: one Person,   -- 内容：房间、开始整点、几小时、谁
  -- 下面是由内容算一次的（S5，在 world 里定）
  startQ: one Int,          -- 开始时刻（刻）
  relAt: one Int,           -- 到这一刻还没签到就释放
  occ: set Int,             -- 占的整点
  dayHours: set Int,        -- 和开始同一天的整点
  weekQ: set Int            -- 和开始同一周的时刻（刻）
}
var sig Used in Booking {}       -- 用过的空位（包括后来取消、释放的）
var sig Live in Booking {}       -- 现在算数的预订：没取消、没释放（已经过去的也算）
var sig Released in Booking {}   -- 被自动释放的
var sig CheckedIn in Booking {}  -- 签到了的（订的时候已经过了释放时刻的，订下就算签到）
one sig Clock { var now: one Int }

-- ═════ 2. 环境：外面会来什么 ═════
-- 不绕回：4·s、4·(s+1)、开始加释放刻数、s 加时长都不越界（同一条给请求和空位用，见 S4）
pred noWrap[s: Int, l: Int] {
  div[mul[4, s], 4] = s
  plus[s, 1] > s and div[mul[4, plus[s, 1]], 4] = plus[s, 1]
  plus[mul[4, s], releaseQ] > mul[4, s]
  l > 0 implies plus[s, l] > s
  l <= 0 implies plus[s, l] <= s                 -- 时长是负数也不能绕回（BadHours_Taken_never 的反例：-8 加 -28 绕成正数）
}
fact world {
  all b: Booking | b.num >= 1 and b.num <= #Booking                  -- 空位的号正好是 1..#Booking
  all disj b, c: Booking | b.num != c.num
  all b: Booking | noWrap[b.bstart, b.blen]                          -- 【脚手架】别让空位内容越界
  all b: Booking {
    b.startQ = mul[4, b.bstart]
    b.relAt = plus[b.startQ, releaseQ]
    b.occ = { x: Int | x >= b.bstart and x < plus[b.bstart, b.blen] }
    b.dayHours = { h: Int | h >= 0 and b.bstart >= 0 and div[h, hoursPerDay] = div[b.bstart, hoursPerDay] }
    b.weekQ = { x: Int | x >= 0 and b.bstart >= 0
                and div[div[div[x, 4], hoursPerDay], daysPerWeek] = div[div[b.bstart, hoursPerDay], daysPerWeek] }
  }
}

var abstract sig Request {}                      -- 命令里 Request 的个数要 ≥ 一条序列里的种类数
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }
fact environment { always {
  lone Request                                                       -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now               -- 【脚手架】别让时间绕回去
  all q: Book | noWrap[q.start, q.hours]                              -- 【脚手架】和空位同一条
  some okBook implies some Booking - Used                             -- 【脚手架】空位够写：只拦会办成的订，被拒的订照样能来
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, BadHours, TooLong, PastStart, Banned, Taken, OverDaily,
        Cancelled, NoSuchBooking, NotYours, AlreadyStarted,
        CheckedInOk, AlreadyCheckedIn, TooEarly extends Outcome {}

fun reqHours[s: Int, l: Int]: set Int { { x: Int | x >= s and x < plus[s, l] } }
pred hourOver[s: Int]      { mul[4, plus[s, 1]] <= Clock.now }      -- 这个整点已经整个过去了
pred banned[p: Person]     { #{ r: Released | r.owner = p and Clock.now in r.weekQ } >= banCount }   -- 句 8：本周（按现在的时刻）被释放的次数
pred takenBy[r: Room, s: Int, l: Int] { some b: Live | b.broom = r and some b.occ & reqHours[s, l] }  -- 句 3
pred dayFull[p: Person, s: Int] { #{ b: Live | b.owner = p and s in b.dayHours } >= perDay }       -- 句 4：按所订时段的那一天
fun target[r: Room, s: Int]: set Booking { { b: Live | b.broom = r and b.bstart = s } }

-- 几条同时成立时先说哪个：原文没定，是写模型的人定的（见第 6 段两两的 run）
fun Book.outcome: one Outcome {
  this.hours < 1 => BadHours else
  this.hours > maxHours => TooLong else                              -- 句 2
  hourOver[this.start] => PastStart else
  banned[this.who] => Banned else                                    -- 句 8
  takenBy[this.room, this.start, this.hours] => Taken else           -- 句 3
  dayFull[this.who, this.start] => OverDaily else Booked             -- 句 4
}
fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who not in Admin and not (some b: target[this.room, this.start] | b.owner = this.who)) => NotYours else  -- 句 7
  (some b: target[this.room, this.start] | Clock.now >= b.startQ) => AlreadyStarted else Cancelled            -- 句 5
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  not (some b: target[this.room, this.start] | b.owner = this.who) => NotYours else
  some (target[this.room, this.start] & CheckedIn) => AlreadyCheckedIn else
  (some b: target[this.room, this.start] | Clock.now < b.startQ) => TooEarly else CheckedInOk
}
-- 按构造成立（K8）：订只答 Booked 和六种拒绝；取消只答 Cancelled、NoSuchBooking、NotYours、AlreadyStarted；
-- 签到只答 CheckedInOk、NoSuchBooking、NotYours、AlreadyCheckedIn、TooEarly；过不答。

fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
-- 查看：预订表（现在算数的，过去的也算）
fun bookingTable: Room -> Int -> Int -> Person { { r: Room, s: Int, l: Int, p: Person | some b: Live | b.broom = r and b.bstart = s and b.blen = l and b.owner = p } }

-- ═════ 4. 变化：每个会变的东西一行，下一刻 = 这一刻 + 进来的 − 出去的 ═════
fun okBook:    set Book    { { q: Book    | q.outcome = Booked } }
fun okCancel:  set Cancel  { { q: Cancel  | q.outcome = Cancelled } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedInOk } }

fun nextSlot: set Booking { { e: Booking | e.num = plus[#Used, 1] } }
fun newBooking: set Booking { { e: nextSlot | some okBook } }
fun lateBooking: set Booking { { e: newBooking | e.relAt <= Clock.now } }   -- 订的时候释放时刻已过：订下就算签到
fun cancelledNow: set Booking { { b: Live | some q: okCancel | b in target[q.room, q.start] } }
fun checkedNow: set Booking { { b: Live | some q: okCheckIn | b in target[q.room, q.start] } }
fun releasedNow: set Booking { { b: Live - CheckedIn | some q: Tick | b.relAt <= plus[Clock.now, q.quarters] } }   -- 句 6

pred init { no Used and no Live and no Released and no CheckedIn and Clock.now = 0 }
fact step { always {
  Used' = Used + newBooking
  all q: okBook | nextSlot.broom = q.room and nextSlot.bstart = q.start and nextSlot.blen = q.hours and nextSlot.owner = q.who
  Live' = Live + newBooking - cancelledNow - releasedNow
  Released' = Released + releasedNow
  CheckedIn' = CheckedIn + checkedNow + lateBooking
  Clock.now' = (some Tick => plus[Clock.now, Tick.quarters] else Clock.now)
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
pred usedContiguous    { all b: Used | b.num <= #Used }
pred setsNested        { Live + Released in Used and no Live & Released and CheckedIn in Live }
pred usedWellFormed    { all b: Used | b.blen >= 1 and b.blen <= maxHours and b.bstart >= 0 }   -- 句 2
pred noDoubleBooking   { all disj b, c: Live | b.broom = c.broom implies no b.occ & c.occ }    -- 句 3
pred withinPerDay      { all b: Live | #{ c: Live | c.owner = b.owner and b.bstart in c.dayHours } <= perDay }  -- 句 4
pred noOverdueUnsigned { all b: Live - CheckedIn | b.relAt > Clock.now }                       -- 句 6：到点就放
pred releasedOnlyAfter { all b: Released | b.relAt <= Clock.now }                              -- 句 6：没到点不放
pred checkedInStarted  { all b: CheckedIn | b.startQ <= Clock.now }
pred clockNonNeg       { Clock.now >= 0 }

pred inv { usedContiguous and setsNested and usedWellFormed and noDoubleBooking and withinPerDay
           and noOverdueUnsigned and releasedOnlyAfter and checkedInStarted and clockNonNeg }
check usedContiguous_init    { init implies usedContiguous }          for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check usedContiguous_step    { inv implies after usedContiguous }     for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check setsNested_init        { init implies setsNested }              for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check setsNested_step        { inv implies after setsNested }         for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check usedWellFormed_init    { init implies usedWellFormed }          for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check usedWellFormed_step    { inv implies after usedWellFormed }     for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check noDoubleBooking_init   { init implies noDoubleBooking }         for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check noDoubleBooking_step   { inv implies after noDoubleBooking }    for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check withinPerDay_init      { init implies withinPerDay }            for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check withinPerDay_step      { inv implies after withinPerDay }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check noOverdueUnsigned_init { init implies noOverdueUnsigned }       for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check noOverdueUnsigned_step { inv implies after noOverdueUnsigned }  for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check releasedOnlyAfter_init { init implies releasedOnlyAfter }       for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check releasedOnlyAfter_step { inv implies after releasedOnlyAfter }  for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check checkedInStarted_init  { init implies checkedInStarted }        for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check checkedInStarted_step  { inv implies after checkedInStarted }   for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check clockNonNeg_init       { init implies clockNonNeg }             for 4 but 3 Person, 6 Int, 1 Request, 1 steps
check clockNonNeg_step       { inv implies after clockNonNeg }        for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，用自己的话数 ═════
pred unchanged { Used' = Used and Live' = Live and Released' = Released and CheckedIn' = CheckedIn and Clock.now' = Clock.now }
pred bookedEffect { all q: okBook | one (Used' - Used) and Used in Used' and Live' - Live = Used' - Used and Live in Live'
    and (some b: Used' - Used | b.broom = q.room and b.bstart = q.start and b.blen = q.hours and b.owner = q.who
         and (plus[mul[4, q.start], releaseQ] <= Clock.now => CheckedIn' = CheckedIn + b else CheckedIn' = CheckedIn))   -- 订的时候释放时刻已过：算签到
    and Released' = Released and Clock.now' = Clock.now }
pred cancelledEffect { all q: okCancel | some b: Live | b.broom = q.room and b.bstart = q.start
    and Live' = Live - b and Used' = Used and Released' = Released and CheckedIn' = CheckedIn and Clock.now' = Clock.now }
pred checkedInEffect { all q: okCheckIn | some b: Live - CheckedIn | b.broom = q.room and b.bstart = q.start and b.owner = q.who
    and CheckedIn' = CheckedIn + b and Live' = Live and Used' = Used and Released' = Released and Clock.now' = Clock.now }
pred tickedEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters] and Used' = Used and CheckedIn' = CheckedIn
    and (all b: Live | b not in Live' iff (b not in CheckedIn and b.relAt <= Clock.now'))
    and Live' in Live and Released' = Released + (Live - Live') }
pred refusalsChangeNothing { (some answer and no okBook + okCancel + okCheckIn) implies unchanged }
check bookedEffect_any          { inv implies bookedEffect }          for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check cancelledEffect_any       { inv implies cancelledEffect }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check checkedInEffect_any       { inv implies checkedInEffect }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check tickedEffect_any          { inv implies tickedEffect }          for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check refusalsChangeNothing_any { inv implies refusalsChangeNothing } for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的边界再说一遍（K7） ═════
-- 句 2：一次最多两个小时（正好两个小时不算超）
pred maxHoursBoundary { all q: Book | (q.hours > maxHours implies q.outcome != Booked) and (q.hours = maxHours implies q.outcome != TooLong) }
-- 句 3：同一间同一时段只能一个人
pred overlapRefused { all q: Book | (some b: Live | b.broom = q.room and q.start in b.occ) implies q.outcome != Booked }
-- 句 4：同一天已有两次，第三次订不到
pred thirdRefused { all q: Book | #{ b: Live | b.owner = q.who and q.start in b.dayHours } >= perDay implies q.outcome != Booked }
-- 句 5：开始之前可以取消（本人），正好开始那一刻起不能取消
pred cancelBeforeStart { all q: Cancel | all b: Live | (b.broom = q.room and b.bstart = q.start and b.owner = q.who) implies
    (Clock.now < b.startQ implies q.outcome = Cancelled) and (Clock.now >= b.startQ implies q.outcome = AlreadyStarted) }
-- 句 7：管理员可以取消任何人的（没开始的）预订
pred adminCancelsAny { all q: Cancel | all b: Live | (q.who in Admin and b.broom = q.room and b.bstart = q.start and Clock.now < b.startQ) implies q.outcome = Cancelled }
-- 句 6：开始后正好过了一刻钟还没签到，这一刻就放出来，别人可以接着订
pred releasedAtTheQuarter { all b: Live - CheckedIn | Clock.now' >= b.relAt implies (b not in Live' and b in Released') }
-- 句 8：本周被释放满三次，订不到
pred bannedRefused { all q: Book | #{ r: Released | r.owner = q.who and Clock.now in r.weekQ } >= banCount implies q.outcome != Booked }
check maxHoursBoundary_any     { inv implies maxHoursBoundary }     for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check overlapRefused_any       { inv implies overlapRefused }       for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check thirdRefused_any         { inv implies thirdRefused }         for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check cancelBeforeStart_any    { inv implies cancelBeforeStart }    for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check adminCancelsAny_any      { inv implies adminCancelsAny }      for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check releasedAtTheQuarter_any { inv implies releasedAtTheQuarter } for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check bannedRefused_any        { inv implies bannedRefused }        for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 回答记进 Reply；只有 run 带 scene，检查的反例里 Reply.given 是乱的。
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

run Book_Booked      { scene and eventually (some Book and Reply.given = Booked) }      for 5 but 3 Person, 6 Int, 1..3 steps
run Book_BadHours    { scene and eventually (some Book and Reply.given = BadHours) }    for 5 but 3 Person, 6 Int, 1..3 steps
run Book_TooLong     { scene and eventually (some Book and Reply.given = TooLong) }     for 5 but 3 Person, 6 Int, 1..3 steps
run Book_PastStart   { scene and eventually (some Book and Reply.given = PastStart) }   for 5 but 3 Person, 6 Int, 1..4 steps
run Book_Banned      { scene and eventually (some Book and Reply.given = Banned) }      for 5 but 3 Person, 6 Int, 6..6 steps   -- 订三次、过、再订
run Book_Taken       { scene and eventually (some Book and Reply.given = Taken) }       for 5 but 3 Person, 6 Int, 1..4 steps
run Book_OverDaily   { scene and eventually (some Book and Reply.given = OverDaily) }   for 5 but 3 Person, 6 Int, 1..5 steps
run Cancel_Cancelled      { scene and eventually (some Cancel and Reply.given = Cancelled) }      for 5 but 3 Person, 6 Int, 1..4 steps
run Cancel_NoSuchBooking  { scene and eventually (some Cancel and Reply.given = NoSuchBooking) }  for 5 but 3 Person, 6 Int, 1..4 steps
run Cancel_NotYours       { scene and eventually (some Cancel and Reply.given = NotYours) }       for 5 but 3 Person, 6 Int, 1..4 steps
run Cancel_AlreadyStarted { scene and eventually (some Cancel and Reply.given = AlreadyStarted) } for 5 but 3 Person, 6 Int, 1..4 steps
run CheckIn_CheckedInOk      { scene and eventually (some CheckIn and Reply.given = CheckedInOk) }      for 5 but 3 Person, 6 Int, 1..4 steps
run CheckIn_NoSuchBooking    { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) }    for 5 but 3 Person, 6 Int, 1..4 steps
run CheckIn_NotYours         { scene and eventually (some CheckIn and Reply.given = NotYours) }         for 5 but 3 Person, 6 Int, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 5 but 3 Person, 6 Int,  4..4 steps   -- 过、开始后订（订下算签到）、签到
run CheckIn_TooEarly         { scene and eventually (some CheckIn and Reply.given = TooEarly) }         for 5 but 3 Person, 6 Int, 1..4 steps
run Tick_                    { scene and eventually some Tick }                                          for 5 but 3 Person, 6 Int, 1..3 steps
-- 句 6 的场景：没签到被放出来，别人接着订同一个时段（订在开始之后，订下就算签到）
run releasedThenRebooked { scene and eventually (some q: Book | Reply.given = Booked and (some r: Released | r.bstart = q.start and r.broom = q.room and r.owner != q.who)) } for 5 but 3 Person, 6 Int, 1..5 steps

-- 几条拒绝同时成立时答哪个（K7）：先后是写模型的人定的，两两的 run 钉住答的是先说的那个；先后一改，这条 run 就走不到。
fun bookHolds[q: Book]: set Outcome {
  (q.hours < 1 => BadHours else none) + (q.hours > maxHours => TooLong else none)
  + (hourOver[q.start] => PastStart else none) + (banned[q.who] => Banned else none)
  + (takenBy[q.room, q.start, q.hours] => Taken else none) + (dayFull[q.who, q.start] => OverDaily else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
-- 时长 ≤ 0 和超时长、和被占了（时长 ≤ 0 占不到任何整点）按定义互斥：用合法状态证
check BadHours_TooLong_never { inv implies not (some q: Book | BadHours + TooLong in bookHolds[q]) } for 4 but 3 Person, 6 Int, 1 Request, 2 steps
check BadHours_Taken_never   { inv implies not (some q: Book | BadHours + Taken in bookHolds[q]) }   for 4 but 3 Person, 6 Int, 1 Request, 2 steps
run Book_BadHours_PastStart  { scene and eventually (bookBoth[BadHours + PastStart] and Reply.given = BadHours) }  for 5 but 3 Person, 6 Int, 3..3 steps   -- 过、订
run Book_BadHours_Banned     { scene and eventually (bookBoth[BadHours + Banned] and Reply.given = BadHours) }     for 5 but 3 Person, 6 Int, 6..6 steps   -- 订三次、过、订
run Book_BadHours_OverDaily  { scene and eventually (bookBoth[BadHours + OverDaily] and Reply.given = BadHours) }  for 5 but 3 Person, 6 Int, 4..4 steps   -- 订两次、订
run Book_TooLong_PastStart   { scene and eventually (bookBoth[TooLong + PastStart] and Reply.given = TooLong) }    for 5 but 3 Person, 6 Int, 3..3 steps
run Book_TooLong_Banned      { scene and eventually (bookBoth[TooLong + Banned] and Reply.given = TooLong) }       for 5 but 3 Person, 6 Int, 6..6 steps
run Book_TooLong_Taken       { scene and eventually (bookBoth[TooLong + Taken] and Reply.given = TooLong) }        for 5 but 3 Person, 6 Int, 3..3 steps
run Book_TooLong_OverDaily   { scene and eventually (bookBoth[TooLong + OverDaily] and Reply.given = TooLong) }    for 5 but 3 Person, 6 Int, 4..4 steps
run Book_PastStart_Banned    { scene and eventually (bookBoth[PastStart + Banned] and Reply.given = PastStart) }   for 5 but 3 Person, 6 Int, 6..6 steps
run Book_PastStart_Taken     { scene and eventually (bookBoth[PastStart + Taken] and Reply.given = PastStart) }    for 5 but 3 Person, 6 Int, 5..5 steps   -- 过、开始后订、过、订
run Book_PastStart_OverDaily { scene and eventually (bookBoth[PastStart + OverDaily] and Reply.given = PastStart) } for 5 but 3 Person, 6 Int, 6..6 steps   -- 过、订两次、过、订
run Book_Banned_Taken        { scene and eventually (bookBoth[Banned + Taken] and Reply.given = Banned) }          for 5 but 3 Person, 6 Int, 7..7 steps   -- 订三次、别人订、过、订
-- 这一条不给骨架 5 分钟跑不出来（照“跑得慢”给请求骨架：同一个人订五次、过、再订；数和房间由求解器补）
pred bookBy[p: Person] { some q: Book | q.who = p }
pred bannedDailySkeleton { some p: Person | bookBy[p] and after (bookBy[p] and after (bookBy[p] and after (bookBy[p]
    and after (bookBy[p] and after (some Tick and after (bookBy[p] and bookBoth[Banned + OverDaily])))))) }
run Book_Banned_OverDaily    { scene and bannedDailySkeleton and eventually (bookBoth[Banned + OverDaily] and Reply.given = Banned) } for 5 but 3 Person, 6 Int, 8..8 steps   -- 订三次、下周订两次、过、订（被拒的订不占空位，5 个够）
run Book_Taken_OverDaily     { scene and eventually (bookBoth[Taken + OverDaily] and Reply.given = Taken) }        for 5 but 3 Person, 6 Int, 4..4 steps

-- 取消：没有这个预订和另两条按定义互斥，不配对
pred cancelBoth { some q: Cancel | some b: target[q.room, q.start] | q.who not in Admin and b.owner != q.who and Clock.now >= b.startQ }
run Cancel_NotYours_AlreadyStarted { scene and eventually (cancelBoth and Reply.given = NotYours) } for 5 but 3 Person, 6 Int, 3..3 steps   -- 订、别人取消
-- 签到：没有这个预订和另几条按定义互斥，不配对
fun checkInHolds[q: CheckIn]: set Outcome {
  ((some b: target[q.room, q.start] | b.owner != q.who) => NotYours else none)
  + ((some target[q.room, q.start] & CheckedIn) => AlreadyCheckedIn else none)
  + ((some b: target[q.room, q.start] | Clock.now < b.startQ) => TooEarly else none)
}
pred checkInBoth[c: set Outcome] { some q: CheckIn | checkInHolds[q] = c }
run CheckIn_NotYours_AlreadyCheckedIn { scene and eventually (checkInBoth[NotYours + AlreadyCheckedIn] and Reply.given = NotYours) } for 5 but 3 Person, 6 Int, 4..4 steps
run CheckIn_NotYours_TooEarly         { scene and eventually (checkInBoth[NotYours + TooEarly] and Reply.given = NotYours) }         for 5 but 3 Person, 6 Int, 3..3 steps
check AlreadyCheckedIn_TooEarly_never { inv implies not (some q: CheckIn | AlreadyCheckedIn + TooEarly in checkInHolds[q]) } for 4 but 3 Person, 6 Int, 1 Request, 2 steps

-- 句 8 的场景：本周被释放满三次的人，到下周又能订到
run banLiftedNextWeek { scene and eventually (some q: Book | Reply.given = Booked
    and #{ r: Released | r.owner = q.who } >= banCount and not banned[q.who]) } for 5 but 3 Person, 6 Int, 6..6 steps   -- 订三次、过到下周、订
