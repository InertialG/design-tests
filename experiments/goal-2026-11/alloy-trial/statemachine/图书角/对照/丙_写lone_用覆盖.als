sig 人 {}
sig 书 { var 借者: lone 人 }
var lone sig 借书 { var 借的人: one 人, var 借哪本: one 书 }
pred 开头 { no 借者 }
-- 故意漏掉“已经被人借走就拒绝”：来了就借成
fact 变化 { always { 借者' = 借者 ++ 借书.借哪本 -> 借书.借的人 } }
pred 一本只在一人手上 { all b: 书 | lone b.借者 }
pred 不抢书 { all b: 书 | some b.借者 implies b.借者 in b.借者' }   -- 这里没有还书，借出去的不该换人
check 一本只在一人手上 { 开头 implies always 一本只在一人手上 } for 3 but 1..5 steps
check 不抢书           { 开头 implies always 不抢书 }           for 3 but 1..5 steps
run 第二个人来借同一本 { 开头 and eventually (some q: 借书 | some q.借哪本.借者 and q.借的人 not in q.借哪本.借者) } for 3 but 1..5 steps
