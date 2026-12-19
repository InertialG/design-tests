-- 图书角的架构模型（最小的一份，只为示范新写法下架构怎么接设计：refine.py、reach.py）。
-- 代码里的名字：一张 shelf 表、一张 loans 表（书 → 借的人、借的那天）、一个 today；四个入口，每个入口一个返回码。
-- 抽象函数：设计里的状态是这几张表的函数；设计里这一刻来的请求，是架构下一刻记下的入口和参数（新写法里请求在这一刻、效果在下一刻）。

abstract sig Entry {}
one sig shelve_book, borrow_book, return_book, advance_day extends Entry {}
abstract sig Code {}
one sig c201_shelved, c409_already, c404_no_book, c409_taken, c403_overdue, c403_limit, c200_borrowed,
        c200_returned, c409_not_holding, c200_ok extends Code {}

one sig 架 {
  var 入: lone Entry, var ret: lone Code,                 -- 这一步走的入口和它的返回码（下一刻记下）
  var who_: lone Person, var book_: lone Book, var n_: lone Int,
  var shelf: set Book,
  var loanBy: Book -> lone Person,
  var loanDay: Book -> lone Int,
  var today: one Int
}

fun 判_overdue[b: Book]: lone Book { { x: b | some d: x.(架.loanDay) | minus[架.today, d] >= overdueAfter } }
-- 借书的判定链：读这一步记下的参数（架.who_'、架.book_'）和这一刻的表；一行一个分支，先中先答。
fun 链_借书: one Code {
  架.book_' not in 架.shelf => c404_no_book
  else some 架.book_'.(架.loanBy) => c409_taken
  else (some x: 架.loanBy.(架.who_') | some 判_overdue[x]) => c403_overdue
  else #架.loanBy.(架.who_') >= maxBooks => c403_limit
  else c200_borrowed
}

pred 可_上架[b: Book] { }
pred 可_借书[p: Person, b: Book] { }
pred 可_还书[p: Person, b: Book] { }
pred 可_过天[n: Int] { n > 0 and plus[架.today, n] > 架.today }
pred 走上架 { some b: Book {
  可_上架[b]
  架.入' = shelve_book and 架.book_' = b and no 架.who_' and no 架.n_'
  b in 架.shelf => (架.ret' = c409_already and 架.shelf' = 架.shelf) else (架.ret' = c201_shelved and 架.shelf' = 架.shelf + b)
  架.loanBy' = 架.loanBy and 架.loanDay' = 架.loanDay and 架.today' = 架.today } }
pred 走借书 { some p: Person, b: Book {
  可_借书[p, b]
  no 架.loanBy.p or no b.(架.loanBy)
  架.入' = borrow_book and 架.who_' = p and 架.book_' = b and no 架.n_'
  架.ret' = 链_借书
  架.ret' = c200_borrowed => (架.loanBy' = 架.loanBy + b -> p and 架.loanDay' = 架.loanDay ++ b -> 架.today)
                         else (架.loanBy' = 架.loanBy and 架.loanDay' = 架.loanDay)
  架.shelf' = 架.shelf and 架.today' = 架.today } }
pred 走还书 { some p: Person, b: Book {
  可_还书[p, b]
  架.入' = return_book and 架.who_' = p and 架.book_' = b and no 架.n_'
  b -> p in 架.loanBy => (架.ret' = c200_returned and 架.loanBy' = 架.loanBy - b -> p and 架.loanDay' = 架.loanDay - b -> Int)
                     else (架.ret' = c409_not_holding and 架.loanBy' = 架.loanBy and 架.loanDay' = 架.loanDay)
  架.shelf' = 架.shelf and 架.today' = 架.today } }
pred 走过天 { some n: Int {
  可_过天[n]
  架.入' = advance_day and 架.n_' = n and no 架.who_' and no 架.book_' and 架.ret' = c200_ok
  架.today' = plus[架.today, n]
  架.shelf' = 架.shelf and 架.loanBy' = 架.loanBy and 架.loanDay' = 架.loanDay } }
pred 架静 { no 架.入' and no 架.ret' and no 架.who_' and no 架.book_' and no 架.n_'
  架.shelf' = 架.shelf and 架.loanBy' = 架.loanBy and 架.loanDay' = 架.loanDay and 架.today' = 架.today }

-- 开头写成 pred：精化的断言从任意一刻走一步（一步模拟），不从开头走整条轨迹。
-- 任意开头取 0 个时（「开头」那条断言、出场景的范围）轨迹从 架开头 出发；取 1 个时第 0 刻的表是任意的。
pred 架开头 { no 架.shelf and no 架.loanBy and no 架.loanDay and 架.today = 0 and no 架.入 and no 架.ret }
lone sig 任意开头 {}
fact 从开头 { no 任意开头 implies 架开头 }
fact 架每一步 { always (走上架 or 走借书 or 走还书 or 走过天 or 架静) }

-- 抽象函数：设计的状态
fact 抽象 { always {
  Catalog = 架.shelf
  holding = ~(架.loanBy)
  borrowedOn = 架.loanDay
  Clock.today = 架.today
} }
-- 抽象函数：设计这一刻的请求 = 架构下一刻记下的入口和参数；这份架构不模拟存不进去
fact 抽象请求 { always {
  (some Shelve iff 架.入' = shelve_book) and (some Borrow iff 架.入' = borrow_book)
  (some Return iff 架.入' = return_book) and (some AdvanceDay iff 架.入' = advance_day)
  Shelve.book = (some Shelve => 架.book_' else none)
  Borrow.who + Return.who = 架.who_'
  Borrow.book + Return.book = (some Borrow + Return => 架.book_' else none)
  AdvanceDay.days = 架.n_'
  no SaveFails
} }

-- 精化（一步模拟）：从满足设计规则 inv 的任意一刻出发，每个入口的每种返回码，经抽象函数看过去是设计允许的一步，
-- 且设计给的是对应的回答。任意一刻比走得到的多：断言只靠得上 inv 说了的事实。这份架构的表全由抽象函数对到设计的状态上，
-- inv 管得到；架构自己另有、inv 管不到的状态，要另写成架构的 fact 并说明走得到的状态为什么都满足。
-- 范围：个数照设计模型自己的归纳检查（4 本书才摆得出“借满”）；1 个 Request（只走一步）；
-- 3 steps = 出发的一刻、记下入口的一刻、再一刻 架静 好让轨迹绕回（架静 要求下一刻不记入口，所以记了入口的那一刻不能原地绕）。
-- 2 steps 时上架成功、借到、还掉、借满、过天这几条的前提摆不出来，断言空成立；refine.py 的探针会报。
assert 开头 { no 任意开头 implies 设计开头 }
assert 上架_201 { (some 任意开头 and inv and 架.入' = shelve_book and 架.ret' = c201_shelved) implies (设计每一步 and Shelve.outcome = Shelved) }
assert 上架_409 { (some 任意开头 and inv and 架.入' = shelve_book and 架.ret' = c409_already) implies (设计每一步 and Shelve.outcome = AlreadyThere) }
assert 借书_200 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c200_borrowed) implies (设计每一步 and Borrow.outcome = Borrowed) }
assert 借书_404 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c404_no_book) implies (设计每一步 and Borrow.outcome = NoSuchBook) }
assert 借书_409 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c409_taken) implies (设计每一步 and Borrow.outcome = TakenByOther) }
assert 借书_403超期 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c403_overdue) implies (设计每一步 and Borrow.outcome = HasOverdue) }
assert 借书_403满 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c403_limit) implies (设计每一步 and Borrow.outcome = AtLimit) }
assert 还书_200 { (some 任意开头 and inv and 架.入' = return_book and 架.ret' = c200_returned) implies (设计每一步 and Return.outcome = Returned) }
assert 还书_409 { (some 任意开头 and inv and 架.入' = return_book and 架.ret' = c409_not_holding) implies (设计每一步 and Return.outcome = NotHolding) }
assert 过天 { (some 任意开头 and inv and 架.入' = advance_day) implies 设计每一步 }
assert 静 { (some 任意开头 and inv and no 架.入') implies 设计每一步 }
-- 上面各条的前提 inv 靠得住，是因为走得到的状态都满足它。设计自己的归纳是在 fact environment 之下证的，这里它成了 pred，
-- 没人保证架构只收环境允许的请求；所以直接查：任意一刻满足 inv，架构走一步之后还满足。
assert 保持 { (some 任意开头 and inv) implies after inv }
-- 接得住：从任意合法状态出发，设计环境允许的每个请求，架构都接（环境的话照设计模型 fact environment 抄一遍，用设计的词）
assert 接_上架 { (some 任意开头 and inv) implies (all b: Book | 可_上架[b]) }
assert 接_借书 { (some 任意开头 and inv) implies (all p: Person, b: Book | 可_借书[p, b]) }
assert 接_还书 { (some 任意开头 and inv) implies (all p: Person, b: Book | 可_还书[p, b]) }
assert 接_过天 { (some 任意开头 and inv) implies (all n: Int | (n > 0 and plus[Clock.today, n] > Clock.today) implies 可_过天[n]) }
check 开头 for 3 but 0 任意开头, 6 Int, 1 steps
check 接_上架 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 接_借书 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 接_还书 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 接_过天 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 上架_201 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 上架_409 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 借书_200 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 借书_404 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 借书_409 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 借书_403超期 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 借书_403满 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 还书_200 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 还书_409 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 过天 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 静 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
check 保持 for 4 but 3 Person, 1 Request, 6 Int, 3 steps
run 出场景 {} for 4 but 0 任意开头, 6 Int, 10 steps
