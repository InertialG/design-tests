
-- ───── 让求解器出场景（由 gen.py 接在 图书角.als 后面跑） ─────
-- 每个目标都要求“到了就停”（完）：不然求解器为了把轨迹绕成圈，会在后面添无关的步骤，
-- 或者拿圈里早先的一步来充当“之后”的那一步。
pred 完 { always 停 }
pred 只撞[p: 人, b: 书, 有: set 结果] {
  (条_没这本书[p,b] iff 没这本书 in 有) and (条_被人借走了[p,b] iff 被人借走了 in 有)
  (条_有书超期未还[p,b] iff 有书超期未还 in 有) and (条_借满了[p,b] iff 借满了 in 有)
}

-- 一、每种结果走到一次
run 得_上架了 { eventually (这一步.得 = 上架了 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_已经有了 { eventually (这一步.得 = 已经有了 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_借到 { eventually (这一步.得 = 借到 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_没这本书 { eventually (这一步.得 = 没这本书 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_被人借走了 { eventually (这一步.得 = 被人借走了 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_借满了 { eventually (这一步.得 = 借满了 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_有书超期未还 { eventually (这一步.得 = 有书超期未还 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_还了 { eventually (这一步.得 = 还了 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 得_没借过 { eventually (这一步.得 = 没借过 and 完) } for 4 but 3 人, 6 Int, 1..13 steps
-- 二、挡借书的条件里恰好两个同时成立（撞一撞）：找得到就是真能撞上，找不到就是撞不上
run 撞_没这本书_被人借走了 { eventually some p: 人, b: 书 | 只撞[p, b, 没这本书 + 被人借走了] and 做借书[p, b] and after 完 } for 5 but 3 人, 6 Int, 1..13 steps
run 撞_没这本书_有书超期未还 { eventually some p: 人, b: 书 | 只撞[p, b, 没这本书 + 有书超期未还] and 做借书[p, b] and after 完 } for 5 but 3 人, 6 Int, 1..13 steps
run 撞_没这本书_借满了 { eventually some p: 人, b: 书 | 只撞[p, b, 没这本书 + 借满了] and 做借书[p, b] and after 完 } for 5 but 3 人, 6 Int, 1..13 steps
run 撞_被人借走了_有书超期未还 { eventually some p: 人, b: 书 | 只撞[p, b, 被人借走了 + 有书超期未还] and 做借书[p, b] and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 撞_被人借走了_借满了 { eventually some p: 人, b: 书 | 只撞[p, b, 被人借走了 + 借满了] and 做借书[p, b] and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 撞_有书超期未还_借满了 { eventually some p: 人, b: 书 | 只撞[p, b, 有书超期未还 + 借满了] and 做借书[p, b] and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
-- 三、边界
run 界_差一天不算超期 { eventually some p: 人, b: 书 | (some x: 手上[p] | minus[账.今天, 账.借日[x]] = 13) and 做借书[p, b] and 这一步.得' = 借到 and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 界_正好十四天算超期 { eventually some p: 人, b: 书 | (all x: 手上[p] | minus[账.今天, 账.借日[x]] <= 14) and 做借书[p, b] and 这一步.得' = 有书超期未还 and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 界_手上两本还能借 { eventually some p: 人, b: 书 | #手上[p] = 2 and 做借书[p, b] and 这一步.得' = 借到 and after 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 界_借满还一本又能借 { eventually some p: 人 | 这一步.得 = 借到 and 这一步.谁 = p and (once (这一步.得 = 借满了 and 这一步.谁 = p)) and 完 } for 4 but 3 人, 6 Int, 1..13 steps
run 界_超期还掉又能借 { eventually some p: 人 | 这一步.得 = 借到 and 这一步.谁 = p and (once (这一步.得 = 有书超期未还 and 这一步.谁 = p)) and 完 } for 4 but 3 人, 6 Int, 1..13 steps
-- 四、存不进去：每个会写账的动作各一次，紧接着原样再做成功
run 坏_上架 { eventually (这一步.得 = 上架了 and 这一步.做 = 上架 and (before (这一步.得 = 没存上 and 这一步.做 = 上架)) and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 坏_借书 { eventually (这一步.得 = 借到 and 这一步.做 = 借书 and (before (这一步.得 = 没存上 and 这一步.做 = 借书)) and 完) } for 4 but 3 人, 6 Int, 1..13 steps
run 坏_还书 { eventually (这一步.得 = 还了 and 这一步.做 = 还书 and (before (这一步.得 = 没存上 and 这一步.做 = 还书)) and 完) } for 4 but 3 人, 6 Int, 1..13 steps
