-- 图书角：照 skill/example/design/design.dl 的七条要求翻成 Alloy 6（只看设计文件写，不看 app.py）
-- 时间只到“天”；重启不建模（账上的东西全是存下来的）；并发（要求 7）不建模。

sig 书 {}
sig 人 {}

abstract sig 结果 {}
one sig 上架了, 已经有了, 借到, 没这本书, 被人借走了, 借满了, 有书超期未还, 还了, 没借过, 没存上 extends 结果 {}
abstract sig 动作 {}
one sig 上架, 借书, 还书, 过天 extends 动作 {}
one sig 存不进去 {}

one sig 账 {
  var 架上: set 书,
  var 在借: 人 -> 书,
  var 借日: 书 -> lone Int,
  var 今天: one Int
}
-- 刚做的那一步，留给脚本读出来变成用例
one sig 这一步 {
  var 做: lone 动作, var 谁: lone 人, var 哪本: lone 书,
  var 几天: lone Int, var 故障: lone 存不进去, var 得: lone 结果
}

-- ───── 要求里的条件，各写一次 ─────
fun 手上[p: 人]: set 书 { p.(账.在借) }
pred 超期[b: 书] { some 账.借日[b] and minus[账.今天, 账.借日[b]] >= 14 }   -- 要求 2：满 14 天，正好到点算超期
fun 超期名单: set 人 { { p: 人 | some b: 手上[p] | 超期[b] } }

pred 条_没这本书[p: 人, b: 书]   { b not in 账.架上 }                        -- 要求 6
pred 条_被人借走了[p: 人, b: 书] { b in 人.(账.在借) }                       -- 要求 6
pred 条_有书超期未还[p: 人, b: 书] { p in 超期名单 }                         -- 要求 3
pred 条_借满了[p: 人, b: 书]     { #手上[p] >= 3 }                           -- 要求 1

-- 几条同时管得着时谁先说。设计只说了一处（撞 1：超期先于借满），其余次序是翻的人定的。
fun 借书该得[p: 人, b: 书]: one 结果 {
  条_没这本书[p, b] => 没这本书 else
  条_被人借走了[p, b] => 被人借走了 else
  条_有书超期未还[p, b] => 有书超期未还 else
  条_借满了[p, b] => 借满了 else 借到
}

pred 账不变 { 账.架上' = 账.架上 and 账.在借' = 账.在借 and 账.借日' = 账.借日 and 账.今天' = 账.今天 }
pred 记[a: 动作, p: set 人, b: set 书] { 这一步.做' = a and 这一步.谁' = p and 这一步.哪本' = b and no 这一步.几天' }

-- ───── 动作 ─────
pred 做上架[b: 书] {
  记[上架, none, b]
  let 顺利 = b not in 账.架上 |
    (顺利 and no 这一步.故障') => {
      这一步.得' = 上架了
      账.架上' = 账.架上 + b and 账.在借' = 账.在借 and 账.借日' = 账.借日 and 账.今天' = 账.今天
    } else {
      这一步.得' = (顺利 => 没存上 else 已经有了)                              -- 要求 5
      账不变
    }
}
pred 做借书[p: 人, b: 书] {
  记[借书, p, b]
  let r = 借书该得[p, b] |
    (r = 借到 and no 这一步.故障') => {
      这一步.得' = 借到
      账.在借' = 账.在借 + p -> b and 账.借日' = 账.借日 ++ b -> 账.今天
      账.架上' = 账.架上 and 账.今天' = 账.今天
    } else {
      这一步.得' = (r = 借到 => 没存上 else r)
      账不变
    }
}
pred 做还书[p: 人, b: 书] {
  记[还书, p, b]
  let 顺利 = b in 手上[p] |
    (顺利 and no 这一步.故障') => {
      这一步.得' = 还了
      账.在借' = 账.在借 - p -> b and 账.借日' = 账.借日 - b -> Int
      账.架上' = 账.架上 and 账.今天' = 账.今天
    } else {
      这一步.得' = (顺利 => 没存上 else 没借过)
      账不变
    }
}
pred 做过天[n: Int] {
  n > 0 and 账.今天' = plus[账.今天, n] and 账.今天' > 账.今天
  这一步.做' = 过天 and 这一步.几天' = n
  no 这一步.谁' and no 这一步.哪本' and no 这一步.得' and no 这一步.故障'
  账.架上' = 账.架上 and 账.在借' = 账.在借 and 账.借日' = 账.借日
}
pred 停 {
  账不变
  no 这一步.做' and no 这一步.谁' and no 这一步.哪本' and no 这一步.几天' and no 这一步.故障' and no 这一步.得'
}

fact 开头 {
  no 账.架上 and no 账.在借 and no 账.借日 and 账.今天 = 0
  no 这一步.做 and no 这一步.谁 and no 这一步.哪本 and no 这一步.几天 and no 这一步.故障 and no 这一步.得
}
fact 每一步 {
  always ( (some b: 书 | 做上架[b]) or (some p: 人, b: 书 | 做借书[p, b] or 做还书[p, b])
           or (some n: Int | 做过天[n]) or 停 )
}

-- ───── 该一直成立的（check：找不到反例才算过） ─────
assert 最多三本        { always all p: 人 | #手上[p] <= 3 }
assert 一本只在一人手上 { always all b: 书 | lone 账.在借.b }
assert 超期的人借不到   { always all p: 人, b: 书 | (p in 超期名单 and 做借书[p, b]) implies 这一步.得' != 借到 }
assert 没存上就没变     { always (这一步.得' = 没存上 implies 账不变) }
assert 借的都在架上     { always 人.(账.在借) in 账.架上 }
check 最多三本        for 4 but 3 人, 6 Int, 1..10 steps   -- 第 4 次借书要 8 步，步数少于它这条等于没查
check 一本只在一人手上 for 4 but 3 人, 6 Int, 1..7 steps
check 超期的人借不到   for 4 but 3 人, 6 Int, 1..7 steps
check 没存上就没变     for 4 but 3 人, 6 Int, 1..7 steps
check 借的都在架上     for 4 but 3 人, 6 Int, 1..7 steps
