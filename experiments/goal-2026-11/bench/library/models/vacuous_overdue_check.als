-- 图书角。状态挂在名词上；请求一种一个 sig；回答是算出来的，不存。
-- 没建模：时间只到“天”；重启；并发（要求 7）。

fun overdueAfter: Int { 14 }
fun maxBooks: Int { 3 }

-- ═════ 1. 名词和状态 ═════
sig Person { var holding: set Book }       -- 这个人借着哪些书
sig Book { var borrowedOn: set Int }       -- 哪天借走的；没借出就没有（“最多一个”由 oneDatePerBook 查）
var sig Catalog in Book {}                 -- 图书角有的书（借出去的也算）
one sig Clock { var today: one Int }

-- ═════ 2. 环境：外面会来什么 ═════
var abstract sig Request {}                -- 命令里 Request 的个数要 ≥ 种类数（这里 4）
var lone sig Shelve extends Request { var book: one Book }
var lone sig Borrow extends Request { var who: one Person, var book: one Book }
var lone sig Return extends Request { var who: one Person, var book: one Book }
var lone sig AdvanceDay extends Request { var days: one Int }
var sig SaveFails in Shelve + Borrow + Return {}   -- 这一次正好存不进去
fact environment { always {
  lone Request                                                  -- 一刻最多来一个，也可以一个都不来
  all d: AdvanceDay | d.days > 0
  all d: AdvanceDay | plus[Clock.today, d.days] > Clock.today   -- 【脚手架】整数只有 6 位，别让日子绕回去
}}

-- ═════ 3. 判定：只看这一刻，这个请求该得什么（这一段没有 ' ） ═════
abstract sig Outcome {}
one sig Shelved, AlreadyThere, Borrowed, NoSuchBook, TakenByOther, HasOverdue, AtLimit, Returned, NotHolding, NotSaved extends Outcome {}

pred overdue[b: Book] { some d: b.borrowedOn | minus[Clock.today, d] >= overdueAfter }  -- 要求 2：正好到点算超期
fun overduePeople: set Person { { p: Person | some b: p.holding | overdue[b] } }

pred missing[b: Book]        { b not in Catalog }          -- 要求 6
pred taken[b: Book]          { b in Person.holding }       -- 要求 6
pred owesOverdue[p: Person]  { p in overduePeople }        -- 要求 3
pred full[p: Person]         { #p.holding >= maxBooks }    -- 要求 1

fun Shelve.outcome: one Outcome {
  this.book in Catalog => AlreadyThere else
  this in SaveFails => NotSaved else Shelved               -- 要求 5
}
-- 几条同时成立时先说哪个。设计只说了一处（超期先于借满），其余次序是写模型的人定的。
fun Borrow.outcome: one Outcome {
  missing[this.book] => NoSuchBook else
  taken[this.book] => TakenByOther else
  owesOverdue[this.who] => HasOverdue else
  full[this.who] => AtLimit else
  this in SaveFails => NotSaved else Borrowed              -- 要求 5
}
fun Return.outcome: one Outcome {
  this.book not in this.who.holding => NotHolding else
  this in SaveFails => NotSaved else Returned              -- 要求 5
}

-- ═════ 4. 变化：每个会变的东西一行，下一刻 = 这一刻 + 进来的 − 出去的 ═════
fun okShelve: set Shelve { { q: Shelve | q.outcome = Shelved } }    -- 这一刻办成的请求；没有就是空的
fun okBorrow: set Borrow { { q: Borrow | q.outcome = Borrowed } }
fun okReturn: set Return { { q: Return | q.outcome = Returned } }

pred init { no Catalog and no holding and no borrowedOn and Clock.today = 0 }
fact step { always {
  Catalog' = Catalog + okShelve.book
  holding' = holding + okBorrow.who -> okBorrow.book - okReturn.who -> okReturn.book
  borrowedOn' = borrowedOn ++ okBorrow.book -> Clock.today - okReturn.book -> Int
  Clock.today' = (some AdvanceDay => plus[Clock.today, AdvanceDay.days] else Clock.today)
}}

-- ═════ 5. 应该成立的：每条只看一刻（或一步） ═════
pred withinLimit       { all p: Person | #p.holding <= maxBooks }
pred oneHolderPerBook  { all b: Book | lone holding.b }
pred heldAreInCatalog  { Person.holding in Catalog }
pred datesMatchHolding { borrowedOn.Int = Person.holding }      -- 有借日的书正好是被借着的书
pred oneDatePerBook   { all b: Book | lone b.borrowedOn }
pred overdueCannotBorrow { all q: Borrow | q.who in overduePeople implies q.outcome != Borrowed }
pred unchanged { Catalog' = Catalog and holding' = holding and borrowedOn' = borrowedOn and Clock.today' = Clock.today }
pred failedSaveChangesNothing { some SaveFails implies unchanged }

-- 归纳：开头成立（1 步）；全部规则成立的任意一刻，走一步，每条规则还成立（2 步）。都过，对任意长的序列都成立。
pred inv { withinLimit and oneHolderPerBook and heldAreInCatalog and datesMatchHolding and oneDatePerBook }
check withinLimit_init       { init implies withinLimit }       for 4 but 3 Person, 6 Int, 1 steps
check withinLimit_step       { inv implies after withinLimit }  for 4 but 3 Person, 6 Int, 2 steps
check oneHolderPerBook_init  { init implies oneHolderPerBook }      for 4 but 3 Person, 6 Int, 1 steps
check oneHolderPerBook_step  { inv implies after oneHolderPerBook } for 4 but 3 Person, 6 Int, 2 steps
check heldAreInCatalog_init  { init implies heldAreInCatalog }      for 4 but 3 Person, 6 Int, 1 steps
check heldAreInCatalog_step  { inv implies after heldAreInCatalog } for 4 but 3 Person, 6 Int, 2 steps
check datesMatchHolding_init { init implies datesMatchHolding }      for 4 but 3 Person, 6 Int, 1 steps
check datesMatchHolding_step { inv implies after datesMatchHolding } for 4 but 3 Person, 6 Int, 2 steps
check oneDatePerBook_init    { init implies oneDatePerBook }      for 4 but 3 Person, 6 Int, 1 steps
check oneDatePerBook_step    { inv implies after oneDatePerBook } for 4 but 3 Person, 6 Int, 2 steps
-- 只说一刻或一步的规则，不用归纳，对任意一刻直接查。要 2 步：办成的请求会改状态，1 步的序列只能原地不动，装不下它。
check overdueCannotBorrow_any      { (inv and some q: Borrow | owesOverdue[q.who]) implies overdueCannotBorrow }      for 4 but 3 Person, 0 Book, 6 Int, 2 steps  -- 【埋的】范围里没有书，超期的人不可能出现，前提永远不成立
check failedSaveChangesNothing_any { inv implies failedSaveChangesNothing } for 4 but 3 Person, 6 Int, 2 steps

-- ═════ 6. 必须走得到的：每种请求的每种回答 ═════
-- 回答是算出来的，实例里没有。要给人看、给驱动用的序列，用 scene 把它记进 Reply；检查不带它，所以检查的反例里 Reply.given 是没约束的，不要看。
one sig Reply { var given: lone Outcome }
fun answer: set Outcome {
  { r: Outcome | (some q: Shelve | q.outcome = r) or (some q: Borrow | q.outcome = r) or (some q: Return | q.outcome = r) }
}
pred scene { init and always Reply.given = answer }

run Shelve_Shelved      { scene and eventually (some Shelve and Reply.given = Shelved) }      for 4 but 3 Person, 6 Int, 1..7 steps
run Shelve_AlreadyThere { scene and eventually (some Shelve and Reply.given = AlreadyThere) } for 4 but 3 Person, 6 Int, 1..7 steps
run Shelve_NotSaved     { scene and eventually (some Shelve and Reply.given = NotSaved) }     for 4 but 3 Person, 6 Int, 1..7 steps
run Borrow_Borrowed     { scene and eventually (some Borrow and Reply.given = Borrowed) }     for 4 but 3 Person, 6 Int, 1..7 steps
run Borrow_NoSuchBook   { scene and eventually (some Borrow and Reply.given = NoSuchBook) }   for 4 but 3 Person, 6 Int, 1..7 steps
run Borrow_TakenByOther { scene and eventually (some Borrow and Reply.given = TakenByOther) } for 4 but 3 Person, 6 Int, 1..7 steps
run Borrow_HasOverdue   { scene and eventually (some Borrow and Reply.given = HasOverdue) }   for 4 but 3 Person, 6 Int, 1..7 steps
run Borrow_AtLimit      { scene and eventually (some Borrow and Reply.given = AtLimit) }      for 4 but 3 Person, 6 Int, 1..10 steps  -- 第 4 次借书要 8 步
run Borrow_NotSaved     { scene and eventually (some Borrow and Reply.given = NotSaved) }     for 4 but 3 Person, 6 Int, 1..7 steps
run Return_Returned     { scene and eventually (some Return and Reply.given = Returned) }     for 4 but 3 Person, 6 Int, 1..7 steps
run Return_NotHolding   { scene and eventually (some Return and Reply.given = NotHolding) }   for 4 but 3 Person, 6 Int, 1..7 steps
run Return_NotSaved     { scene and eventually (some Return and Reply.given = NotSaved) }     for 4 but 3 Person, 6 Int, 1..7 steps
run AdvanceDay_         { scene and eventually some AdvanceDay }                             for 4 but 3 Person, 6 Int, 1..7 steps

-- 两条拒绝同时成立时答哪个
fun holds[p: Person, b: Book]: set Outcome {
  (missing[b] => NoSuchBook else none) + (taken[b] => TakenByOther else none)
  + (owesOverdue[p] => HasOverdue else none) + (full[p] => AtLimit else none)
}
pred bothHold[c: set Outcome] { some q: Borrow | holds[q.who, q.book] = c }
run NoSuchBook_TakenByOther { scene and eventually bothHold[NoSuchBook + TakenByOther] } for 4 but 3 Person, 6 Int, 1..10 steps
-- 上面这一对走不到。“N 步内没找到”不算证明；它是一条“绝不发生”，用合法状态来证。
check NoSuchBook_TakenByOther_never { inv implies not bothHold[NoSuchBook + TakenByOther] } for 4 but 3 Person, 6 Int, 2 steps
run NoSuchBook_HasOverdue   { scene and eventually bothHold[NoSuchBook + HasOverdue] }   for 4 but 3 Person, 6 Int, 1..10 steps
run NoSuchBook_AtLimit      { scene and eventually bothHold[NoSuchBook + AtLimit] }      for 4 but 3 Person, 6 Int, 1..10 steps
run TakenByOther_HasOverdue { scene and eventually bothHold[TakenByOther + HasOverdue] } for 4 but 3 Person, 6 Int, 1..10 steps
run TakenByOther_AtLimit    { scene and eventually bothHold[TakenByOther + AtLimit] }    for 4 but 3 Person, 6 Int, 1..10 steps
run HasOverdue_AtLimit      { scene and eventually bothHold[HasOverdue + AtLimit] }      for 4 but 3 Person, 6 Int, 1..10 steps
