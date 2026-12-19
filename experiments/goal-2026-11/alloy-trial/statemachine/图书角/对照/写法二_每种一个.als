-- 图书角（写法二）：状态挂在名词上；请求按种类分开，各带各的字段；回答不存，是算出来的。
-- 没建模：时间只到“天”；重启（账上的东西全是存下来的）；并发（要求 7）。

fun 超期天数: Int { 14 }
fun 最多几本: Int { 3 }

-- ═════ 一、有什么，各自记着什么 ═════
sig 人 { var 手上: set 书 }        -- 这个人借着哪些书
sig 书 { var 借日: lone Int }      -- 哪天借走的；没借出就没有
var sig 架上 in 书 {}              -- 图书角有的书（借出去的也算）
one sig 日历 { var 今天: one Int }

-- ═════ 二、外面会来什么（环境） ═════
var abstract sig 请求 {}
var lone sig 上架 extends 请求 { var 上哪本: one 书 }
var lone sig 借书 extends 请求 { var 借的人: one 人, var 借哪本: one 书 }
var lone sig 还书 extends 请求 { var 还的人: one 人, var 还哪本: one 书 }
var lone sig 过天 extends 请求 { var 几天: one Int }
var sig 存不进去 in 上架 + 借书 + 还书 {}   -- 这一次正好存不进去
fact 环境 { always {
  lone 请求                                               -- 一刻最多来一个
  all d: 过天 | d.几天 > 0
  all d: 过天 | plus[日历.今天, d.几天] > 日历.今天       -- 【脚手架】数只有 6 位，别让日子绕回去
}}

-- ═════ 三、判定：只看这一刻，这个请求该得什么（这一段没有“下一刻”） ═════
abstract sig 结果 {}
one sig 上架了, 已经有了, 借到, 没这本书, 被人借走了, 借满了, 有书超期未还, 还了, 没借过, 没存上 extends 结果 {}

pred 超期[b: 书] { some b.借日 and minus[日历.今天, b.借日] >= 超期天数 }  -- 要求 2：正好到点算超期
fun 超期名单: set 人 { { p: 人 | some b: p.手上 | 超期[b] } }

pred 条_没这本书[p: 人, b: 书]     { b not in 架上 }            -- 要求 6
pred 条_被人借走了[p: 人, b: 书]   { b in 人.手上 }             -- 要求 6
pred 条_有书超期未还[p: 人, b: 书] { p in 超期名单 }            -- 要求 3
pred 条_借满了[p: 人, b: 书]       { #p.手上 >= 最多几本 }      -- 要求 1

fun 上架.该得: one 结果 {
  this.上哪本 in 架上 => 已经有了 else
  this in 存不进去 => 没存上 else 上架了                         -- 要求 5
}
-- 几条同时成立时先说哪个。设计只说了一处（超期先于借满），其余次序是写模型的人定的。
fun 借书.该得: one 结果 {
  let p = this.借的人, b = this.借哪本 |
  条_没这本书[p, b] => 没这本书 else
  条_被人借走了[p, b] => 被人借走了 else
  条_有书超期未还[p, b] => 有书超期未还 else
  条_借满了[p, b] => 借满了 else
  this in 存不进去 => 没存上 else 借到                           -- 要求 5
}
fun 还书.该得: one 结果 {
  this.还哪本 not in this.还的人.手上 => 没借过 else
  this in 存不进去 => 没存上 else 还了                           -- 要求 5
}

-- ═════ 四、变化：每样会变的东西一行，“下一刻 = 这一刻 + 进来的 − 出去的” ═════
fun 上成: set 上架 { { q: 上架 | q.该得 = 上架了 } }   -- 这一刻办成的请求；没有就是空的
fun 借成: set 借书 { { q: 借书 | q.该得 = 借到 } }
fun 还成: set 还书 { { q: 还书 | q.该得 = 还了 } }

pred 开头 { no 架上 and no 手上 and no 借日 and 日历.今天 = 0 }
fact 变化 { always {
  架上' = 架上 + 上成.上哪本
  手上' = 手上 + 借成.借的人 -> 借成.借哪本 - 还成.还的人 -> 还成.还哪本
  借日' = 借日 ++ 借成.借哪本 -> 日历.今天 - 还成.还哪本 -> Int
  日历.今天' = (some 过天 => plus[日历.今天, 过天.几天] else 日历.今天)
}}

-- ═════ 绝不能发生的 ═════
pred 账没变 { 架上' = 架上 and 手上' = 手上 and 借日' = 借日 and 日历.今天' = 日历.今天 }
pred 最多三本         { all p: 人 | #p.手上 <= 最多几本 }
pred 一本只在一人手上 { all b: 书 | lone 手上.b }
pred 借的都在架上     { 人.手上 in 架上 }
pred 借日对得上       { 借日.Int = 人.手上 }                    -- 有借日的书正好是被借着的书
pred 超期的人借不到   { all q: 借书 | q.借的人 in 超期名单 implies q.该得 != 借到 }
pred 存不进去就没变   { some 存不进去 implies 账没变 }

check 最多三本         { 开头 implies always 最多三本 }         for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps  -- 第 4 次借书要 8 步
check 一本只在一人手上 { 开头 implies always 一本只在一人手上 } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
check 超期的人借不到   { 开头 implies always 超期的人借不到 }   for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
check 存不进去就没变   { 开头 implies always 存不进去就没变 }   for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
check 借的都在架上     { 开头 implies always 借的都在架上 }     for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
check 借日对得上       { 开头 implies always 借日对得上 }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps

-- ═════ 必须能发生的：每种请求的每种回答 ═════
run 上架_上架了   { 开头 and eventually (some q: 上架 | q.该得 = 上架了) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 上架_已经有了 { 开头 and eventually (some q: 上架 | q.该得 = 已经有了) }     for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 上架_没存上   { 开头 and eventually (some q: 上架 | q.该得 = 没存上) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 借书_借到     { 开头 and eventually (some q: 借书 | q.该得 = 借到) }         for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 借书_没这本书 { 开头 and eventually (some q: 借书 | q.该得 = 没这本书) }     for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 借书_被人借走了 { 开头 and eventually (some q: 借书 | q.该得 = 被人借走了) } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 借书_有书超期未还 { 开头 and eventually (some q: 借书 | q.该得 = 有书超期未还) } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 借书_借满了   { 开头 and eventually (some q: 借书 | q.该得 = 借满了) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 借书_没存上   { 开头 and eventually (some q: 借书 | q.该得 = 没存上) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 还书_还了     { 开头 and eventually (some q: 还书 | q.该得 = 还了) }         for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 还书_没借过   { 开头 and eventually (some q: 还书 | q.该得 = 没借过) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 还书_没存上   { 开头 and eventually (some q: 还书 | q.该得 = 没存上) }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps
run 过天          { 开头 and eventually some 过天 }                            for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..7 steps

-- ═════ 两条拒绝同时成立时答哪个 ═════
fun 成立的条[p: 人, b: 书]: set 结果 {
  (条_没这本书[p, b] => 没这本书 else none) + (条_被人借走了[p, b] => 被人借走了 else none)
  + (条_有书超期未还[p, b] => 有书超期未还 else none) + (条_借满了[p, b] => 借满了 else none)
}
pred 借书时成立[c: set 结果] { some q: 借书 | 成立的条[q.借的人, q.借哪本] = c }
run 没这本书_被人借走了   { 开头 and eventually 借书时成立[没这本书 + 被人借走了] }     for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 没这本书_有书超期未还 { 开头 and eventually 借书时成立[没这本书 + 有书超期未还] }   for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 没这本书_借满了       { 开头 and eventually 借书时成立[没这本书 + 借满了] }         for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 被人借走了_有书超期未还 { 开头 and eventually 借书时成立[被人借走了 + 有书超期未还] } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 被人借走了_借满了     { 开头 and eventually 借书时成立[被人借走了 + 借满了] }       for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps
run 有书超期未还_借满了   { 开头 and eventually 借书时成立[有书超期未还 + 借满了] }     for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 1..10 steps

-- ═════ 归纳：不从开头出发，从任意一刻出发走一步（对任意长的序列都算数） ═════
check 归纳_最多三本         { 最多三本 implies after 最多三本 }                 for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 归纳_一本只在一人手上 { 一本只在一人手上 implies after 一本只在一人手上 } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 归纳_借的都在架上     { 借的都在架上 implies after 借的都在架上 }         for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 归纳_借日对得上_单独  { 借日对得上 implies after 借日对得上 }             for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 归纳_借日对得上       { (借日对得上 and 一本只在一人手上) implies after 借日对得上 } for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 任意一刻_超期的人借不到 { 超期的人借不到 }                                for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
check 任意一刻_存不进去就没变 { 存不进去就没变 }                                for 4 but 3 人, 1 上架, 1 借书, 1 还书, 1 过天, 6 Int, 2 steps
