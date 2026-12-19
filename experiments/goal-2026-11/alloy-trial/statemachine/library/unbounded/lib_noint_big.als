-- 图书角去掉日子和超期，不用整数
sig Person { var holding: set Book }
sig Book {}
var sig Catalog in Book {}

var abstract sig Request {}
var lone sig Shelve extends Request { var book: one Book }
var lone sig Borrow extends Request { var who: one Person, var book: one Book }
var lone sig Return extends Request { var who: one Person, var book: one Book }
var sig SaveFails in Request {}
fact environment { always lone Request }

abstract sig Outcome {}
one sig Shelved, AlreadyThere, Borrowed, NoSuchBook, TakenByOther, AtLimit, Returned, NotHolding, NotSaved extends Outcome {}

pred missing[b: Book] { b not in Catalog }
pred taken[b: Book]   { b in Person.holding }
pred full[p: Person]  { some disj a, b, c: Book | a + b + c in p.holding }   -- 至少三本

fun Shelve.outcome: one Outcome { this.book in Catalog => AlreadyThere else this in SaveFails => NotSaved else Shelved }
fun Borrow.outcome: one Outcome {
  missing[this.book] => NoSuchBook else
  taken[this.book] => TakenByOther else
  full[this.who] => AtLimit else
  this in SaveFails => NotSaved else Borrowed
}
fun Return.outcome: one Outcome { this.book not in this.who.holding => NotHolding else this in SaveFails => NotSaved else Returned }

fun okShelve: set Shelve { { q: Shelve | q.outcome = Shelved } }
fun okBorrow: set Borrow { { q: Borrow | q.outcome = Borrowed } }
fun okReturn: set Return { { q: Return | q.outcome = Returned } }

pred init { no Catalog and no holding }
fact step { always {
  Catalog' = Catalog + okShelve.book
  holding' = holding + okBorrow.who -> okBorrow.book - okReturn.who -> okReturn.book
}}

pred withinLimit      { all p: Person | no disj a, b, c, d: Book | a + b + c + d in p.holding }
pred oneHolderPerBook { all b: Book | lone holding.b }
pred heldAreInCatalog { Person.holding in Catalog }
pred inv { withinLimit and oneHolderPerBook and heldAreInCatalog }

check U_inv { init implies always inv } for 5 but 4 Person, 1.. steps
run U_AtLimit { init and eventually (some q: Borrow | q.outcome = AtLimit) } for 5 but 4 Person, 1.. steps
run U_NoSuchBook_TakenByOther { init and eventually (some q: Borrow | missing[q.book] and taken[q.book]) } for 5 but 4 Person, 1.. steps
