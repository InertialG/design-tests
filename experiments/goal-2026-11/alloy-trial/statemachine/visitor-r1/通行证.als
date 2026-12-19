-- 访客通行证。照 rules.md 的写法：状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 来源只有 讨论.md 的 12 句话；对外接口照 接口.md。原文没说、由写模型的人定的地方，见 问题.md，也在下面注释里标“定的”。
-- 没建模：同一刻多个请求（接口规定一刻最多一个）；客人名字的内容（只当一个原子）；分钟（时间只到整点）。

-- 能填的常数（原文的数在注释里）。【脚手架】这里填小的，让几步之内走得到边界；量的人会换成他要的数。
fun hoursPerDay: Int { 4 }     -- 原文 24
fun maxHours: Int { 3 }        -- 原文 8（第 2 句）
fun maxDaysAhead: Int { 2 }    -- 原文 3（第 3 句）
fun maxPending: Int { 2 }      -- 原文 3（第 7 句）
fun maxSwipes: Int { 3 }       -- 原文 4（第 8 句）
fun horizon: Int { mul[maxDaysAhead, hoursPerDay] }   -- 最多提前多少小时（第 3 句的“三天”按每天小时数算）

-- ═════ 1. 名词和状态 ═════
sig Staff {}                                   -- 员工（人数不定）
sig Desk in Staff {}                           -- 前台的人（世界给定，第 12 句）
sig Guest { var entered: set Int }             -- 客人只是个名字（第 12 句）；entered = 这位客人被放进门的时刻

-- 通行证是一排备好的空位（S4）：号和内容静态，申请办成时写进下一格。
sig Pass {
  num: one Int,
  visitor: one Guest, from: one Int, owner: one Staff, span: one Int,   -- 客人、开始、申请人、时长
  fin: one Int,                                -- 结束时刻 = from + span（不含）
  occ: set Int,                                -- 证上的时间 [from, fin)（S5）
  var swiped: one Int                          -- 刷过几次（进门记录按（客人、时刻）会并掉同一刻的两次，所以单记）
}
var sig Filed in Pass {}                       -- 已经申请下来的空位
var sig Granted in Pass {}                     -- 批了的（前台自己申请的直接在这里）
var sig Revoked in Pass {}                     -- 撤了的
one sig Clock { var now: one Int }             -- 整点

abstract sig Status {}
one sig Confirmed, Pending extends Status {}   -- 通行证表里的“已批”“待批”

-- ═════ 2. 环境：世界给定的；外面会来什么 ═════
var abstract sig Request {}                    -- 命令里 Request 的个数要 ≥ 种类数（这里 5）
var lone sig Apply extends Request { var who: one Staff, var guest: one Guest, var start: one Int, var hours: one Int }
var lone sig Approve extends Request { var who: one Staff, var guest: one Guest, var start: one Int }
var lone sig Revoke extends Request { var who: one Staff, var guest: one Guest, var start: one Int }
var lone sig Swipe extends Request { var guest: one Guest }
var lone sig Tick extends Request { var hours: one Int }

fact world {
  all p: Pass | p.num >= 1 and p.num <= #Pass                     -- 空位的号正好是 1..#Pass，各一个
  all disj p, o: Pass | p.num != o.num
  all p: Pass | p.fin = plus[p.from, p.span]
  all p: Pass | p.fin > p.from                                     -- 【脚手架】空位内容别绕回（写进去的时长都是正的，见 environment）
  all p: Pass | p.occ = { x: Int | x >= p.from and x < p.fin }
}

fact environment { always {
  lone Request                                                     -- 一刻最多来一个，也可以一个都不来
  all q: Apply | q.hours > 0                                       -- 时长是正整数（接口）
  all q: Tick | q.hours > 0
  all q: Apply | plus[q.start, q.hours] > q.start                  -- 【脚手架】开始加时长别绕回
  all q: Tick | plus[Clock.now, q.hours] > Clock.now               -- 【脚手架】时钟别绕回
  some okApply implies some Pass - Filed                           -- 【脚手架】空位够写（只挡办得成的申请；被拒的不写空位，照样能来）
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Waiting, Active, TooLong, TooLate, TooEarly, Overlap, TooMany,   -- 申请
        Approved, NotDesk, AlreadyApproved,                              -- 批
        Withdrawn, NotYours, AlreadyIn,                                   -- 撤
        NoSuchPass,                                                      -- 批、撤：没有这张挂着的证
        Entered, NoValidPass, SwipesFull extends Outcome {}              -- 刷

-- 还挂着的证：申请了、没撤、没过结束（第 9 句）、待批的还没到开始（第 5 句：到了开始还没批就作废）
fun live: set Pass { { p: Filed - Revoked | Clock.now < p.fin and (p in Granted or Clock.now < p.from) } }
-- 能用的：批了、现在在证上的时间里（第 8 句）
fun usable[g: Guest]: set Pass { { p: live & Granted | p.visitor = g and Clock.now in p.occ } }
-- 按（客人、开始）找挂着的那张（接口：证由客人和开始确定）
fun target[g: Guest, s: Int]: set Pass { { p: live | p.visitor = g and p.from = s } }

pred tooLong[q: Apply]  { q.hours > maxHours }                                    -- 第 2 句：正好最长时长可以
-- 定的：开始已经过了的不收；普通员工申请“现在就开始”的也不收（到开始还没批就作废，第 5 句，收下也是死的）
pred tooLate[q: Apply]  { q.start < Clock.now or (q.who not in Desk and q.start = Clock.now) }
pred tooEarly[q: Apply] { q.start >= Clock.now and minus[q.start, Clock.now] > horizon }   -- 第 3 句：正好提前 horizon 小时可以
pred overlaps[q: Apply] { some p: live | p.visitor = q.guest and p.from < plus[q.start, q.hours] and q.start < p.fin }  -- 第 6 句
pred tooMany[q: Apply]  { #{ p: live | p.owner = q.who } >= maxPending }          -- 第 7 句：挂着的都算，等批的也算

-- 几条同时成立时先说哪个：原文一对也没定，次序是写模型的人定的（两两的 run 在第 6 段钉住）
fun Apply.outcome: one Outcome {
  tooLong[this] => TooLong else
  tooLate[this] => TooLate else
  tooEarly[this] => TooEarly else
  overlaps[this] => Overlap else
  tooMany[this] => TooMany else
  this.who in Desk => Active else Waiting                         -- 第 4 句
}
fun Approve.outcome: one Outcome {
  this.who not in Desk => NotDesk else                             -- 第 4 句：前台批
  no target[this.guest, this.start] => NoSuchPass else
  some target[this.guest, this.start] & Granted => AlreadyApproved else Approved
}
fun Revoke.outcome: one Outcome {
  no target[this.guest, this.start] => NoSuchPass else
  (this.who not in Desk and this.who not in target[this.guest, this.start].owner) => NotYours else   -- 第 10 句
  (some p: target[this.guest, this.start] | p.swiped > 0) => AlreadyIn else Withdrawn                -- 第 10 句：刷进去过的谁都撤不了
}
fun Swipe.outcome: one Outcome {
  no usable[this.guest] => NoValidPass else
  (some p: usable[this.guest] | p.swiped >= maxSwipes) => SwipesFull else Entered                   -- 第 8 句：最多刷 maxSwipes 次
}
-- 按构造成立（K8，不另写检查）：申请只有 Waiting..TooMany 七种回答；批只有 Approved/NotDesk/NoSuchPass/AlreadyApproved；
-- 撤只有 Withdrawn/NotYours/AlreadyIn/NoSuchPass；刷只有 Entered/NoValidPass/SwipesFull。
-- NoSuchPass 和 AlreadyApproved、NotYours、AlreadyIn 互斥，NoValidPass 和 SwipesFull 互斥：后者都要求有那张证。

-- 这一刻的回答（过没有回答）
fun answer: set Outcome {
  { r: Outcome | (some q: Apply | q.outcome = r) or (some q: Approve | q.outcome = r)
              or (some q: Revoke | q.outcome = r) or (some q: Swipe | q.outcome = r) }
}

-- 对外的查看（接口）
fun passTable: Guest -> Int -> Staff -> Int -> Status -> Int {
  { g: Guest, s: Int, w: Staff, h: Int, st: Status, n: Int |
      some p: live | g = p.visitor and s = p.from and w = p.owner and h = p.span and n = p.swiped
                     and (p in Granted => st = Confirmed else st = Pending) }
}
fun entryLog: Guest -> Int { entered }

-- ═════ 4. 变化：每个会变的东西一行，下一刻 = 这一刻 + 进来的 − 出去的 ═════
fun okApply:   set Apply   { { q: Apply   | q.outcome in Waiting + Active } }   -- 这一刻办成的请求；没有就是空的
fun okApprove: set Approve { { q: Approve | q.outcome = Approved } }
fun okRevoke:  set Revoke  { { q: Revoke  | q.outcome = Withdrawn } }
fun okSwipe:   set Swipe   { { q: Swipe   | q.outcome = Entered } }

fun nextSlot: set Pass { { p: Pass | p.num = plus[#Filed, 1] } }
fun newPass: set Pass { { p: nextSlot | some okApply } }

pred init {
  no Filed and no Granted and no Revoked
  swiped = Pass -> 0 and no entered and Clock.now = 0
}
fact step { always {
  -- 写进去的空位，内容就是这次申请的（S4：内容静态，这里只要求它们一致）
  all q: okApply | nextSlot.visitor = q.guest and nextSlot.from = q.start and nextSlot.owner = q.who and nextSlot.span = q.hours
  Filed' = Filed + newPass
  Granted' = Granted + { p: newPass | some q: okApply | q.who in Desk }
                     + { p: Pass | some q: okApprove | p in target[q.guest, q.start] }
  Revoked' = Revoked + { p: Pass | some q: okRevoke | p in target[q.guest, q.start] }
  swiped' = swiped ++ { p: Pass, n: Int | some q: okSwipe | p in usable[q.guest] and n = plus[p.swiped, 1] }
  entered' = entered + { g: Guest, t: Int | some q: okSwipe | g = q.guest and t = Clock.now }
  Clock.now' = (some Tick => plus[Clock.now, Tick.hours] else Clock.now)
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
pred filedContiguous    { all p: Filed | p.num <= #Filed }                         -- 申请下来的正好是前几格
pred stateOnFiled       { Granted + Revoked in Filed and (all p: Pass - Filed | p.swiped = 0) }
pred noOverlapPerGuest  { all disj p, o: live | p.visitor = o.visitor implies no p.occ & o.occ }    -- 第 6 句
pred withinPendingLimit { all s: Staff | #{ p: live | p.owner = s } <= maxPending }                -- 第 7 句
pred withinSwipes       { all p: Pass | p.swiped <= maxSwipes }                                    -- 第 8 句
pred deskPassesGranted  { all p: Filed | p.owner in Desk implies p in Granted }                    -- 第 4 句
pred swipedOnlyGranted  { all p: Pass | p.swiped > 0 implies p in Granted }
pred revokedNeverEntered { all p: Revoked | p.swiped = 0 }                                         -- 第 10 句
pred entriesInPassTime  { all g: Guest, t: g.entered | some p: Granted | p.visitor = g and t in p.occ and p.swiped > 0 }   -- 第 8 句
pred tableKeyUnique     { all g: Guest, s: Int | lone target[g, s] }                               -- 接口：（客人、开始）定一行
-- 归纳出反例后照 K2 补的：刷进去过的证，不会再有同一（客人、开始）的另一张挂着（它挂着时会叠，它过了时开始已经过了）
-- （作废的待批证可以和它同键：待批的到开始作废，前台再在开始那一刻申请同一张）
pred enteredKeyUnique   { all p: Filed | p.swiped > 0 implies no o: live - p | o.visitor = p.visitor and o.from = p.from }

-- 整数的取值范围（E6）：只进检查的前提
pred ranges {
  Clock.now >= 0
  all p: Pass | p.swiped >= 0
  all q: Apply | q.start >= 0
  all q: Approve | q.start >= 0
  all q: Revoke | q.start >= 0
}

pred inv { filedContiguous and stateOnFiled and noOverlapPerGuest and withinPendingLimit and withinSwipes
           and deskPassesGranted and swipedOnlyGranted and revokedNeverEntered and entriesInPassTime and tableKeyUnique
           and enteredKeyUnique }

check filedContiguous_init     { init implies filedContiguous }                         for 3 but 5 Int, 1 Request, 1 steps
check filedContiguous_step     { (inv and ranges) implies after filedContiguous }       for 3 but 5 Int, 1 Request, 2 steps
check stateOnFiled_init        { init implies stateOnFiled }                            for 3 but 5 Int, 1 Request, 1 steps
check stateOnFiled_step        { (inv and ranges) implies after stateOnFiled }          for 3 but 5 Int, 1 Request, 2 steps
check noOverlapPerGuest_init   { init implies noOverlapPerGuest }                       for 3 but 5 Int, 1 Request, 1 steps
check noOverlapPerGuest_step   { (inv and ranges) implies after noOverlapPerGuest }     for 3 but 5 Int, 1 Request, 2 steps
check withinPendingLimit_init  { init implies withinPendingLimit }                      for 3 but 5 Int, 1 Request, 1 steps
check withinPendingLimit_step  { (inv and ranges) implies after withinPendingLimit }    for 3 but 5 Int, 1 Request, 2 steps
check withinSwipes_init        { init implies withinSwipes }                            for 3 but 5 Int, 1 Request, 1 steps
check withinSwipes_step        { (inv and ranges) implies after withinSwipes }          for 3 but 5 Int, 1 Request, 2 steps
check deskPassesGranted_init   { init implies deskPassesGranted }                       for 3 but 5 Int, 1 Request, 1 steps
check deskPassesGranted_step   { (inv and ranges) implies after deskPassesGranted }     for 3 but 5 Int, 1 Request, 2 steps
check swipedOnlyGranted_init   { init implies swipedOnlyGranted }                       for 3 but 5 Int, 1 Request, 1 steps
check swipedOnlyGranted_step   { (inv and ranges) implies after swipedOnlyGranted }     for 3 but 5 Int, 1 Request, 2 steps
check revokedNeverEntered_init { init implies revokedNeverEntered }                     for 3 but 5 Int, 1 Request, 1 steps
check revokedNeverEntered_step { (inv and ranges) implies after revokedNeverEntered }   for 3 but 5 Int, 1 Request, 2 steps
check entriesInPassTime_init   { init implies entriesInPassTime }                       for 3 but 5 Int, 1 Request, 1 steps
check entriesInPassTime_step   { (inv and ranges) implies after entriesInPassTime }     for 3 but 5 Int, 1 Request, 2 steps
check tableKeyUnique_init      { init implies tableKeyUnique }                          for 3 but 5 Int, 1 Request, 1 steps
check tableKeyUnique_step      { (inv and ranges) implies after tableKeyUnique }        for 3 but 5 Int, 1 Request, 2 steps
check enteredKeyUnique_init    { init implies enteredKeyUnique }                        for 3 but 5 Int, 1 Request, 1 steps
check enteredKeyUnique_step    { (inv and ranges) implies after enteredKeyUnique }      for 3 but 5 Int, 1 Request, 2 steps

-- ═════ 5b. 办成之后（K6）：每种办成的请求一条，说它改了什么、别的都没动。用自己的话数，不借 step 里的函数。 ═════
pred clockSame { Clock.now' = Clock.now }
pred unchanged { Filed' = Filed and Granted' = Granted and Revoked' = Revoked and swiped' = swiped and entered' = entered and clockSame }
pred appliedEffect { all q: Apply | q.outcome in Waiting + Active implies
  (one Filed' - Filed and Revoked' = Revoked and swiped' = swiped and entered' = entered and clockSame
   and (all p: Filed' - Filed | p.visitor = q.guest and p.from = q.start and p.owner = q.who and p.span = q.hours)
   and (q.outcome = Active implies Granted' = Granted + (Filed' - Filed))                -- 前台申请的直接生效
   and (q.outcome = Waiting implies Granted' = Granted)) }                                -- 普通员工的等批
pred approvedEffect { all q: Approve | q.outcome = Approved implies
  (one Granted' - Granted and (Granted' - Granted).visitor = q.guest and (Granted' - Granted).from = q.start
   and Granted in Granted' and Filed' = Filed and Revoked' = Revoked and swiped' = swiped and entered' = entered and clockSame) }
pred revokedEffect { all q: Revoke | q.outcome = Withdrawn implies
  (one Revoked' - Revoked and (Revoked' - Revoked).visitor = q.guest and (Revoked' - Revoked).from = q.start
   and Revoked in Revoked' and Filed' = Filed and Granted' = Granted and swiped' = swiped and entered' = entered and clockSame) }
pred enteredEffect { all q: Swipe | q.outcome = Entered implies
  (entered' = entered + q.guest -> Clock.now
   and (some p: Granted | p.visitor = q.guest and p.swiped' = plus[p.swiped, 1] and (all o: Pass - p | o.swiped' = o.swiped))
   and Filed' = Filed and Granted' = Granted and Revoked' = Revoked and clockSame) }
pred tickedEffect { all q: Tick | Clock.now' = plus[Clock.now, q.hours]
   and Filed' = Filed and Granted' = Granted and Revoked' = Revoked and swiped' = swiped and entered' = entered }
pred refusedChangesNothing { some answer - (Waiting + Active + Approved + Withdrawn + Entered) implies unchanged }
pred idleChangesNothing { no Request implies unchanged }
check appliedEffect_any         { (inv and ranges) implies appliedEffect }         for 3 but 5 Int, 1 Request, 2 steps
check approvedEffect_any        { (inv and ranges) implies approvedEffect }        for 3 but 5 Int, 1 Request, 2 steps
check revokedEffect_any         { (inv and ranges) implies revokedEffect }         for 3 but 5 Int, 1 Request, 2 steps
check enteredEffect_any         { (inv and ranges) implies enteredEffect }         for 3 but 5 Int, 1 Request, 2 steps
check tickedEffect_any          { (inv and ranges) implies tickedEffect }          for 3 but 5 Int, 1 Request, 2 steps
check refusedChangesNothing_any { (inv and ranges) implies refusedChangesNothing } for 3 but 5 Int, 1 Request, 2 steps
check idleChangesNothing_any    { (inv and ranges) implies idleChangesNothing }    for 3 but 5 Int, 1 Request, 2 steps

-- ═════ 5c. 人说过的边界再说一遍（K7）：照原文的话写，不借判定里的谓词 ═════
pred acceptedApply[q: Apply] { q.outcome in Waiting + Active }
-- 第 2 句：最长 maxHours 小时，正好这么长不算太长；更长的不收
pred longestIsOk { all q: Apply | (q.hours = maxHours implies q.outcome != TooLong) and (q.hours > maxHours implies not acceptedApply[q]) }
-- 第 3 句：最多提前 maxDaysAhead 天（按每天小时数算），正好那么早不算太早；更早的不收
-- （用“开始减现在”说：开始和现在都不小于 0 时它不会绕回；写成“现在加天数”在现在大时会绕回，检查出过假反例）
pred earliestIsOk { all q: Apply | q.start >= Clock.now implies
                      ((minus[q.start, Clock.now] = mul[maxDaysAhead, hoursPerDay] implies q.outcome != TooEarly)
                       and (minus[q.start, Clock.now] > mul[maxDaysAhead, hoursPerDay] implies not acceptedApply[q])) }
-- 第 4 句：普通员工申请的等批，前台申请的直接生效；只有前台能批
pred deskApplyActive { all q: Apply | acceptedApply[q] implies (q.outcome = Active iff q.who in Desk) }
pred onlyDeskApproves { all q: Approve | q.outcome = Approved implies q.who in Desk }
-- 第 5 句：到了开始的时间还没人批，就批不了了（正好到开始那一刻算作废）
pred voidAtStart { all q: Approve | Clock.now >= q.start implies q.outcome != Approved }
-- 第 7 句：手上已经挂着 maxPending - 1 张，再申请一张不算挂太多；已经挂满的再申请不收
pred pendingLimitEdge { all q: Apply |
  (#{ p: Filed - Revoked | p.owner = q.who and Clock.now < p.fin and (p in Granted or Clock.now < p.from) } >= maxPending implies not acceptedApply[q])
  and (#{ p: Filed - Revoked | p.owner = q.who and Clock.now < p.fin and (p in Granted or Clock.now < p.from) } < maxPending implies q.outcome != TooMany) }
-- 第 8 句、第 9 句：只有在证上的时间里能进：开始那一刻能进，结束那一刻不能进
pred enterOnlyInTime { all q: Swipe | q.outcome = Entered implies
  (some p: Granted - Revoked | p.visitor = q.guest and p.from <= Clock.now and Clock.now < plus[p.from, p.span]) }
pred noEntryAtEnd { all q: Swipe | (all p: Filed | p.visitor = q.guest implies (Clock.now >= plus[p.from, p.span] or Clock.now < p.from)) implies q.outcome != Entered }
-- 第 10 句：员工能撤自己的，前台能撤任何人的；刷进去过的谁都撤不了
pred revokeWho { all q: Revoke | q.outcome = Withdrawn implies (q.who in Desk or (some p: Filed | p.visitor = q.guest and p.from = q.start and p.owner = q.who and p not in Revoked)) }
pred enteredCannotRevoke { all q: Revoke | (some p: Filed - Revoked | p.visitor = q.guest and p.from = q.start and p.swiped > 0) implies q.outcome != Withdrawn }
check longestIsOk_any         { (inv and ranges) implies longestIsOk }         for 3 but 5 Int, 1 Request, 2 steps
check earliestIsOk_any        { (inv and ranges) implies earliestIsOk }        for 3 but 5 Int, 1 Request, 2 steps
check deskApplyActive_any     { (inv and ranges) implies deskApplyActive }     for 3 but 5 Int, 1 Request, 2 steps
check onlyDeskApproves_any    { (inv and ranges) implies onlyDeskApproves }    for 3 but 5 Int, 1 Request, 2 steps
check voidAtStart_any         { (inv and ranges) implies voidAtStart }         for 3 but 5 Int, 1 Request, 2 steps
check pendingLimitEdge_any    { (inv and ranges) implies pendingLimitEdge }    for 3 but 5 Int, 1 Request, 2 steps
check enterOnlyInTime_any     { (inv and ranges) implies enterOnlyInTime }     for 3 but 5 Int, 1 Request, 2 steps
check noEntryAtEnd_any        { (inv and ranges) implies noEntryAtEnd }        for 3 but 5 Int, 1 Request, 2 steps
check revokeWho_any           { (inv and ranges) implies revokeWho }           for 3 but 5 Int, 1 Request, 2 steps
check enteredCannotRevoke_any { (inv and ranges) implies enteredCannotRevoke } for 3 but 5 Int, 1 Request, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 要给人看、给驱动用的序列，用 scene 把回答记进 Reply；检查不带它。
one sig Reply { var given: lone Outcome }
pred scene { init and always Reply.given = answer }

-- 步数：最深的场景要几个请求，步数就取它加 1（最后一刻原地不动才能绕回）
run Apply_Waiting      { scene and eventually (some Apply and Reply.given = Waiting) }      for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_Active       { scene and eventually (some Apply and Reply.given = Active) }       for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLong      { scene and eventually (some Apply and Reply.given = TooLong) }      for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLate      { scene and eventually (some Apply and Reply.given = TooLate) }      for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooEarly     { scene and eventually (some Apply and Reply.given = TooEarly) }     for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_Overlap      { scene and eventually (some Apply and Reply.given = Overlap) }      for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooMany      { scene and eventually (some Apply and Reply.given = TooMany) }      for 3 but 5 Int, 5 Request, 4..4 steps   -- 挂满 2 张再申请：3 个请求
run Approve_Approved   { scene and eventually (some Approve and Reply.given = Approved) }   for 3 but 5 Int, 5 Request, 1..4 steps
run Approve_NotDesk    { scene and eventually (some Approve and Reply.given = NotDesk) }    for 3 but 5 Int, 5 Request, 1..4 steps
run Approve_NoSuchPass { scene and eventually (some Approve and Reply.given = NoSuchPass) } for 3 but 5 Int, 5 Request, 1..4 steps
run Approve_AlreadyApproved { scene and eventually (some Approve and Reply.given = AlreadyApproved) } for 3 but 5 Int, 5 Request, 1..4 steps
run Revoke_Revoked     { scene and eventually (some Revoke and Reply.given = Withdrawn) }    for 3 but 5 Int, 5 Request, 1..4 steps
run Revoke_NotYours    { scene and eventually (some Revoke and Reply.given = NotYours) }    for 3 but 5 Int, 5 Request, 1..4 steps
run Revoke_AlreadyIn   { scene and eventually (some Revoke and Reply.given = AlreadyIn) }   for 3 but 5 Int, 5 Request, 1..5 steps
-- 第 10 句两半：普通员工撤自己的；前台撤别人的
run Revoke_ownByStaff  { scene and eventually (some q: Revoke | q.who not in Desk and Reply.given = Withdrawn) } for 3 but 5 Int, 5 Request, 1..4 steps
run Revoke_othersByDesk { scene and eventually (some q: Revoke | q.who in Desk and q.who not in target[q.guest, q.start].owner and Reply.given = Withdrawn) } for 3 but 5 Int, 5 Request, 1..4 steps
-- 定的边界：同一客人两张证首尾相接（一张结束那一刻另一张开始）不算叠
run Apply_backToBack   { scene and eventually (some q: Apply | (q.outcome in Waiting + Active) and Reply.given in Waiting + Active
                          and (some p: live | p.visitor = q.guest and p.fin = q.start)) } for 3 but 5 Int, 5 Request, 1..4 steps
run Revoke_NoSuchPass  { scene and eventually (some Revoke and Reply.given = NoSuchPass) }  for 3 but 5 Int, 5 Request, 1..4 steps
run Swipe_Entered      { scene and eventually (some Swipe and Reply.given = Entered) }      for 3 but 5 Int, 5 Request, 1..4 steps
run Swipe_NoValidPass  { scene and eventually (some Swipe and Reply.given = NoValidPass) }  for 3 but 5 Int, 5 Request, 1..4 steps
run Swipe_SwipesFull   { scene and eventually (some Swipe and Reply.given = SwipesFull) }   for 3 but 5 Int, 5 Request, 6..6 steps   -- 前台申请 + 刷 3 次 + 第 4 次：5 个请求
run Tick_              { scene and eventually some Tick }                                   for 3 but 5 Int, 5 Request, 1..4 steps
-- 待批的证到开始自动作废：批晚了答“没有这张”
run Approve_tooLate    { scene and eventually (some q: Approve | Reply.given = NoSuchPass and (some p: Filed - Revoked | p.visitor = q.guest and p.from = q.start)) } for 3 but 5 Int, 5 Request, 1..5 steps
-- 证过了结束时间：刷不进
run Swipe_afterEnd     { scene and eventually (some q: Swipe | Reply.given = NoValidPass and (some p: Granted | p.visitor = q.guest and p.swiped > 0)) } for 3 but 5 Int, 5 Request, 1..6 steps

-- 两条拒绝同时成立时答哪个（钉住的是写模型的人定的次序，由人来认）
fun applyHolds[q: Apply]: set Outcome {
  (tooLong[q] => TooLong else none) + (tooLate[q] => TooLate else none) + (tooEarly[q] => TooEarly else none)
  + (overlaps[q] => Overlap else none) + (tooMany[q] => TooMany else none)
}
pred applyBoth[c: set Outcome] { some q: Apply | applyHolds[q] = c }
run Apply_TooLong_TooLate   { scene and eventually (applyBoth[TooLong + TooLate] and Reply.given = TooLong) }   for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLong_TooEarly  { scene and eventually (applyBoth[TooLong + TooEarly] and Reply.given = TooLong) }  for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLong_Overlap   { scene and eventually (applyBoth[TooLong + Overlap] and Reply.given = TooLong) }   for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLong_TooMany   { scene and eventually (applyBoth[TooLong + TooMany] and Reply.given = TooLong) }   for 3 but 5 Int, 5 Request, 4..4 steps
run Apply_TooLate_Overlap   { scene and eventually (applyBoth[TooLate + Overlap] and Reply.given = TooLate) }   for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooLate_TooMany   { scene and eventually (applyBoth[TooLate + TooMany] and Reply.given = TooLate) }   for 3 but 5 Int, 5 Request, 4..4 steps
run Apply_TooEarly_Overlap  { scene and eventually (applyBoth[TooEarly + Overlap] and Reply.given = TooEarly) } for 3 but 5 Int, 5 Request, 1..4 steps
run Apply_TooEarly_TooMany  { scene and eventually (applyBoth[TooEarly + TooMany] and Reply.given = TooEarly) } for 3 but 5 Int, 5 Request, 4..4 steps
run Apply_Overlap_TooMany   { scene and eventually (applyBoth[Overlap + TooMany] and Reply.given = Overlap) }   for 3 but 5 Int, 5 Request, 4..4 steps
-- 太晚和太早互斥：“N 步内没找到”不算证明，用合法状态来证
check TooLate_TooEarly_never { (inv and ranges) implies not (some q: Apply | tooLate[q] and tooEarly[q]) } for 3 but 5 Int, 1 Request, 2 steps
-- 批：不是前台和没有这张、不是前台和已经批过
run Approve_NotDesk_NoSuchPass      { scene and eventually (some q: Approve | q.who not in Desk and no target[q.guest, q.start] and Reply.given = NotDesk) } for 3 but 5 Int, 5 Request, 1..4 steps
run Approve_NotDesk_AlreadyApproved { scene and eventually (some q: Approve | q.who not in Desk and some target[q.guest, q.start] & Granted and Reply.given = NotDesk) } for 3 but 5 Int, 5 Request, 1..4 steps
-- 撤：不是你的又已经进过
run Revoke_NotYours_AlreadyIn { scene and eventually (some q: Revoke | q.who not in Desk + target[q.guest, q.start].owner
                                 and (some p: target[q.guest, q.start] | p.swiped > 0) and Reply.given = NotYours) } for 3 but 5 Int, 5 Request, 1..5 steps
