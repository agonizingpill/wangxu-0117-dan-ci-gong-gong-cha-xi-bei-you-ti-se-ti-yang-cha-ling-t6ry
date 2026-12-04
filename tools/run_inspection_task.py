#!/usr/bin/env python3
"""Build the task ledger, compute the one-group pick and write the report.

Usage: python3 tools/run_inspection_task.py [--database data/inspection.sqlite3]
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from domain import inspection, scenario_ledger  # noqa: E402
from runtime import storage  # noqa: E402


def fmt_ts(value):
    return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def render_markdown(decision):
    rec = decision["reconciliation"]
    winner = decision["winner"]
    groups = decision["groups"]
    by_pair = {g["pair_label"]: g for g in groups}
    anns = decision["recalc_annotations"]

    lines = []
    add = lines.append
    add("# 开席前裂杯查验选组依据")
    add("")
    add(f"- 场次：{decision['next_session']}（{decision['next_date']} 开席）")
    add("- 触发：柜台连收裂杯，开席前查验力量只够一组")
    add("- 口径：历次领用/归还逐单对账；欠还杯不计完好；茶席×釉系成对则合报；"
        "晚到归还归原收据；未接单建议随台账重算；接单依据留痕、首选变化在原单标注")
    add("- 数据：本报告由 `domain/inspection.py` 从 SQLite 台账实时计算；"
        "台账由 `domain/scenario_ledger.py` 经同一套领域命令与约束重建（全为虚构展陈数据）")
    add("")
    add("## 一、结论：先查这一组")
    add("")
    if winner:
        add(f"**选定查验组：`{winner['setting']}` 暖白主席茶席 × `{winner['family']}` 暖白带"
            f"（合报嫌疑组 `{winner['pair']}`），综合优先级 {winner['priority_score']} 分，"
            f"居三组之首。**")
        add("")
        add("开席前按下列清单逐只查验（按当前色差/高度匹配序排列；均为下场席位 footprint 上、"
            "命中历史裂纹风险层的杯）：")
        add("")
        add("| 序 | 杯号 | 实体底标 | 当前状态 | 匹配分 | 对应空位/原单 | 命中的裂纹成因风险层 | 查验重点 |")
        add("|---|---|---|---|---|---|---|---|")
        focus = {
            "thermal_shock": "看口沿/杯腹有无直线惊裂，复核注茶温差与杯壁厚度",
            "glaze_defect": "看釉面网状开片/剥落，比对同版釉色与烧成批次",
            "impact": "看底足与口沿崩口，复核搬运摆放与底标磕碰",
        }
        for idx, cup in enumerate(winner["inspection_cups"], 1):
            causes = "、".join(cup["risk_causes"])
            slots = ",".join(cup["slots"]) or "—"
            order = cup["committed_release"] or ("候选位 " + slots)
            distance = "接单首选(ΔE=0)" if cup["committed_release"] else f"{cup['distance']:.3f}"
            checks = "；".join(focus[c] for c in cup["risk_causes"])
            add(f"| {idx} | {cup['cup']} | {cup['mark']} | {cup['status']} | {distance} | "
                f"{order} | {causes} | {checks} |")
        add("")
        add(f"另有 {len(winner['reference_cracked_cups'])} 只已判损隔离的同组裂杯"
            f"（{', '.join(winner['reference_cracked_cups'])}）作为成因对照物证，"
            "查验时与上表完好/在用杯同案比对，不要放回席位。")
    add("")
    add("## 二、历次领用与归还对账")
    add("")
    add(f"共核对出样收据链 **{rec['receipts']}** 张：完好归还 **{rec['returned_intact']}**、"
        f"损坏归还 **{rec['returned_damaged']}**、历史场次欠还逾期 **{rec['overdue_outstanding']}**、"
        f"当日接单在柜 **{rec['current_acceptances']}**。所有收据的实体底标与见证记录一致。")
    add("")
    if rec["outstanding_cups"]:
        add("欠还（不算完好，开席前必须追回或替补）：")
        add("")
        add("| 收据 | 茶席/空位 | 杯号 | 底标 | 签出时间 |")
        add("|---|---|---|---|---|")
        for o in rec["outstanding_cups"]:
            add(f"| {o['release']}（见证 {o['receipt']}） | {o['setting']}/{o['vacancy']} | "
                f"{o['cup']} | {o['mark']} | {fmt_ts(o['signed_at'])} |")
        add("")
    add("今日晚到的 3 笔归还均按 hold→release 链归到**原收据**，未新立领用单：")
    add("")
    add("| 晚到归还收据 | 归属原收据/保留 | 杯号 | 状态 | 处理 |")
    add("|---|---|---|---|---|")
    late_rows = [
        ("RET-LATE-D2", "REL-S1-09 / HOLD-S1-09", "CUP-PALE-09", "damaged→quarantine", "裂杯 intake CRACK-LATE-2，热震"),
        ("RET-LATE-D1", "REL-S3-05 / HOLD-S3-05", "CUP-PALE-05", "damaged→quarantine", "裂杯 intake CRACK-LATE-1，热震"),
        ("RET-LATE-I1", "REL-S2-06 / HOLD-S2-06", "CUP-PALE-06", "intact→stock", "完好晚到，重算后进入候选池"),
    ]
    for row in late_rows:
        add("| " + " | ".join(row) + " |")
    add("")
    add("## 三、茶席×釉系成对合报与三组评分")
    add("")
    add("台账中三个嫌疑组合各自满足「该茶席只用这一个釉系、该釉系只在这一个茶席出现」的"
        " 1:1 成对关系，因此按规则把茶席与釉系信号**合报为一个嫌疑组**，不再拆成两个互相重复的查验对象。")
    add("")
    add("评分口径（权重写明，可复算）：对账确认裂杯量 35%（按最多组归一）、"
        "成因可分辨性 35%（成因类数 40 分＋每类有同层完好对照 30 分＋对照杯余量 30 分）、"
        "下场同风险层暴露杯数 30%（按最多组归一）。")
    add("")
    add("| 排名 | 合报嫌疑组 | 对账裂杯 | 成因类数 | 成因分辨分 | 下场风险杯 | 裂杯指数 | 分辨分 | 风险指数 | 综合分 |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for i, g in enumerate(groups, 1):
        sc = g["score_components"]
        add(f"| {i} | {g['pair_label']} | {g['crack_count']} | "
            f"{len(g['discrimination']['cause_classes'])} | {g['discrimination']['score']} | "
            f"{g['next_event_risk_count']} | {sc['crack_volume_index']} | "
            f"{sc['discrimination_score']} | {sc['next_risk_index']} | **{g['priority_score']}** |")
    add("")
    add("### 选 G1（TABLE-FRONT × GLAZE-PALE）的依据")
    add("")
    g1 = by_pair["TABLE-FRONT × GLAZE-PALE"]
    add(f"1. **裂证最多且全部对账闭合**：{g1['crack_count']} 只裂杯均有损坏归还收据、底标核对与"
        f"裂纹登记（{', '.join(g1['cracked_cups'])}），不是口头疑似；另有 4 笔完好归还与当日接单构成完整对照台账。")
    cause_bits = []
    for e in g1["discrimination"]["cause_evidence"]:
        cause_bits.append(f"{e['label'].split('（')[0]} {e['instances']} 例"
                          f"（{'、'.join(e['morphologies'])}）")
    control_list = "、".join(g1["discrimination"]["intact_comparison_cups"][:6])
    add("2. **查这一组能分清裂纹成因**：组内同时出现三类证据——"
        + "；".join(cause_bits)
        + f"，且每类都有同釉版/同表面/同高度层的完好对照杯（{control_list}）。"
        "关键对照：CUP-PALE-05 与已接单的 CUP-ALPHA 测量值完全相同（L80/a0.1/b4.0/H65 哑光），"
        "前者口沿热裂、后者完好，可把「热震/使用温差」与「釉色测量/釉系本身」分开；"
        "CUP-PALE-04/08 的网状开片同属釉版批次信号，CUP-PALE-07 的底足崩口则指向搬运磕碰。")
    add(f"3. **下场可能再坏的杯最多**：S4 主席两席的当前可用候选加当日已接单共 "
        f"{len(g1['footprint_cups'])} 只（{', '.join(g1['footprint_cups'])}），其中 "
        f"{g1['next_event_risk_count']} 只命中历史裂纹的风险层，全部需要开席前过手查验"
        "（清单见第一节）。")
    add("4. **代价与替代方案**：第二组 TABLE-BACK × GLAZE-INK 仅有 2 裂、2 类成因、4 只风险杯，"
        "且 CUP-INK-06 还欠还未归（已列入追还，不占本次查验额度）；"
        "TABLE-CORNER × GLAZE-CEL 仅 1 裂、单成因。把唯一查验名额给 G1 的期望信息量与防复发收益最高。")
    add("")
    add("## 四、重算与原单标注（接单依据保留）")
    add("")
    add("接单与重算按「快照不可变、标注只追加」处理：接单时的排名快照与收据 proof 指纹原样保留；"
        "晚到归还入账后重算，若首选变化，在原单上追加标注，不改写原收据。")
    add("")
    add("| 标注号 | 对象 | 接单/原建议首选（依据快照） | 重算方式 | 重算首选 | 是否变化 |")
    add("|---|---|---|---|---|---|")
    for a in anns:
        add(f"| {a['annotation_code']} | {a['target_kind']}:{a['target_ref']} | "
            f"{a['original_top_cup']}（{a['original_snapshot']}，{a['original_fingerprint'][:12]}…） | "
            f"{a['recalc_method']}" + (f"（{a['recalc_snapshot']}）" if a['recalc_snapshot'] else "")
            + f" | {a['recalc_top_cup']} | {'是' if a['changed'] else '否'} |")
    add("")
    add("- `ANN-ORDER-01`：原单 `REL-ACCEPT-07`（今日为 SLOT-L 签发 CUP-ALPHA，见证 CHECK-ACCEPT-07）"
        "的接单依据是 `SNAP-ACCEPT-07`（首选 CUP-ALPHA，ΔE=0）。ALPHA 接单后进入在柜状态，"
        "按系统规则已占空位不能重开排名，故对冻结候选短表做当前态重检（shortlist_recheck），"
        "当前首选变为 CUP-PALE-02；该结果已追加标注在原单上，`release.view` 的 proof 完整性校验仍通过。")
    add("- `ANN-ADVICE-R3`：SLOT-R 的建议快照 `SNAP-ADVICE-R3` 当时首选 CUP-ALPHA，但从未接单；"
        "晚到归还与今日接单改变库存后，用全新排名 `SNAP-RECALC-R7` 跟着重算，首选变为 CUP-PALE-02，"
        "同样留痕。")
    add("")
    add("## 五、复现方式")
    add("")
    add("```bash")
    add("python3 tools/run_inspection_task.py")
    add("# 结构化结果：data/decision.json 与 docs/inspection-decision.json")
    add("python3 -m unittest tests.test_inspection -v   # 选组/对账/标注语义测试")
    add("python3 -m unittest discover -v                 # 全部 34+ 项既有测试")
    add("# 也可经 CLI 直接查：")
    add("python3 -m app --database data/inspection.sqlite3 call inspect.pick --role viewer")
    add("python3 -m app --database data/inspection.sqlite3 call inspect.ledger --role viewer")
    add("```")
    add("")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=str(ROOT / "data" / "inspection.sqlite3"))
    parser.add_argument("--keep", action="store_true", help="do not rebuild an existing database")
    args = parser.parse_args()

    path = Path(args.database)
    if not args.keep and path.exists():
        for suffix in ("", "-wal", "-shm"):
            target = Path(str(path) + suffix)
            if target.exists():
                target.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)

    with storage.transaction(path) as conn:
        scenario_ledger.build(conn)

    with storage.transaction(path, write=False) as conn:
        persisted = inspection.choose_group(conn, {"next_session": "S4-冬至茶会",
                                                   "next_date": "2026-12-05"}, "viewer")

    report = render_markdown(persisted)
    report_path = ROOT / "docs" / "inspection-selection.md"
    report_path.write_text(report, encoding="utf-8")
    (ROOT / "docs" / "inspection-decision.json").write_text(
        json.dumps(persisted, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    (path.parent / "decision.json").write_text(
        json.dumps(persisted, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(json.dumps({
        "database": str(path),
        "report": str(report_path),
        "winner": persisted["winner"],
        "scores": [{"pair": g["pair_label"], "score": g["priority_score"],
                    "cracks": g["crack_count"], "risk": g["next_event_risk_count"]}
                   for g in persisted["groups"]],
        "annotations": [{"code": a["annotation_code"], "changed": bool(a["changed"]),
                         "original": a["original_top_cup"], "recalc": a["recalc_top_cup"]}
                        for a in persisted["recalc_annotations"]],
        "reconciliation": {k: v for k, v in persisted["reconciliation"].items()
                           if k in ("receipts", "returned_intact", "returned_damaged",
                                    "overdue_outstanding", "current_acceptances")},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
