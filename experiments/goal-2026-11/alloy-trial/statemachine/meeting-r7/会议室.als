-- 会议室预订。状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 时间是整数，单位一刻钟；第 h 个整点是 4h。
-- 没建模：存文件、重启不丢（第 12 句，模型里的状态本来就不丢）；并发（一刻最多一个请求）；
--          审批（第 11 句：订了就是订了，没有任何待批状态）；人数（第 9 句，人数由命令的个数给）。
-- 没查的（检查只在这些范围里成立）：
--   【脚手架】常数填小了：一天 3 个整点、一周 2 天（原文 24、7）；整数 6 位（时间最多到第 31 刻，第二周只走到开头）。
--   一周按整点算（weekH），最大的派生数是一周的整点数，不是刻数。
--   【脚手架】订进去的内容不越界（noWrap，fact world 和 environment）；空位个数就是能订成的次数上限（命令里 Slot 的个数）。
--   检查：3 个空位、3 个人、1 个请求；bannedAtThree 用 4 个。run：3 到 5 个空位。
--   Book_Banned_DailyLimit、banLiftsNextWeek 两条 run 给了请求骨架（谁、开始的整点、过几刻钟写定）。

-- 能填的常数。原文的数写在注释里；这里填小的是【脚手架】，让几步之内走得到边界。
fun hoursPerDay: Int { 3 }      -- 原文 24
fun daysPerWeek: Int { 2 }      -- 原文 7
fun maxHours: Int { 2 }         -- 第 2 句
fun perDay: Int { 2 }           -- 第 4 句
fun releaseQuarters: Int { 1 }  -- 第 6 句，一刻钟
fun banCount: Int { 3 }         -- 第 8 句
fun hoursPerWeek: Int { mul[hoursPerDay, daysPerWeek] }

-- ═════ 1. 名词和状态 ═════
abstract sig Room {}
one sig Big, Small, Phone extends Room {}          -- 第 1 句：就这三间
sig Person {}
sig Admin in Person {}                             -- 管理员，世界给定

-- 预订是一排备好的空位（S4）：号和内容是静态的，用过的在 Made 里。
sig Slot {
  num: one Int,
  broom: one Room, bstart: one Int, blen: one Int, owner: one Person,   -- 房间、开始（整点）、时长（小时）、谁
  madeAt: one Int,                                 -- 订下的那一刻（刻）
  -- 下面几样由上面的内容算定一次（S5），写在 fact world
  qstart: one Int,                                 -- 开始的那一刻 = 4·bstart
  due: one Int,                                    -- 到这一刻还没签到就释放 = max(开始, 订下) + 释放刻数
  occ: set Int,                                    -- 占的整点
  sameDay: set Int,                                -- 和开始同一天的整点
  weekH: set Int                                   -- 和开始同一周的整点
}
var sig Made in Slot {}                            -- 订下过的
var sig Dropped in Slot {}                         -- 取消了的
var sig Arrived in Slot {}                         -- 签到了的
one sig Clock { var now: one Int }

-- 不会越界：开始乘 4、开始加时长、释放时刻都不绕回
pred noWrap[s: Int, h: Int, m: Int] {
  div[mul[4, s], 4] = s
  plus[s, h] > s
  let mx = (m > mul[4, s] => m else mul[4, s]) | plus[mx, releaseQuarters] > mx
}

fact world {
  all s: Slot | s.num >= 1 and s.num <= #Slot
  all disj s, t: Slot | s.num != t.num
  all s: Slot | noWrap[s.bstart, s.blen, s.madeAt]                   -- 【脚手架】没用的空位内容也不越界
  all s: Slot {
    s.qstart = mul[4, s.bstart]
    s.due = plus[(s.madeAt > s.qstart => s.madeAt else s.qstart), releaseQuarters]
    s.occ = { x: Int | x >= s.bstart and minus[x, s.bstart] < s.blen }
    let d0 = mul[div[s.bstart, hoursPerDay], hoursPerDay] |
      s.sameDay = { x: Int | x >= d0 and minus[x, d0] < hoursPerDay }
    let w0 = mul[div[s.bstart, hoursPerWeek], hoursPerWeek] |
      s.weekH = { x: Int | x >= w0 and minus[x, w0] < hoursPerWeek }
  }
}

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                        -- 命令里 Request 的个数要 ≥ 种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

fact environment { always {
  lone Request                                                      -- 一刻最多来一个，也可以一个都不来
  all q: Tick | q.quarters > 0
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now             -- 【脚手架】别让时间绕回去
  all q: okBook | noWrap[q.start, q.hours, Clock.now]               -- 【脚手架】只挡会办成的：内容越界的订不进空位
  some okBook implies some Slot - Made                              -- 【脚手架】空位够用（只挡会办成的）
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, Taken, DailyLimit, TooLong, Banned, BadLength, InPast,
        Cancelled, Started, NoBooking, NotYours,
        CheckedIn, TooEarly, AlreadyIn extends Outcome {}

fun curHour: Int { div[Clock.now, 4] }                               -- 现在在第几个整点里
-- 被释放的：订了、没取消、没签到、到了释放时刻（S2：算出来，不存）
fun released: set Slot { { b: Made - Dropped - Arrived | Clock.now >= b.due } }
-- 现在算数的预订（没取消、没释放；过去的也算）
fun live: set Slot { Made - Dropped - released }
fun bookingTable: Room -> Int -> Int -> Person {
  { r: Room, s: Int, h: Int, p: Person | some b: live | b.broom = r and b.bstart = s and b.blen = h and b.owner = p }
}

pred overlaps[b: Slot, s: Int, h: Int] { s in b.occ or (b.bstart >= s and minus[b.bstart, s] < h) }
pred taken[r: Room, s: Int, h: Int]     { some b: live | b.broom = r and overlaps[b, s, h] }
fun strikes[p: Person]: set Slot        { { b: released | b.owner = p and curHour in b.weekH } }   -- 这一周被释放过的
pred banned[p: Person]                  { #strikes[p] >= banCount }
pred dayFull[p: Person, s: Int]         { #{ b: live | b.owner = p and s in b.sameDay } >= perDay }
fun target[r: Room, s: Int]: set Slot   { { b: live | b.broom = r and b.bstart = s } }
pred mayCancel[p: Person, b: Slot]      { p = b.owner or p in Admin }

-- 几条同时成立时先说哪个：原文没有定，次序是写模型的人定的（见 问题.md）
fun Book.outcome: one Outcome {
  this.hours <= 0 => BadLength else
  this.hours > maxHours => TooLong else
  this.start < curHour => InPast else                               -- 开始的那个整点已经过完了
  banned[this.who] => Banned else
  dayFull[this.who, this.start] => DailyLimit else
  taken[this.room, this.start, this.hours] => Taken else Booked
}
fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoBooking else
  not mayCancel[this.who, target[this.room, this.start]] => NotYours else
  Clock.now >= target[this.room, this.start].qstart => Started else Cancelled
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoBooking else
  this.who != target[this.room, this.start].owner => NotYours else
  Clock.now < target[this.room, this.start].qstart => TooEarly else
  target[this.room, this.start] in Arrived => AlreadyIn else CheckedIn
}

-- ═════ 4. 变化：每个会变的东西一行 ═════
fun okBook: set Book       { { q: Book | q.outcome = Booked } }
fun okCancel: set Cancel   { { q: Cancel | q.outcome = Cancelled } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn } }
fun nextSlot: set Slot     { { s: Slot | s.num = plus[#Made, 1] } }

pred init { no Made and no Dropped and no Arrived and Clock.now = 0 }
fact step { always {
  Made' = Made + { s: nextSlot | some okBook }
  all q: okBook | nextSlot.broom = q.room and nextSlot.bstart = q.start and nextSlot.blen = q.hours
                  and nextSlot.owner = q.who and nextSlot.madeAt = Clock.now
  Dropped' = Dropped + { b: Slot | some q: okCancel | b in target[q.room, q.start] }
  Arrived' = Arrived + { b: Slot | some q: okCheckIn | b in target[q.room, q.start] }
  Clock.now' = (some Tick => plus[Clock.now, Tick.quarters] else Clock.now)
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
-- 按构造成立、不写检查的（K8）：每种请求只有判定里列的几种回答；被释放的、算数的预订都是算出来的，
-- 所以“释放了就不在预订表里”“过一次时间跨过几个释放时刻都放出来”按定义成立；空位内容写进去不再变（内容是静态的）。
pred clockNonNeg      { Clock.now >= 0 }
pred madeContiguous   { all b: Made | b.num <= #Made }
pred madeShape        { all b: Made | b.blen >= 1 and b.blen <= maxHours }
pred madeInPast       { all b: Made | b.madeAt >= 0 and b.madeAt <= Clock.now and div[b.madeAt, 4] <= b.bstart }   -- 订的时候开始的整点还没过完
pred marksOnMade      { Dropped + Arrived in Made }
pred arrivedStarted   { all b: Arrived | b.qstart <= Clock.now }
pred droppedNotArrived { no Dropped & Arrived }
pred noOverlap        { all disj b, c: live | b.broom = c.broom implies no b.occ & c.occ }          -- 第 3 句
-- 下面两条是 releasedAtQuarter 出了反例后照 K2 补的：同一间重叠的两条预订，后订的那条只能在前一条被释放之后订
pred madeOrdered      { all b, c: Made | b.num < c.num implies b.madeAt <= c.madeAt }
pred reusedAfterRelease { all disj b, c: Made - Dropped | (b.broom = c.broom and some b.occ & c.occ and b.num < c.num)
                            implies (b not in Arrived and b.due <= c.madeAt) }
pred withinDaily      { all b: live | #{ c: live | c.owner = b.owner and b.bstart in c.sameDay } <= perDay }   -- 第 4 句

pred inv { clockNonNeg and madeContiguous and madeShape and madeInPast and marksOnMade
           and arrivedStarted and droppedNotArrived and noOverlap and withinDaily
           and madeOrdered and reusedAfterRelease }
check clockNonNeg_init       { init implies clockNonNeg }            for 3 but 6 Int, 1 Request, 1 steps
check clockNonNeg_step       { inv implies after clockNonNeg }       for 3 but 6 Int, 1 Request, 2 steps
check madeContiguous_init    { init implies madeContiguous }         for 3 but 6 Int, 1 Request, 1 steps
check madeContiguous_step    { inv implies after madeContiguous }    for 3 but 6 Int, 1 Request, 2 steps
check madeShape_init         { init implies madeShape }              for 3 but 6 Int, 1 Request, 1 steps
check madeShape_step         { inv implies after madeShape }         for 3 but 6 Int, 1 Request, 2 steps
check madeInPast_init        { init implies madeInPast }             for 3 but 6 Int, 1 Request, 1 steps
check madeInPast_step        { inv implies after madeInPast }        for 3 but 6 Int, 1 Request, 2 steps
check marksOnMade_init       { init implies marksOnMade }            for 3 but 6 Int, 1 Request, 1 steps
check marksOnMade_step       { inv implies after marksOnMade }       for 3 but 6 Int, 1 Request, 2 steps
check arrivedStarted_init    { init implies arrivedStarted }         for 3 but 6 Int, 1 Request, 1 steps
check arrivedStarted_step    { inv implies after arrivedStarted }    for 3 but 6 Int, 1 Request, 2 steps
check droppedNotArrived_init { init implies droppedNotArrived }      for 3 but 6 Int, 1 Request, 1 steps
check droppedNotArrived_step { inv implies after droppedNotArrived } for 3 but 6 Int, 1 Request, 2 steps
check noOverlap_init         { init implies noOverlap }              for 3 but 6 Int, 1 Request, 1 steps
check noOverlap_step         { inv implies after noOverlap }         for 3 but 6 Int, 1 Request, 2 steps
check withinDaily_init       { init implies withinDaily }            for 3 but 6 Int, 1 Request, 1 steps
check withinDaily_step       { inv implies after withinDaily }       for 3 but 6 Int, 1 Request, 2 steps

check madeOrdered_init       { init implies madeOrdered }            for 3 but 6 Int, 1 Request, 1 steps
check madeOrdered_step       { inv implies after madeOrdered }       for 3 but 6 Int, 1 Request, 2 steps
check reusedAfterRelease_init { init implies reusedAfterRelease }    for 3 but 6 Int, 1 Request, 1 steps
check reusedAfterRelease_step { inv implies after reusedAfterRelease } for 3 but 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，说它改了什么、别的都没动 ═════
pred unchanged { Made' = Made and Dropped' = Dropped and Arrived' = Arrived and Clock.now' = Clock.now }
fun refusals: set Outcome { Taken + DailyLimit + TooLong + Banned + BadLength + InPast + Started + NoBooking + NotYours + TooEarly + AlreadyIn }
pred bookedEffect { all q: okBook | some r: Room, s, h: Int, p: Person | r = q.room and s = q.start and h = q.hours and p = q.who and
                      #Made' = plus[#Made, 1] and Dropped' = Dropped and Arrived' = Arrived and Clock.now' = Clock.now
                      and (some b: Made' - Made | b.broom = r and b.bstart = s and b.blen = h and b.owner = p and b.madeAt = Clock.now)
                      and after (r -> s -> h -> p in bookingTable) }
pred cancelledEffect { all q: okCancel | some r: Room, s: Int | r = q.room and s = q.start and
                      Made' = Made and Arrived' = Arrived and Clock.now' = Clock.now
                      and (one b: Dropped' - Dropped | b.broom = r and b.bstart = s)
                      and after (no r.bookingTable[s]) }
pred checkedInEffect { all q: okCheckIn | some r: Room, s: Int, p: Person | r = q.room and s = q.start and p = q.who and
                      Made' = Made and Dropped' = Dropped and Clock.now' = Clock.now
                      and (one b: Arrived' - Arrived | b.broom = r and b.bstart = s and b.owner = p) }
pred tickedEffect { all q: Tick | Clock.now' = plus[Clock.now, q.quarters] and Made' = Made and Dropped' = Dropped and Arrived' = Arrived }
pred refusedChangesNothing { some answer & refusals implies unchanged }
check bookedEffect_any          { inv implies bookedEffect }          for 3 but 6 Int, 1 Request, 2 steps
check cancelledEffect_any       { inv implies cancelledEffect }       for 3 but 6 Int, 1 Request, 2 steps
check checkedInEffect_any       { inv implies checkedInEffect }       for 3 but 6 Int, 1 Request, 2 steps
check tickedEffect_any          { inv implies tickedEffect }          for 3 but 6 Int, 1 Request, 2 steps
check refusedChangesNothing_any { inv implies refusedChangesNothing } for 3 but 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的先后和边界再说一遍（K7） ═════
-- 有哪个算数的预订在这间房、这个整点开始
pred liveAt[b: Slot, r: Room, s: Int] { b in Made - Dropped and not (b not in Arrived and Clock.now >= b.due) and b.broom = r and b.bstart = s }
pred validBook[q: Book] { q.hours >= 1 and q.hours <= maxHours and q.start >= curHour }
-- 第 2 句：正好两小时能订，多一小时超时长
pred maxHoursBoundary { all q: Book | (q.hours = maxHours implies q.outcome != TooLong) and (q.hours > maxHours implies q.outcome = TooLong) }
-- 第 3 句：同一间同一个整点已有算数的预订，订不到
pred sameHourTaken { all q: Book | (some b: Slot | liveAt[b, q.room, q.start]) implies q.outcome != Booked }
-- 第 4 句：这一天已有两次，第三次超次数（请求本身合规、没被禁订时）
pred thirdOfDayRefused { all q: Book | (validBook[q] and #strikes[q.who] < banCount
                           and #{ b: live | b.owner = q.who and q.start in b.sameDay } = perDay) implies q.outcome = DailyLimit }
-- 第 5 句：开始之前可以取消（本人）；开始了不能
pred cancelBeforeStart { all q: Cancel | all b: Slot | (liveAt[b, q.room, q.start] and q.who = b.owner) implies
                           (Clock.now < b.qstart implies q.outcome = Cancelled) and (Clock.now >= b.qstart implies q.outcome = Started) }
-- 第 7 句：管理员能取消任何人还没开始的预订
pred adminCancelsAny { all q: Cancel | all b: Slot | (liveAt[b, q.room, q.start] and q.who in Admin and Clock.now < b.qstart) implies q.outcome = Cancelled }
-- 第 6 句：开始后不到一刻钟还在；正好一刻钟没签到就放出来，别人能订
pred notReleasedBeforeQuarter { all b: Made - Dropped - Arrived | (b.madeAt <= b.qstart and Clock.now >= b.qstart and minus[Clock.now, b.qstart] < releaseQuarters)
                                   implies b.broom -> b.bstart -> b.blen -> b.owner in bookingTable }
pred releasedAtQuarter { all b: Made - Dropped - Arrived | (b.madeAt <= b.qstart and Clock.now = plus[b.qstart, releaseQuarters]
                             and no c: Made - b | c.broom = b.broom and some c.occ & b.occ)   -- 没被别人（或自己）接着订
                            implies b.broom -> b.bstart -> b.blen -> b.owner not in bookingTable }
-- 第 8 句：这一周被释放满三次，订不了（时长合规时）
pred bannedAtThree { all q: Book | (q.hours >= 1 and q.hours <= maxHours and q.start >= curHour and
                       #{ b: Made - Dropped - Arrived | b.owner = q.who and Clock.now >= b.due and curHour in b.weekH } >= banCount)
                       implies q.outcome = Banned }
pred notBannedBelow { all q: Book | (q.hours >= 1 and q.hours <= maxHours and q.start >= curHour and
                       #{ b: Made - Dropped - Arrived | b.owner = q.who and Clock.now >= b.due and curHour in b.weekH } < banCount)
                       implies q.outcome != Banned }
pred secondOfDayAllowed { all q: Book | #{ b: live | b.owner = q.who and q.start in b.sameDay } < perDay implies q.outcome != DailyLimit }
check maxHoursBoundary_any         { inv implies maxHoursBoundary }         for 3 but 6 Int, 1 Request, 2 steps
check sameHourTaken_any            { inv implies sameHourTaken }            for 3 but 6 Int, 1 Request, 2 steps
check thirdOfDayRefused_any        { inv implies thirdOfDayRefused }        for 3 but 6 Int, 1 Request, 2 steps
check cancelBeforeStart_any        { inv implies cancelBeforeStart }        for 3 but 6 Int, 1 Request, 2 steps
check adminCancelsAny_any          { inv implies adminCancelsAny }          for 3 but 6 Int, 1 Request, 2 steps
check notReleasedBeforeQuarter_any { inv implies notReleasedBeforeQuarter } for 3 but 6 Int, 1 Request, 2 steps
check releasedAtQuarter_any        { inv implies releasedAtQuarter }        for 3 but 6 Int, 1 Request, 2 steps
check bannedAtThree_any            { inv implies bannedAtThree }            for 4 but 6 Int, 1 Request, 2 steps
check notBannedBelow_any           { inv implies notBannedBelow }           for 4 but 6 Int, 1 Request, 2 steps
check secondOfDayAllowed_any       { inv implies secondOfDayAllowed }       for 3 but 6 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 要给人看、给驱动用的序列，用 scene 把回答记进 Reply；检查不带它，检查的反例里 Reply.given 不要看。
one sig Reply { var given: lone Outcome }
fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
pred scene { init and always Reply.given = answer }
-- 请求骨架：第几步来什么、谁来
pred bookAt[p: Person, s: Int] { some q: Book | q.who = p and q.start = s }
pred tickBy[n: Int] { some q: Tick | q.quarters = n }

run Book_Booked { scene and eventually (some Book and Reply.given = Booked) } for 3 but 6 Int, 4 Request, 1..3 steps
run Book_Taken { scene and eventually (some Book and Reply.given = Taken) } for 3 but 6 Int, 4 Request, 1..4 steps
run Book_DailyLimit { scene and eventually (some Book and Reply.given = DailyLimit) } for 3 but 6 Int, 4 Request, 4..4 steps  -- 订两次再订第三次
run Book_TooLong { scene and eventually (some Book and Reply.given = TooLong) } for 3 but 6 Int, 4 Request, 1..3 steps
run Book_Banned { scene and eventually (some Book and Reply.given = Banned) } for 3 but 6 Int, 4 Request, 6..6 steps  -- 订三次、过到全部释放、再订
run Book_BadLength { scene and eventually (some Book and Reply.given = BadLength) } for 3 but 6 Int, 4 Request, 1..3 steps
run Book_InPast { scene and eventually (some Book and Reply.given = InPast) } for 3 but 6 Int, 4 Request, 1..4 steps
run Cancel_Cancelled { scene and eventually (some Cancel and Reply.given = Cancelled) } for 3 but 6 Int, 4 Request, 1..4 steps
run Cancel_Started { scene and eventually (some Cancel and Reply.given = Started) } for 3 but 6 Int, 4 Request, 1..4 steps
run Cancel_NoBooking { scene and eventually (some Cancel and Reply.given = NoBooking) } for 3 but 6 Int, 4 Request, 1..3 steps
run Cancel_NotYours { scene and eventually (some Cancel and Reply.given = NotYours) } for 3 but 6 Int, 4 Request, 1..4 steps
run CheckIn_CheckedIn { scene and eventually (some CheckIn and Reply.given = CheckedIn) } for 3 but 6 Int, 4 Request, 1..4 steps
run CheckIn_TooEarly { scene and eventually (some CheckIn and Reply.given = TooEarly) } for 3 but 6 Int, 4 Request, 1..4 steps
run CheckIn_AlreadyIn { scene and eventually (some CheckIn and Reply.given = AlreadyIn) } for 3 but 6 Int, 4 Request, 1..5 steps
run CheckIn_NoBooking { scene and eventually (some CheckIn and Reply.given = NoBooking) } for 3 but 6 Int, 4 Request, 1..3 steps
run CheckIn_NotYours { scene and eventually (some CheckIn and Reply.given = NotYours) } for 3 but 6 Int, 4 Request, 1..4 steps
run Tick_ { scene and eventually (some Tick) } for 3 but 6 Int, 4 Request, 1..3 steps

-- 第 6 句：A 订了没来，过了一刻钟释放，B 接着订同一间同一个整点，B 能签到，B 没被记一次释放
run rebookAfterRelease {
  scene and some disj a, b: Person, r: Room, s: Int |
    eventually (some q: Book | q.who = a and q.room = r and q.start = s and Reply.given = Booked and
      after eventually (some q2: Book | q2.who = b and q2.room = r and q2.start = s and Reply.given = Booked and
        after eventually (some q3: CheckIn | q3.who = b and q3.room = r and q3.start = s and Reply.given = CheckedIn
                          and no strikes[b] and (some h: Int | r -> s -> h -> b in bookingTable))))
} for 3 but 6 Int, 4 Request, 5..5 steps  -- 订、过、订、签到
-- 第 8 句：被禁订的人到下一周又能订（要 9 步，照 Book_Banned_DailyLimit 给骨架）
run banLiftsNextWeek { scene and some p: Person |
  bookAt[p, 0] and after (bookAt[p, 1] and after (tickBy[1] and after (bookAt[p, 2] and after (tickBy[8]
  and after ((some q: Book | q.who = p and Reply.given = Banned) and after (tickBy[15]
  and after (some q: Book | q.who = p and q.start >= hoursPerWeek and Reply.given = Booked)))))))
} for 3 but 4 Slot, 6 Int, 4 Request, 9..9 steps  -- 订 0、1 点，过 1 刻，订 2 点，过到第 9 刻（三次释放），被拒，过到第 24 刻（第二周），订到

-- 订的拒绝两条同时成立时答哪个（次序是写模型的人定的，相邻两条配一条）
fun bookHolds[q: Book]: set Outcome {
  (q.hours <= 0 => BadLength else none) + (q.hours > maxHours => TooLong else none)
  + (q.start < curHour => InPast else none) + (banned[q.who] => Banned else none)
  + (dayFull[q.who, q.start] => DailyLimit else none) + (taken[q.room, q.start, q.hours] => Taken else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
-- 时长不对和超时长不可能同时成立（≤0 和 >最长），照 K3 证明，改配下一条
check BadLength_TooLong_never { inv implies not (some q: Book | BadLength + TooLong in bookHolds[q]) } for 3 but 6 Int, 1 Request, 2 steps
run Book_BadLength_InPast  { scene and eventually (bookBoth[BadLength + InPast] and Reply.given = BadLength) } for 3 but 6 Int, 4 Request, 1..3 steps
run Book_TooLong_InPast    { scene and eventually (bookBoth[TooLong + InPast] and Reply.given = TooLong) }     for 3 but 6 Int, 4 Request, 1..3 steps
run Book_InPast_Banned     { scene and eventually (bookBoth[InPast + Banned] and Reply.given = InPast) }       for 3 but 6 Int, 4 Request, 6..6 steps
-- 这一条要 9 步，不带骨架 570 秒没跑完；照“跑得慢”给请求骨架：谁、开始的整点、过几刻钟写定，房间和其余由求解器补
run Book_Banned_DailyLimit { scene and some p: Person |
  bookAt[p, 0] and after (bookAt[p, 1] and after (tickBy[1] and after (bookAt[p, 2] and after (bookAt[p, 3]
  and after (bookAt[p, 4] and after (tickBy[8] and after (bookBoth[Banned + DailyLimit] and Reply.given = Banned)))))))
} for 3 but 5 Slot, 6 Int, 4 Request, 9..9 steps  -- 订 0、1 点，过 1 刻，订 2、3、4 点，过到第 9 刻（0、1、2 点都释放），再订第二天
run Book_DailyLimit_Taken  { scene and eventually (bookBoth[DailyLimit + Taken] and Reply.given = DailyLimit) } for 3 but 6 Int, 4 Request, 4..4 steps

-- 取消、签到：找不到预订和别的拒绝按定义互斥（别的都要先有那个预订），不配对
fun cancelHolds[q: Cancel]: set Outcome {
  (some target[q.room, q.start] and not mayCancel[q.who, target[q.room, q.start]] => NotYours else none)
  + (some target[q.room, q.start] and Clock.now >= target[q.room, q.start].qstart => Started else none)
}
run Cancel_NotYours_Started { scene and eventually ((some q: Cancel | cancelHolds[q] = NotYours + Started) and Reply.given = NotYours) } for 3 but 6 Int, 4 Request, 1..4 steps
fun checkInHolds[q: CheckIn]: set Outcome {
  (some target[q.room, q.start] and q.who != target[q.room, q.start].owner => NotYours else none)
  + (some target[q.room, q.start] and Clock.now < target[q.room, q.start].qstart => TooEarly else none)
  + (some target[q.room, q.start] and target[q.room, q.start] in Arrived => AlreadyIn else none)
}
run CheckIn_NotYours_TooEarly { scene and eventually ((some q: CheckIn | checkInHolds[q] = NotYours + TooEarly) and Reply.given = NotYours) } for 3 but 6 Int, 4 Request, 1..4 steps
-- 签到了的一定已经开始，太早和已签到不可能同时成立；照 K3 证明，改配下一条
check TooEarly_AlreadyIn_never { inv implies not (some q: CheckIn | TooEarly + AlreadyIn in checkInHolds[q]) } for 3 but 6 Int, 1 Request, 2 steps
run CheckIn_NotYours_AlreadyIn { scene and eventually ((some q: CheckIn | checkInHolds[q] = NotYours + AlreadyIn) and Reply.given = NotYours) } for 3 but 6 Int, 4 Request, 1..5 steps
