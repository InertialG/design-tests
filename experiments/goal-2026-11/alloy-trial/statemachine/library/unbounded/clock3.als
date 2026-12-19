one sig Clock { var today: one Int }
var lone sig Advance { var days: one Int }
fact environment { always { all d: Advance | d.days > 0 and plus[Clock.today, d.days] > Clock.today } }
pred init { Clock.today = 0 }
fact step { always Clock.today' = (some Advance => plus[Clock.today, Advance.days] else Clock.today) }
check U_nonneg { init implies always Clock.today >= 0 } for 3 but 3 Int, 1.. steps
