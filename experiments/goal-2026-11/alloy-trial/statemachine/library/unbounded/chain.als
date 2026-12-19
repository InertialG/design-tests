-- 要走 11 步才出错：只查 10 步的会漏
open util/ordering[Pos]
sig Pos {}
one sig Token { var at: one Pos }
fact step { always (Token.at' = Token.at or Token.at' = Token.at.next) }
check U_neverLast { Token.at = first implies always Token.at != last } for exactly 12 Pos, 1.. steps
check B_neverLast { Token.at = first implies always Token.at != last } for exactly 12 Pos, 1..10 steps
