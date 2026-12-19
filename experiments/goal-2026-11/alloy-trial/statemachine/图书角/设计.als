-- 图书角：七条要求（上架、借书、还书；一人最多三本；满 14 天算超期，有超期的不能再借；存不进去就当没发生）。
-- 没建模：时间只到“天”；重启（账上的东西全是存下来的）；并发（要求 7）。

sig 书 {}
sig 人 {}

-- ═════ 一、状态：账上记着什么 ═════
one sig 账 {
  var 架上: set 书,          -- 图书角有哪些书（借出去的也算）
  var 在借: 人 -> 书,        -- 谁手上有哪本
  var 借日: 书 -> lone Int,  -- 哪天借走的
  var 今天: one Int
}
fact 开头 { no 账.架上 and no 账.在借 and no 账.借日 and 账.今天 = 0 }

-- ═════ 请求：这一刻来了什么，答了什么 ═════
abstract sig 动作 {}
one sig 上架, 借书, 还书, 过天 extends 动作 {}
abstract sig 结果 {}
one sig 上架了, 已经有了, 借到, 没这本书, 被人借走了, 借满了, 有书超期未还, 还了, 没借过, 没存上 extends 结果 {}
one sig 存不进去 {}
one sig 这一步 {
  var 做: lone 动作,          -- 没有 = 这一刻什么都没发生
  var 谁: lone 人, var 哪本: lone 书, var 几天: lone Int,
  var 故障: lone 存不进去,    -- 这一次正好存不进去
  var 得: lone 结果
}
pred 请求是[k: set 动作] { some 这一步.做 & k }
fact 请求的样子 { always {   -- 哪种请求带什么，每个字段一行
  some 这一步.谁 iff 请求是[借书 + 还书]
  some 这一步.哪本 iff 请求是[上架 + 借书 + 还书]
  some 这一步.几天 iff 请求是[过天]
  some 这一步.故障 implies 请求是[上架 + 借书 + 还书]
  请求是[过天] implies 这一步.几天 > 0
  请求是[过天] implies plus[账.今天, 这一步.几天] > 账.今天  -- 【脚手架】数只有 6 位，别让日子绕回去
}}

-- ═════ 二、判定：只看这一刻的账和请求，答什么（这一段没有“下一刻”） ═════
fun 手上[p: 人]: set 书 { p.(账.在借) }
pred 超期[b: 书] { some 账.借日[b] and minus[账.今天, 账.借日[b]] >= 14 }  -- 要求 2：正好到点算超期
fun 超期名单: set 人 { { p: 人 | some b: 手上[p] | 超期[b] } }

pred 条_没这本书[p: 人, b: 书]     { b not in 账.架上 }        -- 要求 6
pred 条_被人借走了[p: 人, b: 书]   { b in 人.(账.在借) }       -- 要求 6
pred 条_有书超期未还[p: 人, b: 书] { p in 超期名单 }           -- 要求 3
pred 条_借满了[p: 人, b: 书]       { #手上[p] >= 3 }           -- 要求 1
-- 几条同时成立时先说哪个。设计只说了一处（超期先于借满），其余次序是写模型的人定的。
fun 借书该得[p: 人, b: 书]: one 结果 {
  条_没这本书[p, b] => 没这本书 else
  条_被人借走了[p, b] => 被人借走了 else
  条_有书超期未还[p, b] => 有书超期未还 else
  条_借满了[p, b] => 借满了 else 借到
}
fun 按账该得: lone 结果 {  -- 先不管存不存得进去
  let p = 这一步.谁, b = 这一步.哪本 |
  请求是[上架] => (b in 账.架上 => 已经有了 else 上架了) else
  请求是[借书] => 借书该得[p, b] else
  请求是[还书] => (b in 手上[p] => 还了 else 没借过) else
  none  -- 过天、什么都没发生：没有回答
}
fun 改账的结果: set 结果 { 上架了 + 借到 + 还了 }
fun 该得: lone 结果 {  -- 要求 5：本该改账却存不进去，答“没存上”
  (some 按账该得 & 改账的结果 and some 这一步.故障) => 没存上 else 按账该得
}
fact 回答 { always 这一步.得 = 该得 }

-- ═════ 三、变化：账上每样东西一行，“下一刻 = 按回答取值，否则照旧” ═════
fact 变化 { always {
  let r = 这一步.得, p = 这一步.谁, b = 这一步.哪本 {
    账.架上' = (r = 上架了 => 账.架上 + b else 账.架上)
    账.在借' = (r = 借到 => 账.在借 + p -> b else r = 还了 => 账.在借 - p -> b else 账.在借)
    账.借日' = (r = 借到 => 账.借日 ++ b -> 账.今天 else r = 还了 => 账.借日 - b -> Int else 账.借日)
    账.今天' = (请求是[过天] => plus[账.今天, 这一步.几天] else 账.今天)
  }
}}

-- ═════ 绝不能发生的 ═════
pred 账没变 { 账.架上' = 账.架上 and 账.在借' = 账.在借 and 账.借日' = 账.借日 and 账.今天' = 账.今天 }
assert 最多三本         { always all p: 人 | #手上[p] <= 3 }
assert 一本只在一人手上 { always all b: 书 | lone 账.在借.b }
assert 超期的人借不到   { always ((请求是[借书] and 这一步.谁 in 超期名单) implies 这一步.得 != 借到) }
assert 没存上就没变     { always (这一步.得 = 没存上 implies 账没变) }
assert 借的都在架上     { always 人.(账.在借) in 账.架上 }
check 最多三本         for 4 but 3 人, 6 Int, 1..10 steps  -- 第 4 次借书要 8 步，步数少于它这条等于没查
check 一本只在一人手上 for 4 but 3 人, 6 Int, 1..7 steps
check 超期的人借不到   for 4 but 3 人, 6 Int, 1..7 steps
check 没存上就没变     for 4 but 3 人, 6 Int, 1..7 steps
check 借的都在架上     for 4 but 3 人, 6 Int, 1..7 steps

-- ═════ 必须能发生的：每种请求的每种回答 ═════
run 上架_上架了   { eventually (请求是[上架] and 这一步.得 = 上架了) }       for 4 but 3 人, 6 Int, 1..7 steps
run 上架_已经有了 { eventually (请求是[上架] and 这一步.得 = 已经有了) }     for 4 but 3 人, 6 Int, 1..7 steps
run 上架_没存上   { eventually (请求是[上架] and 这一步.得 = 没存上) }       for 4 but 3 人, 6 Int, 1..7 steps
run 借书_借到     { eventually (请求是[借书] and 这一步.得 = 借到) }         for 4 but 3 人, 6 Int, 1..7 steps
run 借书_没这本书 { eventually (请求是[借书] and 这一步.得 = 没这本书) }     for 4 but 3 人, 6 Int, 1..7 steps
run 借书_被人借走了 { eventually (请求是[借书] and 这一步.得 = 被人借走了) } for 4 but 3 人, 6 Int, 1..7 steps
run 借书_有书超期未还 { eventually (请求是[借书] and 这一步.得 = 有书超期未还) } for 4 but 3 人, 6 Int, 1..7 steps
run 借书_借满了   { eventually (请求是[借书] and 这一步.得 = 借满了) }       for 4 but 3 人, 6 Int, 1..10 steps
run 借书_没存上   { eventually (请求是[借书] and 这一步.得 = 没存上) }       for 4 but 3 人, 6 Int, 1..7 steps
run 还书_还了     { eventually (请求是[还书] and 这一步.得 = 还了) }         for 4 but 3 人, 6 Int, 1..7 steps
run 还书_没借过   { eventually (请求是[还书] and 这一步.得 = 没借过) }       for 4 but 3 人, 6 Int, 1..7 steps
run 还书_没存上   { eventually (请求是[还书] and 这一步.得 = 没存上) }       for 4 but 3 人, 6 Int, 1..7 steps
run 过天          { eventually 请求是[过天] }                                for 4 but 3 人, 6 Int, 1..7 steps

-- ═════ 两条拒绝同时成立时答哪个 ═════
fun 成立的条: set 结果 {
  let p = 这一步.谁, b = 这一步.哪本 |
  (条_没这本书[p, b] => 没这本书 else none) + (条_被人借走了[p, b] => 被人借走了 else none)
  + (条_有书超期未还[p, b] => 有书超期未还 else none) + (条_借满了[p, b] => 借满了 else none)
}
pred 借书时成立[c: set 结果] { 请求是[借书] and 成立的条 = c }
run 没这本书_被人借走了   { eventually 借书时成立[没这本书 + 被人借走了] }     for 4 but 3 人, 6 Int, 1..10 steps
run 没这本书_有书超期未还 { eventually 借书时成立[没这本书 + 有书超期未还] }   for 4 but 3 人, 6 Int, 1..10 steps
run 没这本书_借满了       { eventually 借书时成立[没这本书 + 借满了] }         for 4 but 3 人, 6 Int, 1..10 steps
run 被人借走了_有书超期未还 { eventually 借书时成立[被人借走了 + 有书超期未还] } for 4 but 3 人, 6 Int, 1..10 steps
run 被人借走了_借满了     { eventually 借书时成立[被人借走了 + 借满了] }       for 4 but 3 人, 6 Int, 1..10 steps
run 有书超期未还_借满了   { eventually 借书时成立[有书超期未还 + 借满了] }     for 4 but 3 人, 6 Int, 1..10 steps
