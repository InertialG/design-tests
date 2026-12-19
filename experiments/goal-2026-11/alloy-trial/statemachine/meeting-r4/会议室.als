-- 会议室预订。照 rules.md 写：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 讨论原文 讨论.md，对外接口 接口.md。
-- 时间单位是一刻钟（Clock.now）；“开始”是第几个整点（小时号），时长是小时。换算在 fact world 里给每个空位算一次（S5）。
-- 没建模：数据存文件、重启不丢（第 12 句，存储层的事，这里状态本来就不丢）；审批（第 11 句：没有审批，订到即生效）；
--         同一刻多个请求（一刻最多一个）；人数（第 9 句，只影响个数，不影响规则）。
-- 没查的（检查只在这些范围里成立）：3 个人、4 个空位、6 位整数；常数填的小数（一天 3 个整点、一周 2 天、禁订 2 次）；
--   环境里的【脚手架】：空位用完时“订”来不了；钟、开始换成刻钟、开始加时长不绕回（整数位数决定能订多远）。

-- 能填的常数。原文的数写在注释里；模型里填小的，让几步之内走得到边界（E6）。
fun hoursPerDay: Int { 3 }        -- 【脚手架】原文 24；要大于一次最长的小时数
fun daysPerWeek: Int { 2 }        -- 【脚手架】原文 7；一周至少两天
fun maxHours: Int { 2 }           -- 第 2 句：一次最多两个小时
fun perDay: Int { 2 }             -- 第 4 句：每人同一天最多订两次
fun releaseQuarters: Int { 1 }    -- 第 6 句：开始后过一刻钟没签到就释放
fun banCount: Int { 2 }           -- 【脚手架】原文 3（第 8 句）；填 2 让禁订的场景短一些
fun quartersPerHour: Int { 4 }    -- 时间单位是一刻钟，固定

-- ═════ 1. 名词和状态 ═════
abstract sig Room {}
one sig Big, Small, Phone extends Room {}      -- 第 1 句：就三间，写死
sig Person {}
sig Admin in Person {}                         -- 管理员，世界给定，不变（第 7 句）

-- 预订是一排备好的空位（S4）：号、内容都是静态的；写进去的在 Used 里。
sig Slot {
  num: one Int,                 -- 空位的号，正好 1..#Slot
  room: one Room, bstart: one Int, blen: one Int, owner: one Person,   -- 订的内容：房间、开始的整点、几小时、谁
  at: one Int,                  -- 订下的那一刻（刻钟），写进去时等于当时的钟
  -- 下面几样由上面几样在 fact world 里算一次（S5），不在判定里做算术
  occ: set Int,                 -- 占的整点：bstart .. bstart+blen-1
  sq: one Int,                  -- 开始的那一刻（刻钟）= bstart*4
  rel: one Int,                 -- 到这一刻还没签到就释放 = max(sq, at) + releaseQuarters
  dayHours: set Int,            -- 和开始的整点同一天的整点（>= 0）
  weekQ: set Int                -- 和开始同一周的刻钟（>= 0）
}
var sig Used in Slot {}         -- 写过的空位（订到过的预订，包括后来取消、释放的）
var sig Dropped in Slot {}    -- 被取消的
var sig Released in Slot {}     -- 没签到被自动释放的
var sig Arrived in Slot {}      -- 签了到的
one sig Clock { var now: one Int }   -- 现在是第几刻钟

-- 现在算数的预订：订到、没被取消、没被释放（已经过去的也算）
fun active: set Slot { Used - Dropped - Released }

-- ═════ 2. 环境：外面会来什么 ═════
fact world {
  all s: Slot | s.num >= 1 and s.num <= #Slot                -- 空位的号正好 1..#Slot，各一个
  all disj s, t: Slot | s.num != t.num
  all s: Slot {
    s.sq = mul[s.bstart, quartersPerHour]
    s.rel = plus[(s.at > s.sq => s.at else s.sq), releaseQuarters]
    s.occ = { x: Int | x >= s.bstart and x < plus[s.bstart, s.blen] }
    s.dayHours = { x: Int | x >= 0 and div[x, hoursPerDay] = div[s.bstart, hoursPerDay] }
    s.weekQ = { t: Int | t >= 0 and div[div[div[t, quartersPerHour], hoursPerDay], daysPerWeek]
                                   = div[div[s.bstart, hoursPerDay], daysPerWeek] }
    -- 【脚手架】没用过的空位内容是乱挑的：别让上面的乘法、加法绕回去（和环境里对“订”的那条一样）
    s.bstart >= 0 and div[s.sq, quartersPerHour] = s.bstart
    plus[s.sq, plus[quartersPerHour, releaseQuarters]] > s.sq
    s.blen <= 0 or plus[s.bstart, s.blen] > s.bstart
    s.at >= 0 and plus[s.at, releaseQuarters] > s.at
  }
}

var abstract sig Request {}     -- 命令里 Request 的个数要 ≥ 一条序列里出现的种类数（这里 4）
var lone sig Book extends Request { var who: one Person, var room: one Room, var start: one Int, var hours: one Int }
var lone sig Cancel extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig CheckIn extends Request { var who: one Person, var room: one Room, var start: one Int }
var lone sig Tick extends Request { var quarters: one Int }

fact environment { always {
  lone Request                                                     -- 一刻最多来一个，也可以一个都不来
  all q: Book | q.start >= 0                                       -- 开始是第几个整点，时间从 0 起
  all q: Tick | q.quarters > 0                                     -- 过：正整数刻钟
  all q: Tick | plus[Clock.now, q.quarters] > Clock.now            -- 【脚手架】别让钟绕回去
  all q: Book | div[mul[q.start, quartersPerHour], quartersPerHour] = q.start
                and plus[mul[q.start, quartersPerHour], plus[quartersPerHour, releaseQuarters]] > mul[q.start, quartersPerHour]   -- 【脚手架】开始换成刻钟不绕回
  all q: Book | q.hours <= 0 or plus[q.start, q.hours] > q.start  -- 【脚手架】开始加时长不绕回
  some Book implies plus[Clock.now, releaseQuarters] > Clock.now      -- 【脚手架】释放的时刻不绕回
  some Book implies some Slot - Used                               -- 【脚手架】空位够写
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Booked, BadLength, TooLong, HourOver, Banned, Taken, TooMany,
        Cancelled, AlreadyStarted, NoSuchBooking, NotYours,
        CheckedIn, TooEarly, AlreadyCheckedIn extends Outcome {}

-- 订
fun span[st: Int, n: Int]: set Int { { x: Int | x >= st and x < plus[st, n] } }   -- 要订的整点；每个请求算一次
pred hourOver[st: Int]       { plus[mul[st, quartersPerHour], quartersPerHour] <= Clock.now }   -- 开始的那个整点已经整个过去了
fun releasesThisWeek[p: Person]: set Slot { { s: Released | s.owner = p and Clock.now in s.weekQ } }
pred banned[p: Person]       { #releasesThisWeek[p] >= banCount }                  -- 第 8 句：这一周释放够次数
pred taken[r: Room, st: Int, n: Int] { some s: active | s.room = r and some s.occ & span[st, n] }   -- 第 3 句
fun sameDay[p: Person, st: Int]: set Slot { { s: active | s.owner = p and st in s.dayHours } }
pred tooMany[p: Person, st: Int] { #sameDay[p, st] >= perDay }                     -- 第 4 句：按预订开始的那天算

-- 几条同时成立时先说哪个：原文一对也没定，次序是写模型的人定的（两两的 run 钉住，见 5c 之后）
fun Book.outcome: one Outcome {
  this.hours < 1 => BadLength else
  this.hours > maxHours => TooLong else                    -- 第 2 句
  hourOver[this.start] => HourOver else
  banned[this.who] => Banned else
  taken[this.room, this.start, this.hours] => Taken else
  tooMany[this.who, this.start] => TooMany else Booked    -- 第 11 句：没有审批，订了就是订了
}

-- 取消、签到：用房间加开始的整点指定一个预订
fun target[r: Room, st: Int]: set Slot { { s: active | s.room = r and s.bstart = st } }
pred started[s: Slot] { s.sq <= Clock.now }                -- 正好开始的那一刻算已经开始

fun Cancel.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  (this.who != target[this.room, this.start].owner and this.who not in Admin) => NotYours else   -- 第 7 句：管理员可以取消任何人的
  started[target[this.room, this.start]] => AlreadyStarted else Cancelled                     -- 第 5 句；管理员也一样
}
fun CheckIn.outcome: one Outcome {
  no target[this.room, this.start] => NoSuchBooking else
  this.who != target[this.room, this.start].owner => NotYours else
  target[this.room, this.start] in Arrived => AlreadyCheckedIn else
  not started[target[this.room, this.start]] => TooEarly else CheckedIn
}
-- 按构造成立（K8）：订只答 Booked..TooMany 七种之一，取消只答四种，签到只答五种（=> else 每个分支都落到一个回答）。

-- ═════ 4. 变化：每样状态一行，下一刻 = 这一刻 + 进来的 − 出去的 ═════
fun okBook: set Book { { q: Book | q.outcome = Booked } }
fun okCancel: set Cancel { { q: Cancel | q.outcome = Cancelled } }
fun okCheckIn: set CheckIn { { q: CheckIn | q.outcome = CheckedIn } }

fun nextSlot: set Slot { { s: Slot | s.num = plus[#Used, 1] } }
fun written: set Slot { { s: nextSlot | some okBook } }
fun droppedNow: set Slot { { s: active | some q: okCancel | s.room = q.room and s.bstart = q.start } }
fun arrivedNow: set Slot { { s: active | some q: okCheckIn | s.room = q.room and s.bstart = q.start } }
fun releasedNow: set Slot { { s: active - Arrived | some q: Tick | s.rel <= plus[Clock.now, q.quarters] } }   -- 第 6 句

pred init { no Used and no Dropped and no Released and no Arrived and Clock.now = 0 }
fact step { always {
  Used' = Used + written
  all q: okBook | nextSlot.room = q.room and nextSlot.bstart = q.start and nextSlot.blen = q.hours
                  and nextSlot.owner = q.who and nextSlot.at = Clock.now      -- 写进去的空位，内容就是这次订的（S4）
  Dropped' = Dropped + droppedNow
  Released' = Released + releasedNow
  Arrived' = Arrived + arrivedNow
  Clock.now' = (some Tick => plus[Clock.now, Tick.quarters] else Clock.now)
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
pred clockNonNegative   { Clock.now >= 0 }
pred usedContiguous     { all s: Used | s.num <= #Used }                         -- 号连着排，下一个空位一定没用过
pred statusesInUsed     { Dropped + Released + Arrived in Used }
pred statusesDisjoint   { no Dropped & Released and no Dropped & Arrived and no Released & Arrived }
pred lengthsOk          { all s: Used | s.blen >= 1 and s.blen <= maxHours }     -- 第 2 句
pred noDoubleBooking    { all disj s, t: active | s.room = t.room implies no s.occ & t.occ }   -- 第 3 句
pred withinDailyLimit   { all s: active | #sameDay[s.owner, s.bstart] <= perDay }             -- 第 4 句
pred unarrivedNotOverdue { all s: active - Arrived | Clock.now < s.rel }        -- 该释放的都已经释放了
pred arrivedHasStarted  { all s: Arrived | s.sq <= Clock.now }
pred releasedWereDue    { all s: Released | s.rel <= Clock.now }
pred usedInPast         { all s: Used | s.at <= Clock.now }                     -- 订下的时刻不在将来

pred inv {
  clockNonNegative and usedContiguous and statusesInUsed and statusesDisjoint and lengthsOk
  and noDoubleBooking and withinDailyLimit and unarrivedNotOverdue and arrivedHasStarted
  and releasedWereDue and usedInPast
}

-- 取值范围（E6）：这个模型的检查不需要额外的范围（钟 >= 0 是上面的规则，开始 >= 0 是环境），所以没有 pred ranges。

check clockNonNegative_init    { init implies clockNonNegative }          for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check clockNonNegative_step    { inv implies after clockNonNegative }     for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check usedContiguous_init      { init implies usedContiguous }            for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check usedContiguous_step      { inv implies after usedContiguous }       for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check statusesInUsed_init      { init implies statusesInUsed }            for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check statusesInUsed_step      { inv implies after statusesInUsed }       for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check statusesDisjoint_init    { init implies statusesDisjoint }          for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check statusesDisjoint_step    { inv implies after statusesDisjoint }     for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check lengthsOk_init           { init implies lengthsOk }                 for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check lengthsOk_step           { inv implies after lengthsOk }            for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check noDoubleBooking_init     { init implies noDoubleBooking }           for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check noDoubleBooking_step     { inv implies after noDoubleBooking }      for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check withinDailyLimit_init    { init implies withinDailyLimit }          for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check withinDailyLimit_step    { inv implies after withinDailyLimit }     for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check unarrivedNotOverdue_init { init implies unarrivedNotOverdue }       for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check unarrivedNotOverdue_step { inv implies after unarrivedNotOverdue }  for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check arrivedHasStarted_init   { init implies arrivedHasStarted }         for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check arrivedHasStarted_step   { inv implies after arrivedHasStarted }    for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check releasedWereDue_init     { init implies releasedWereDue }           for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check releasedWereDue_step     { inv implies after releasedWereDue }      for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check usedInPast_init          { init implies usedInPast }                for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 1 steps
check usedInPast_step          { inv implies after usedInPast }           for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps

-- 说一步或提到请求的（不用归纳，2 步）
pred unchanged { Used' = Used and Dropped' = Dropped and Released' = Released and Arrived' = Arrived and Clock.now' = Clock.now }
fun answer: set Outcome {
  { r: Outcome | (some q: Book | q.outcome = r) or (some q: Cancel | q.outcome = r) or (some q: CheckIn | q.outcome = r) }
}
fun refusals: set Outcome { Outcome - Booked - Cancelled - CheckedIn }
pred refusedChangesNothing { some answer & refusals implies unchanged }
pred bannedCannotBook { all q: Book | #{ s: Released | s.owner = q.who and Clock.now in s.weekQ } >= banCount implies q.outcome != Booked }   -- 第 8 句
check refusedChangesNothing_any { inv implies refusedChangesNothing } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check bannedCannotBook_any      { inv implies bannedCannotBook }      for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，说它改了什么、别的都没动。用自己的话数，不借 step 里的函数。 ═════
pred bookedEffect { all q: Book | q.outcome = Booked implies (
    #Used' = plus[#Used, 1] and Used in Used'
    and (some s: Used' - Used | s.room = q.room and s.bstart = q.start and s.blen = q.hours and s.owner = q.who)
    and Dropped' = Dropped and Released' = Released and Arrived' = Arrived and Clock.now' = Clock.now) }
pred cancelledEffect { all q: Cancel | q.outcome = Cancelled implies (
    (one s: Dropped' - Dropped | s.room = q.room and s.bstart = q.start and s not in Dropped + Released)
    and Dropped in Dropped' and #Dropped' = plus[#Dropped, 1]
    and Used' = Used and Released' = Released and Arrived' = Arrived and Clock.now' = Clock.now) }
pred checkedInEffect { all q: CheckIn | q.outcome = CheckedIn implies (
    (one s: Arrived' - Arrived | s.room = q.room and s.bstart = q.start and s.owner = q.who)
    and Arrived in Arrived' and #Arrived' = plus[#Arrived, 1]
    and Used' = Used and Dropped' = Dropped and Released' = Released and Clock.now' = Clock.now) }
-- 过：钟往前走；到了释放时刻还没签到的（正好到点的也算）被释放，签了到的不动
pred tickedEffect { all q: Tick | (
    Clock.now' = plus[Clock.now, q.quarters]
    and Released' = Released + { s: Used - Dropped - Released - Arrived | s.rel <= Clock.now' }
    and Used' = Used and Dropped' = Dropped and Arrived' = Arrived) }
pred idleChangesNothing { no Request implies unchanged }
check bookedEffect_any       { inv implies bookedEffect }       for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check cancelledEffect_any    { inv implies cancelledEffect }    for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check checkedInEffect_any    { inv implies checkedInEffect }    for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check tickedEffect_any       { inv implies tickedEffect }       for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check idleChangesNothing_any { inv implies idleChangesNothing } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的边界再说一遍（K7） ═════
-- 第 2 句：正好两小时能订（不答超时长），多一小时答超时长
pred maxHoursIsAllowed { all q: Book | (q.hours > maxHours implies q.outcome != Booked) and (q.outcome = TooLong implies q.hours > maxHours) }
-- 第 5 句：开始之前可以取消；已经开始的（正好开始那一刻也算）不能
pred cancelOnlyBeforeStart { all q: Cancel | all s: active | (s.room = q.room and s.bstart = q.start and (q.who = s.owner or q.who in Admin)) implies
                               (Clock.now < mul[s.bstart, quartersPerHour] implies q.outcome = Cancelled else q.outcome = AlreadyStarted) }
-- 第 7 句：管理员能取消任何人还没开始的预订
pred adminCancelsAny { all q: Cancel | (q.who in Admin and some s: active | s.room = q.room and s.bstart = q.start and Clock.now < s.sq) implies q.outcome = Cancelled }
-- 第 6 句：开始后（订得晚的从订下时）过 releaseQuarters 刻还没签到，就释放；正好到那一刻也释放
pred releasedAtTheQuarter { all s: active - Arrived | all q: Tick |
    plus[Clock.now, q.quarters] >= plus[(s.at > s.sq => s.at else s.sq), releaseQuarters] implies s not in Used' - Dropped' - Released' }
-- 第 8 句：本周释放够 banCount 次就禁订；不够不禁
pred banAtTheCount { all q: Book | q.outcome = Banned implies #{ s: Released | s.owner = q.who and Clock.now in s.weekQ } >= banCount }
-- 第 4 句：答超次数时，这个人那天（按开始的整点，用除法自己算，不借 dayHours）正好已经有 perDay 条
pred tooManyAtTheCount { all q: Book | q.outcome = TooMany implies
    #{ s: active | s.owner = q.who and div[s.bstart, hoursPerDay] = div[q.start, hoursPerDay] } >= perDay }
check tooManyAtTheCount_any    { inv implies tooManyAtTheCount }    for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check maxHoursIsAllowed_any    { inv implies maxHoursIsAllowed }    for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check cancelOnlyBeforeStart_any { inv implies cancelOnlyBeforeStart } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check adminCancelsAny_any      { inv implies adminCancelsAny }      for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check releasedAtTheQuarter_any { inv implies releasedAtTheQuarter } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check banAtTheCount_any        { inv implies banAtTheCount }        for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

run Book_Booked      { scene and eventually (some Book and Reply.given = Booked) }      for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_BadLength   { scene and eventually (some Book and Reply.given = BadLength) }   for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_TooLong     { scene and eventually (some Book and Reply.given = TooLong) }     for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_HourOver    { scene and eventually (some Book and Reply.given = HourOver) }    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Book_Taken       { scene and eventually (some Book and Reply.given = Taken) }       for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Book_TooMany     { scene and eventually (some Book and Reply.given = TooMany) }     for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..5 steps
-- 订、过（释放）、订、过（释放）、订被拒、原地：6 步
run Book_Banned      { scene and eventually (some Book and Reply.given = Banned) }      for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 6..6 steps
run Cancel_Cancelled      { scene and eventually (some Cancel and Reply.given = Cancelled) }      for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Cancel_AlreadyStarted { scene and eventually (some Cancel and Reply.given = AlreadyStarted) } for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Cancel_NoSuchBooking  { scene and eventually (some Cancel and Reply.given = NoSuchBooking) }  for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Cancel_NotYours       { scene and eventually (some Cancel and Reply.given = NotYours) }       for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run CheckIn_CheckedIn        { scene and eventually (some CheckIn and Reply.given = CheckedIn) }        for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run CheckIn_NoSuchBooking    { scene and eventually (some CheckIn and Reply.given = NoSuchBooking) }    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run CheckIn_NotYours         { scene and eventually (some CheckIn and Reply.given = NotYours) }         for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run CheckIn_TooEarly         { scene and eventually (some CheckIn and Reply.given = TooEarly) }         for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run CheckIn_AlreadyCheckedIn { scene and eventually (some CheckIn and Reply.given = AlreadyCheckedIn) } for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..5 steps
run Tick_                    { scene and eventually some Tick }                                          for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
-- 第 6 句：释放后别人接着订这个时段（订、过一刻钟被释放、别人订同一间同一个整点、原地：4 步）
run releasedThenRebooked { scene and eventually (some s: Released | some q: Book | q.room = s.room and q.start = s.bstart and q.who != s.owner and Reply.given = Booked) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 4..4 steps
-- 管理员取消别人已经开始的预订：答已经开始（写模型的人定的，见 问题.md 第 10 条）
run Cancel_AdminStarted { scene and eventually (some q: Cancel | q.who in Admin and some s: active | s.room = q.room and s.bstart = q.start and s.owner != q.who and Reply.given = AlreadyStarted) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps

-- 两条拒绝同时成立时答哪个（次序是写模型的人定的；run 钉住答的是哪个，次序一改就走不到）
fun bookHolds[q: Book]: set Outcome {
  (q.hours < 1 => BadLength else none) + (q.hours > maxHours => TooLong else none)
  + (hourOver[q.start] => HourOver else none) + (banned[q.who] => Banned else none)
  + (taken[q.room, q.start, q.hours] => Taken else none) + (tooMany[q.who, q.start] => TooMany else none)
}
pred bookBoth[c: set Outcome] { some q: Book | bookHolds[q] = c }
-- 按定义互斥，证明走不到（K3）
check BadLength_TooLong_never { inv implies not bookBoth[BadLength + TooLong] } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
check BadLength_Taken_never   { inv implies not bookBoth[BadLength + Taken] }   for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps
run Book_BadLength_HourOver { scene and eventually (bookBoth[BadLength + HourOver] and Reply.given = BadLength) } for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_BadLength_Banned   { scene and eventually (bookBoth[BadLength + Banned] and Reply.given = BadLength) }   for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 6..6 steps
run Book_BadLength_TooMany  { scene and eventually (bookBoth[BadLength + TooMany] and Reply.given = BadLength) }  for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Book_TooLong_HourOver   { scene and eventually (bookBoth[TooLong + HourOver] and Reply.given = TooLong) }    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_TooLong_Banned     { scene and eventually (bookBoth[TooLong + Banned] and Reply.given = TooLong) }      for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 6..6 steps
run Book_TooLong_Taken      { scene and eventually (bookBoth[TooLong + Taken] and Reply.given = TooLong) }       for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
run Book_TooLong_TooMany    { scene and eventually (bookBoth[TooLong + TooMany] and Reply.given = TooLong) }     for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
run Book_HourOver_Banned    { scene and eventually (bookBoth[HourOver + Banned] and Reply.given = HourOver) }    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 6..6 steps
run Book_HourOver_Taken     { scene and eventually (bookBoth[HourOver + Taken] and Reply.given = HourOver) }     for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..5 steps
run Book_HourOver_TooMany   { scene and eventually (bookBoth[HourOver + TooMany] and Reply.given = HourOver) }   for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..6 steps
run Book_Banned_Taken       { scene and eventually (bookBoth[Banned + Taken] and Reply.given = Banned) }         for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 7..7 steps
-- 订、订、过（两条一起释放）、订、订（同一天两条）、订被拒、原地：7 步；用掉 4 个空位，还要第 5 个空着订才来得了（环境的【脚手架】），所以 5 Slot
run Book_Banned_TooMany     { scene and eventually (bookBoth[Banned + TooMany] and Reply.given = Banned) }       for 4 but 3 Person, 5 Slot, 6 Int, 4 Request, 7..7 steps
run Book_Taken_TooMany      { scene and eventually (bookBoth[Taken + TooMany] and Reply.given = Taken) }         for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps

-- 取消：没有这个预订和其余两条按定义互斥（另两条都要先有预订），不配对
fun cancelHolds[q: Cancel]: set Outcome {
  { o: NotYours | some s: target[q.room, q.start] | q.who != s.owner and q.who not in Admin }
  + { o: AlreadyStarted | some s: target[q.room, q.start] | started[s] }
}
run Cancel_NotYours_AlreadyStarted { scene and eventually (some q: Cancel | cancelHolds[q] = NotYours + AlreadyStarted and Reply.given = NotYours) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..4 steps
-- 签到：没有这个预订和其余几条按定义互斥，不配对
fun checkInHolds[q: CheckIn]: set Outcome {
  { o: NotYours | some s: target[q.room, q.start] | q.who != s.owner }
  + { o: AlreadyCheckedIn | some s: target[q.room, q.start] | s in Arrived }
  + { o: TooEarly | some s: target[q.room, q.start] | not started[s] }
}
run CheckIn_NotYours_AlreadyCheckedIn { scene and eventually (some q: CheckIn | checkInHolds[q] = NotYours + AlreadyCheckedIn and Reply.given = NotYours) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..5 steps
run CheckIn_NotYours_TooEarly { scene and eventually (some q: CheckIn | checkInHolds[q] = NotYours + TooEarly and Reply.given = NotYours) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 1..3 steps
-- 签过到的一定已经开始（arrivedHasStarted），这一对走不到
check AlreadyCheckedIn_TooEarly_never { inv implies not (some q: CheckIn | AlreadyCheckedIn + TooEarly in checkInHolds[q]) } for 4 but 3 Person, 4 Slot, 6 Int, 1 Request, 2 steps

-- 天和周分得开（条件里不提 dayHours / weekQ，换算写错了这几条会走不到）
-- 已经订满一天的人，订另一天能订到：订、订、订（另一天）、原地
run otherDayBooked { scene and eventually (some q: Book | #{ s: active | s.owner = q.who } >= perDay and Reply.given = Booked) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 4..4 steps
-- 禁订到第二天还在：订、订、过（到第二天，两条都释放）、订被拒、原地
run banLastsNextDay { scene and eventually (some Book and Reply.given = Banned and Clock.now >= mul[hoursPerDay, quartersPerHour]) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 5..5 steps
-- 下一周禁订解除：订、订、过（释放）、过（到下一周）、订到、原地（6 位整数下第二周只订得了第 6 个整点）
run banLiftsNextWeek { scene and eventually (some q: Book | #{ s: Released | s.owner = q.who } >= banCount and Reply.given = Booked) }
    for 4 but 3 Person, 4 Slot, 6 Int, 4 Request, 5..6 steps
