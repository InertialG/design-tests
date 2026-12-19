sig Person {}
sig Book { var holder: set Person }
var lone sig Borrow { var who: one Person, var book: one Book }
pred init { no holder }
fun okBorrow: set Borrow { { q: Borrow | no q.book.holder } }
fact step { always { holder' = holder + okBorrow.book -> okBorrow.who } }
pred oneHolder { all b: Book | lone b.holder }
check U_oneHolder { init implies always oneHolder } for 3 but 1.. steps
check U_bad       { init implies always no holder } for 3 but 1.. steps
run   U_reach     { init and eventually some holder } for 3 but 1.. steps
run   U_never     { init and eventually (some b: Book | some disj p, q: Person | p + q in b.holder) } for 3 but 1.. steps
