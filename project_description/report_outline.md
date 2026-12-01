# Report 大纲（八页）

这是八页 report 的详细大纲，用来先过一遍故事线。每节写明：这一节要让读者知道什么、放哪些内容、用哪些数字和图表。数字全部来自 [results.md](results.md)，方法定义来自 [proposal.md](proposal.md)。

## 故事线

整篇只讲一件事，分五步：

1. **已知**：删 2 张票就能换掉 BT 排行榜的冠军（Huang 等人）。
2. **问题**：这是 BT 的问题，还是任何汇总规则都这样？换成 maximal lottery 会怎样？
3. **做法**：同一批票、同一批模型，分别找出推翻两条规则冠军所需的票，再把两组票互相交换。
4. **发现**：两条规则都能被很少的票推翻（BT 找到 77 张，lottery 恰好 13 张，都不到全部投票的 0.1%），但需要的是**完全不同的票**，互相交换后都不起作用。
5. **含义**：两种脆弱性不是同一回事。Lottery 取决于某一场关键对局谁领先，BT 取决于一个模型的总体战绩。

建议标题：*How sensitive are Arena leaderboard winners to vote deletion? Bradley–Terry versus maximal lotteries*

## 篇幅分配

| 节 | 页数 | 图表 |
|---|---:|---|
| 1 Introduction | 0.75 | |
| 2 Related work | 0.5 | |
| 3 Data | 0.75 | 表 1：全量与样本的对局覆盖 |
| 4 Methods | 1.5 | |
| 5 Results | 2.75 | 表 2（RQ1）、表 3（RQ2 主表）、图 1（RQ3）、图 2（bootstrap） |
| 6 Discussion and limitations | 0.75 | |
| 7 Conclusion | 0.25 | |
| References | 0.75 | |

## 1 Introduction

**目的**：让读者在第一页就知道问题、做法和主要发现。

- **第 1 段，背景。** Arena 排行榜用 BT 汇总用户的两两比较，被广泛用来判断哪个模型最好。Huang 等人发现删 2 张票（共 57,477 张）就能换冠军。
- **第 2 段，问题。** BT 只是汇总规则的一种。Lanctot 等人提出用投票理论的规则评估模型，Khalaf 等人把 maximal lottery 用到了 Arena。两条规则读取证据的方式不同：BT 给每个模型一个总分，lottery 直接看每一对模型谁领先。那么榜首的脆弱性是否取决于规则？
- **第 3 段，做法和三个 RQ。** 一句话各写一个：RQ1 复现并更新 BT 结果；RQ2 在同一批票上比较两条规则；RQ3 把推翻一条规则的票交给另一条。
- **第 4 段，发现。** 直接给数字：在 46 个模型、128,971 张票上，lottery 恰好 13 张，BT 找到 77 张；两组票没有一张重合，交换后都不起作用。
- **第 5 段，贡献（可用列表）。**
  - 一条不看胜负结果的选样规则，使 lottery 的每个输入都有实际比较支持。
  - Lottery 榜首的定义和判定标准，考虑了多个最优解。
  - Lottery 删票数的精确算法（下界加穷举）。
  - 同票交叉实验，揭示两条规则的脆弱性来源不同。

**注意措辞**：不写“BT 处理不了循环或 Condorcet winner”。写“两条规则汇总证据的方式不同”。

## 2 Related work

**目的**：三句话交代三类文献，各说明和本文的关系。

- **删少量数据的稳健性。** Broderick 等人提出 AMIP；Huang 等人把它用于 BT 排行榜。本文沿用他们的 BT 方法并在新数据上更新（RQ1）。
- **用投票规则评估模型。** Lanctot 等人提出框架；maximal lottery 源自 Kreweras 和 Fishburn。Khalaf 等人将它用于 Arena，并提出考虑用户群体变化的 robust lottery。本文只用普通 maximal lottery，并借用他们的 bipartisan set 定义。
- **两种“稳健”的区别。** Khalaf 研究的是用户群体比例变化时的稳健性；本文研究的是删除少量投票时的稳健性。一句话点明即可，这是读者最容易混淆的地方。

## 3 Data

**目的**：说明用了哪些票，以及 RQ2 的样本为什么这样选。

- **3.1 投票。** 一张票是一次两两比较，四种结果：A 胜、B 胜、`tie`、`both_bad`，后两种统称平票。两份数据：55k（57,477 票，64 个模型）和 2025 版（135,634 票，53 个模型）。
- **3.2 RQ1 用全量。** BT 可以通过共同对手比较没交过手的模型，不需要筛选。
- **3.3 RQ2 的样本。**
  - 为什么要选：lottery 需要每一对模型的 margin，没交过手的一对只能填 0，和“交手后打平”无法区分。全量数据有 175 对从未比较过。
  - 规则：取模型数最多的集合，使其中任意两个模型至少被比较过一次（平票算一次）；并列时取票数多的。
  - 强调：规则只看有没有票，不看谁赢。46 是规则算出来的结果。
  - 结果：46 个模型，128,971 票（93,511 胜负票，35,460 平票）。入选模型之间的票全部保留。
- **表 1**：全量与样本对比（模型数、票数、从未比较的配对 175 → 0、只有平票的配对 2 → 0、胜场相等的配对 36 → 23）。
- **3.4 样本描述（三四句，不单独配图）。**
  - 时间和规模：2025 年 4 月至 7 月，128,971 票，110,358 个会话。
  - 投票结果：A 胜 36%，B 胜 37%，`tie` 16%，`both_bad` 12%。平票占 27%，这解释了为什么两条规则对平票的不同处理值得交代。
  - 每对模型的票数：中位数 119，范围 1 到 429；有 7 对的胜负票少于 10 张。这为后面“lottery 的门槛由一场稀疏对局决定”埋下伏笔。

**不放在这里的内容**：Gemini 是 Condorcet winner 这件事。它是选完样本后观察到的，放在 Results。

## 4 Methods

**目的**：让读者知道榜首怎么算、怎样算“变了”、票怎么找。按这个顺序写三小节。

- **4.1 两条规则。**
  - BT：Arena 的加权 BT，胜负票记 2，平票双方各记 1。分数最高者为榜首。
  - Maximal lottery：合并所有语言；margin =（胜 − 负）/（胜 + 负 + 2），平票不进分子分母；求一个概率分布，使面对最不利对手时的平均 margin 最大。最优解可能不唯一。榜首定义为概率最高的模型，这是本文为了比较而选的读法。
  - 平票的处理就在这里各说一句，不单独成节。
- **4.2 什么算改变。** 用一张小表或四句话：
  - BT top-1：重新拟合后另一个模型分数严格更高。
  - BT top-5（仅 RQ1）：五个模型的成员变了。
  - Lottery top-1：在每一个最优解里，原榜首的概率都严格低于某个模型。
  - Bipartisan set：至少在一个最优解里有正概率的模型集合变了。
- **4.3 找票与验证。**
  - 先定义上界、下界、精确。所有票数都经过实际删除和重新计算。
  - BT：AMIP 排序，删前 n 张，重新拟合，二分找 n，对每个挑战者重复。上界。
  - Lottery，bipartisan set：冠军是 Condorcet winner、最小净胜为 d 时，门槛恰好是 d。
  - Lottery，top-1：至少 d + 1 张；之后逐级穷举，只在“当前最优解中有概率的模型所赢的票”上分支，得到精确值。
- **4.4 交叉应用与 bootstrap。** 各两句。交叉应用：把每组票分别交给两条规则。Bootstrap：按 session 有放回抽样，模型名单固定，每次重跑 4.3 的搜索。

**不写的内容**：贪心（主结果没用到）、代码细节。全文不设附录。

## 5 Results

**目的**：按 RQ 顺序给证据，每一小节一个结论句开头。

- **5.1 RQ1：BT 的脆弱性在新数据上仍然存在。**
  - 表 2：两份数据 × top-1 / top-5，四列：票数（2 / 3 和 62 / 20）、占总票数的百分比、删票前的分差、谁取代了谁。
  - 旧数据复现了 Huang 的 2 张；新数据需要 62 张，仍只占 0.046%。
  - 解释差别：总票数只差 2.4 倍，票数差 31 倍，百分比仍差 13 倍。原因是领先幅度，旧数据前两名只差 0.7 Elo，新数据差 26.2 Elo。这句话顺带引出 RQ2：要比较规则，得在同一批票、同一个冠军上比。
- **5.2 RQ2 的起点：两条规则选出同一个冠军。**
  - BT：Gemini 2.5 Pro 领先 Grok 4 共 29.0 Elo。
  - Lottery：Gemini 对 45 个对手全部领先，是 Condorcet winner，拿 100%。
  - 最接近的对局是对 Grok 的 22 : 14，净胜 8。
- **5.3 RQ2：推翻冠军需要多少票。**
  - 表 3：BT 77（上界，0.060%）、lottery 13（精确，0.010%）、bipartisan set 8（精确）。
  - 用三句话讲 13 是怎么来的，不单独配表（数字出处是 `lottery_stages.csv`）：删 9 张“Gemini 赢 Grok”后，Grok 以 14 : 13 领先，但 Gemini 仍以 64% 排第一，因为 Grok 自己输给 ChatGPT-4o 和 DeepSeek R1；再删 4 张“ChatGPT-4o 赢 Grok”才取代 Gemini，共 13 张；只允许删 Gemini 对 Grok 的票则需要 15 张。
  - 一句提醒：77 是上界、13 是精确值，比值不能当作稳定性之比。
- **5.4 RQ3：两组票互不通用。（全文的核心）**
  - 图 1：左边 BT 领先的 Elo，右边 lottery 概率，三种状态（不删、删 lottery 的 13 张、删 BT 的 77 张）。
  - Lottery 的 13 张交给 BT：领先从 29.0 降到 25.5，冠军不变。
  - BT 的 77 张交给 lottery：Gemini 仍是 100%。这 77 张全是“别的模型赢 Grok”，没有一张涉及 Gemini。
  - 结论句：lottery 对关键对局的方向敏感，BT 对模型的总体战绩敏感。
- **5.5 换一批用户是否还成立。**
  - 图 2：200 次 session 重采样的删票数，两列。
  - BT 中位数 76（31–120），lottery 中位数 8（1–19）；原始结果都在中间。
  - 196 次里 BT 的票数每次都多于 lottery。
  - BT 的冠军 200 次都是 Gemini；lottery 有 30 次换了人或没有唯一榜首。

## 6 Discussion and limitations

**目的**：解释结果意味着什么，并老实说明边界。

- **含义一：脆弱性不是 BT 独有的。** 两条规则都能被不到 0.1% 的票推翻。
- **含义二：脆弱的方式不同。** Lottery 的门槛由最接近的一场对局决定，那场对局只有 36 张胜负票。BT 把所有对局合在一起，单场影响被稀释，但可以通过抹掉挑战者的败绩来推翻。
- **含义三：对选择排名方法的启发。** 比较排名方法时，对删票的稳健性应当是一条评价标准；选择只看两两对局的规则时，每一对的票数是否充足尤其重要。
- **局限**（四条，各一句）：
  - BT 的票数是上界，没有下界。
  - 选样规则只要求每对至少一张票，没有要求票数充足。
  - “概率最高者为榜首”是本文的读法；榜首换了不代表整个分布变化大（删 13 张后 Gemini 仍有 32.8%）。
  - 只研究删票（加票和改票留作后续工作），只有一个数据集的一个样本。

## 7 Conclusion

**目的**：回到 Introduction 提出的问题并回答它，不重复罗列结果。四层，每层一两句。

1. **回到问题。** 我们问的是：榜首的脆弱性是否取决于用什么规则汇总投票。
2. **直接回答。** “脆弱”这件事本身不取决于规则：BT 和 maximal lottery 的冠军都能被不到 0.1% 的票推翻。取决于规则的是要多少票，以及是哪些票。
3. **每个 RQ 一句证据。**
   - RQ1：BT 的脆弱性在 2025 版数据上仍然存在（62 张，0.046%）。
   - RQ2：同一批票上，lottery 的冠军恰好 13 张被取代，比我们给 BT 找到的 77 张少。
   - RQ3：两组票互不通用，各自只对一条规则起作用。
4. **意味着什么。** 评价一种排名方法好不好时，应该把“对删票的稳健性”作为一条标准来考虑。
5. **Future work。** 本文只研究了删票。后续应同样考察加票和改票（flip）时的稳健性。其他可做的方向：给每对模型设最低票数，给 BT 求下界。

英文草稿：

> We asked whether the fragility of a leaderboard’s top spot depends on how votes are aggregated. Being fragile does not: under both Bradley–Terry and the maximal lottery, the leader falls to under 0.1% of the votes. What depends on the rule is how many votes it takes and which ones. BT’s fragility recurs on the 2025 release; on shared votes the lottery leader falls to exactly 13 deletions, fewer than the 77 we found for BT; and neither set of votes moves the other rule. Robustness to vote removal should therefore be a criterion when a ranking method is chosen or evaluated. We studied deletions only; robustness to added and flipped votes is left to future work.

## 已定的安排

- Limitations 并入 Discussion，不单独成节。
- 穷举搜索属于方法解释，写在 Methods 4.3，不放附录，不写公式。两句话：逐级增加允许的删票数，搜索能取代原冠军的组合；每一步只需考虑当前最优 lottery 中有正概率的模型所赢的票，因为删除其他票不会使该 lottery 失效，所以搜索不会漏，第一个找到的方案就是最少的。实现见 `search.py` 的 `_smaller_witness`，测试里有和逐一穷举的对比。
