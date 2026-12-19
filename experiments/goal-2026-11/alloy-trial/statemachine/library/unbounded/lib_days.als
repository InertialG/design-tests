-- 图书角，日子不用整数：Day 是一排有先后的原子；“满 2 天算超期”（原来是 14）
open util/ordering[Day]
sig Day {}
sig Person { var holding: set Book }
sig Book { var borrowedOn: set Day }
var sig Catalog in Book {}
one sig Clock { var today: one Day }

var abstract sig Request {}
var lone sig Shelve extends Request { var book: one Book }
var lone sig Borrow extends Request { var who: one Person, var book: one Book }
var lone sig Return extends Request { var who: one Person, var book: one Book }
var lone sig AdvanceDay extends Request { var to: one Day }
var sig SaveFails in Shelve + Borrow + Return {}
fact environment { always {
  lone Request
  all d: AdvanceDay | d.to in Clock.today.nexts
}}

abstract sig Outcome {}
one sig Shelved, AlreadyThere, Borrowed, NoSuchBook, TakenByOther, HasOverdue, AtLimit, Returned, NotHolding, NotSaved extends Outcome {}

pred overdue[b: Book] { some d: b.borrowedOn | Clock.today in d.next.next.*next }
fun overduePeople: set Person { { p: Person | some b: p.holding | overdue[b] } }
pred missing[b: Book]       { b not in Catalog }
pred taken[b: Book]         { b in Person.holding }
pred owesOverdue[p: Person] { p in overduePeople }
pred full[p: Person]        { some disj a, b, c: Book | a + b + c in p.holding }

fun Shelve.outcome: one Outcome { this.book in Catalog => AlreadyThere else this in SaveFails => NotSaved else Shelved }
fun Borrow.outcome: one Outcome {
  missing[this.book] => NoSuchBook else
  taken[this.book] => TakenByOther else
  owesOverdue[this.who] => HasOverdue else
  full[this.who] => AtLimit else
  this in SaveFails => NotSaved else Borrowed
}
fun Return.outcome: one Outcome { this.book not in this.who.holding => NotHolding else this in SaveFails => NotSaved else Returned }

fun okShelve: set Shelve { { q: Shelve | q.outcome = Shelved } }
fun okBorrow: set Borrow { { q: Borrow | q.outcome = Borrowed } }
fun okReturn: set Return { { q: Return | q.outcome = Returned } }

pred init { no Catalog and no holding and no borrowedOn and Clock.today = first }
fact step { always {
  Catalog' = Catalog + okShelve.book
  holding' = holding + okBorrow.who -> okBorrow.book - okReturn.who -> okReturn.book
  borrowedOn' = borrowedOn ++ okBorrow.book -> Clock.today - okReturn.book -> Day
  Clock.today' = (some AdvanceDay => AdvanceDay.to else Clock.today)
}}

pred withinLimit       { all p: Person | no disj a, b, c, d: Book | a + b + c + d in p.holding }
pred oneHolderPerBook  { all b: Book | lone holding.b }
pred heldAreInCatalog  { Person.holding in Catalog }
pred datesMatchHolding { borrowedOn.Day = Person.holding }
pred oneDatePerBook    { all b: Book | lone b.borrowedOn }
pred inv { withinLimit and oneHolderPerBook and heldAreInCatalog and datesMatchHolding and oneDatePerBook }
pred overdueCannotBorrow { all q: Borrow | q.who in overduePeople implies q.outcome != Borrowed }
pred unchanged { Catalog' = Catalog and holding' = holding and borrowedOn' = borrowedOn and Clock.today' = Clock.today }

check U_inv       { init implies always inv }                 for 4 but 3 Person, 5 Day, 1.. steps
check U_overdue   { init implies always overdueCannotBorrow } for 4 but 3 Person, 5 Day, 1.. steps
check U_saveFails { init implies always (some SaveFails implies unchanged) } for 4 but 3 Person, 5 Day, 1.. steps
run U_HasOverdue  { init and eventually (some q: Borrow | q.outcome = HasOverdue) } for 4 but 3 Person, 5 Day, 1.. steps
run U_HasOverdue_AtLimit { init and eventually (some q: Borrow | owesOverdue[q.who] and full[q.who] and not missing[q.book] and not taken[q.book]) } for 4 but 3 Person, 5 Day, 1.. steps
run U_NoSuchBook_TakenByOther { init and eventually (some q: Borrow | missing[q.book] and taken[q.book]) } for 4 but 3 Person, 5 Day, 1.. steps
