# 开席前裂杯查验选组依据

- 场次：S4-冬至茶会（2026-12-05 开席）
- 触发：柜台连收裂杯，开席前查验力量只够一组
- 口径：历次领用/归还逐单对账；欠还杯不计完好；茶席×釉系成对则合报；晚到归还归原收据；未接单建议随台账重算；接单依据留痕、首选变化在原单标注
- 数据：本报告由 `domain/inspection.py` 从 SQLite 台账实时计算；台账由 `domain/scenario_ledger.py` 经同一套领域命令与约束重建（全为虚构展陈数据）

## 一、结论：先查这一组

**选定查验组：`TABLE-FRONT` 暖白主席茶席 × `GLAZE-PALE` 暖白带（合报嫌疑组 `TABLE-FRONT × GLAZE-PALE`），综合优先级 100.0 分，居三组之首。**

开席前按下列清单逐只查验（按当前色差/高度匹配序排列；均为下场席位 footprint 上、命中历史裂纹风险层的杯）：

| 序 | 杯号 | 实体底标 | 当前状态 | 匹配分 | 对应空位/原单 | 命中的裂纹成因风险层 | 查验重点 |
|---|---|---|---|---|---|---|---|
| 1 | CUP-ALPHA | MARK-ALPHA | checked_out | 接单首选(ΔE=0) | REL-ACCEPT-07 | thermal_shock、glaze_defect、impact | 看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度；看釉面网状开片/剥落，比对同版釉色与烧成批次；看底足与口沿崩口，复核搬运摆放与底标磕碰 |
| 2 | CUP-PALE-02 | MARK-PALE-02 | stock | 0.082 | 候选位 SLOT-L,SLOT-R | thermal_shock、glaze_defect、impact | 看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度；看釉面网状开片/剥落，比对同版釉色与烧成批次；看底足与口沿崩口，复核搬运摆放与底标磕碰 |
| 3 | CUP-PALE-06 | MARK-PALE-06 | stock | 0.141 | 候选位 SLOT-L,SLOT-R | thermal_shock、glaze_defect、impact | 看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度；看釉面网状开片/剥落，比对同版釉色与烧成批次；看底足与口沿崩口，复核搬运摆放与底标磕碰 |
| 4 | CUP-PALE-03 | MARK-PALE-03 | stock | 0.266 | 候选位 SLOT-L,SLOT-R | thermal_shock、glaze_defect、impact | 看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度；看釉面网状开片/剥落，比对同版釉色与烧成批次；看底足与口沿崩口，复核搬运摆放与底标磕碰 |
| 5 | CUP-BETA | MARK-BETA | stock | 0.529 | 候选位 SLOT-L,SLOT-R | thermal_shock、glaze_defect、impact | 看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度；看釉面网状开片/剥落，比对同版釉色与烧成批次；看底足与口沿崩口，复核搬运摆放与底标磕碰 |

另有 5 只已判损隔离的同组裂杯（CUP-PALE-04, CUP-PALE-05, CUP-PALE-07, CUP-PALE-08, CUP-PALE-09）作为成因对照物证，查验时与上表完好/在用杯同案比对，不要放回席位。

## 二、历次领用与归还对账

共核对出样收据链 **20** 张：完好归还 **10**、损坏归还 **8**、历史场次欠还逾期 **1**、当日接单在柜 **1**。所有收据的实体底标与见证记录一致。

欠还（不算完好，开席前必须追回或替补）：

| 收据 | 茶席/空位 | 杯号 | 底标 | 签出时间 |
|---|---|---|---|---|
| REL-S3-BR06（见证 CHECK-S3-BR06） | TABLE-BACK/SLOT-BR | CUP-INK-06 | MARK-INK-06 | 2026-11-22 11:00 UTC |

今日晚到的 3 笔归还均按 hold→release 链归到**原收据**，未新立领用单：

| 晚到归还收据 | 归属原收据/保留 | 杯号 | 状态 | 处理 |
|---|---|---|---|---|
| RET-LATE-D2 | REL-S1-09 / HOLD-S1-09 | CUP-PALE-09 | damaged→quarantine | 裂杯 intake CRACK-LATE-2，热震 |
| RET-LATE-D1 | REL-S3-05 / HOLD-S3-05 | CUP-PALE-05 | damaged→quarantine | 裂杯 intake CRACK-LATE-1，热震 |
| RET-LATE-I1 | REL-S2-06 / HOLD-S2-06 | CUP-PALE-06 | intact→stock | 完好晚到，重算后进入候选池 |

## 三、茶席×釉系成对合报与三组评分

台账中三个嫌疑组合各自满足「该茶席只用这一个釉系、该釉系只在这一个茶席出现」的 1:1 成对关系，因此按规则把茶席与釉系信号**合报为一个嫌疑组**，不再拆成两个互相重复的查验对象。

评分口径（权重写明，可复算）：对账确认裂杯量 35%（按最多组归一）、成因可分辨性 35%（成因类数 40 分＋每类有同层完好对照 30 分＋对照杯余量 30 分）、下场同风险层暴露杯数 30%（按最多组归一）。

| 排名 | 合报嫌疑组 | 对账裂杯 | 成因类数 | 成因分辨分 | 下场风险杯 | 裂杯指数 | 分辨分 | 风险指数 | 综合分 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | TABLE-FRONT × GLAZE-PALE | 5 | 3 | 100.0 | 5 | 100.0 | 100.0 | 100.0 | **100.0** |
| 2 | TABLE-BACK × GLAZE-INK | 2 | 2 | 86.7 | 4 | 40.0 | 86.7 | 80.0 | **68.34** |
| 3 | TABLE-CORNER × GLAZE-CEL | 1 | 1 | 73.3 | 4 | 20.0 | 73.3 | 80.0 | **56.66** |

### 选 G1（TABLE-FRONT × GLAZE-PALE）的依据

1. **裂证最多且全部对账闭合**：5 只裂杯均有损坏归还收据、底标核对与裂纹登记（CUP-PALE-04, CUP-PALE-05, CUP-PALE-07, CUP-PALE-08, CUP-PALE-09），不是口头疑似；另有 4 笔完好归还与当日接单构成完整对照台账。
2. **查这一组能分清裂纹成因**：组内同时出现三类证据——热震惊裂 2 例（口沿一处直线惊裂并延伸至杯腹、杯身纵向贯通裂纹,口沿带惊口）；釉系缺陷 2 例（釉面开片呈网状，口沿釉层剥落、釉面网状开片，胎体未见裂）；机械磕碰 1 例（底足磕裂并伴小崩口），且每类都有同釉版/同表面/同高度层的完好对照杯（CUP-ALPHA、CUP-BETA、CUP-DARK、CUP-PALE-02、CUP-PALE-03、CUP-PALE-06）。关键对照：CUP-PALE-05 与已接单的 CUP-ALPHA 测量值完全相同（L80/a0.1/b4.0/H65 哑光），前者口沿热裂、后者完好，可把「热震/使用温差」与「釉色测量/釉系本身」分开；CUP-PALE-04/08 的网状开片同属釉版批次信号，CUP-PALE-07 的底足崩口则指向搬运磕碰。
3. **下场可能再坏的杯最多**：S4 主席两席的当前可用候选加当日已接单共 5 只（CUP-ALPHA, CUP-BETA, CUP-PALE-02, CUP-PALE-03, CUP-PALE-06），其中 5 只命中历史裂纹的风险层，全部需要开席前过手查验（清单见第一节）。
4. **代价与替代方案**：第二组 TABLE-BACK × GLAZE-INK 仅有 2 裂、2 类成因、4 只风险杯，且 CUP-INK-06 还欠还未归（已列入追还，不占本次查验额度）；TABLE-CORNER × GLAZE-CEL 仅 1 裂、单成因。把唯一查验名额给 G1 的期望信息量与防复发收益最高。

## 四、重算与原单标注（接单依据保留）

接单与重算按「快照不可变、标注只追加」处理：接单时的排名快照与收据 proof 指纹原样保留；晚到归还入账后重算，若首选变化，在原单上追加标注，不改写原收据。

| 标注号 | 对象 | 接单/原建议首选（依据快照） | 重算方式 | 重算首选 | 是否变化 |
|---|---|---|---|---|---|
| ANN-ORDER-01 | release:REL-ACCEPT-07 | CUP-ALPHA（SNAP-ACCEPT-07，7e9ea5c1be41…） | shortlist_recheck | CUP-PALE-02 | 是 |
| ANN-ADVICE-R3 | advice:SNAP-ADVICE-R3 | CUP-ALPHA（SNAP-ADVICE-R3，81d02cd4e539…） | fresh_rank（SNAP-RECALC-R7） | CUP-PALE-02 | 是 |

- `ANN-ORDER-01`：原单 `REL-ACCEPT-07`（今日为 SLOT-L 签发 CUP-ALPHA，见证 CHECK-ACCEPT-07）的接单依据是 `SNAP-ACCEPT-07`（首选 CUP-ALPHA，ΔE=0）。ALPHA 接单后进入在柜状态，按系统规则已占空位不能重开排名，故对冻结候选短表做当前态重检（shortlist_recheck），当前首选变为 CUP-PALE-02；该结果已追加标注在原单上，`release.view` 的 proof 完整性校验仍通过。
- `ANN-ADVICE-R3`：SLOT-R 的建议快照 `SNAP-ADVICE-R3` 当时首选 CUP-ALPHA，但从未接单；晚到归还与今日接单改变库存后，用全新排名 `SNAP-RECALC-R7` 跟着重算，首选变为 CUP-PALE-02，同样留痕。

## 五、复现方式

```bash
python3 tools/run_inspection_task.py
# 结构化结果：data/decision.json 与 docs/inspection-decision.json
python3 -m unittest tests.test_inspection -v   # 选组/对账/标注语义测试
python3 -m unittest discover -v                 # 全部 34+ 项既有测试
# 也可经 CLI 直接查：
python3 -m app --database data/inspection.sqlite3 call inspect.pick --role viewer
python3 -m app --database data/inspection.sqlite3 call inspect.ledger --role viewer
```

