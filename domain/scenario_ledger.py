"""Reconstruct the counter's historical ledger for the 2026-12-04 brief.

The repository ships only the small base fixture in :mod:`domain.seed`.  The
selection brief refers to several past sessions, a batch of cracked cups at the
counter, three exclusive (tea setting, glaze family) pairs, one overdue
outstanding cup, late returns that must stay on their original receipts, an
unaccepted advice and one accepted order with a later recomputation.

This module builds that deterministic fictional ledger *through the same domain
handlers and schema* the service uses, so every reconciliation and ranking the
analysis performs is over real persisted records rather than inline data.
"""
from datetime import datetime, timezone

from domain import holds, inspection, matching, releases, seed as seed_module, stock, vacancies
from domain.inputs import pack, sha

CHART_REF = {"GLAZE-PALE": "CHART-PALE-1", "GLAZE-INK": "CHART-INK-1", "GLAZE-CEL": "CHART-CEL-1"}


def _ts(year, month, day, hour=10):
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp())


S1_SIGNED = _ts(2026, 10, 18, 11)
S1_RETURN = _ts(2026, 10, 18, 15)
S2_SIGNED = _ts(2026, 11, 8, 11)
S2_RETURN = _ts(2026, 11, 8, 15)
S3_SIGNED = _ts(2026, 11, 22, 11)
S3_RETURN = _ts(2026, 11, 22, 15)

MASTER_CUPS = [
    # TABLE-FRONT x GLAZE-PALE (the paired suspect group with five cracks)
    ("CUP-PALE-02", "GLAZE-PALE", "MARK-PALE-02", 80.2, 0.2, 4.1, 65, "matte"),
    ("CUP-PALE-03", "GLAZE-PALE", "MARK-PALE-03", 80.5, 0.0, 3.8, 66, "matte"),
    ("CUP-PALE-04", "GLAZE-PALE", "MARK-PALE-04", 79.8, 0.3, 4.2, 64, "matte"),
    ("CUP-PALE-05", "GLAZE-PALE", "MARK-PALE-05", 80.0, 0.1, 4.0, 65, "matte"),
    ("CUP-PALE-06", "GLAZE-PALE", "MARK-PALE-06", 80.1, 0.2, 4.1, 66, "matte"),
    ("CUP-PALE-07", "GLAZE-PALE", "MARK-PALE-07", 79.9, 0.2, 4.0, 65, "matte"),
    ("CUP-PALE-08", "GLAZE-PALE", "MARK-PALE-08", 79.7, 0.4, 4.3, 66, "matte"),
    ("CUP-PALE-09", "GLAZE-PALE", "MARK-PALE-09", 80.3, 0.0, 3.9, 64, "matte"),
    # TABLE-BACK x GLAZE-INK
    ("CUP-INK-02", "GLAZE-INK", "MARK-INK-02", 80.1, 0.1, 4.0, 65, "matte"),
    ("CUP-INK-03", "GLAZE-INK", "MARK-INK-03", 80.0, 0.2, 4.1, 65, "matte"),
    ("CUP-INK-04", "GLAZE-INK", "MARK-INK-04", 79.9, 0.3, 4.2, 66, "matte"),
    ("CUP-INK-05", "GLAZE-INK", "MARK-INK-05", 80.2, 0.0, 3.9, 66, "matte"),
    ("CUP-INK-06", "GLAZE-INK", "MARK-INK-06", 80.0, 0.1, 4.0, 71, "matte"),
    ("CUP-INK-07", "GLAZE-INK", "MARK-INK-07", 80.1, 0.2, 4.1, 70, "matte"),
    # TABLE-CORNER x GLAZE-CEL
    ("CUP-CEL-01", "GLAZE-CEL", "MARK-CEL-01", 78.0, 2.0, 6.0, 68, "matte"),
    ("CUP-CEL-02", "GLAZE-CEL", "MARK-CEL-02", 78.3, 2.1, 6.2, 69, "matte"),
    ("CUP-CEL-03", "GLAZE-CEL", "MARK-CEL-03", 77.8, 1.9, 5.8, 67, "matte"),
    ("CUP-CEL-04", "GLAZE-CEL", "MARK-CEL-04", 78.1, 2.2, 6.1, 68, "matte"),
    ("CUP-CEL-05", "GLAZE-CEL", "MARK-CEL-05", 79.0, 2.5, 6.5, 70, "matte"),
]

# Historical custody chains.  ``late`` means the return reaches the counter on
# 2026-12-04 and is therefore replayed through release.return at build time.
CHAINS = [
    # --- TABLE-FRONT / GLAZE-PALE ---
    dict(rel="REL-S1-L01", hold="HOLD-S1-L01", slot="SLOT-L", cup="CUP-PALE-02", mark="MARK-PALE-02",
         signed=S1_SIGNED, witness="CHECK-S1-L01", ret="RET-S1-L01", returned=S1_RETURN, cond="intact"),
    dict(rel="REL-S1-09", hold="HOLD-S1-09", slot="SLOT-L", cup="CUP-PALE-09", mark="MARK-PALE-09",
         signed=S1_SIGNED, witness="CHECK-S1-09", late=dict(receipt="RET-LATE-D2", cond="damaged",
             report="CRACK-LATE-2", session="S1秋茶会（晚到归还）",
             morphology="杯身纵向贯通裂纹，口沿带惊口", cause="thermal_shock",
             note="热茶注入后出现的热震惊裂；晚到归还仍归原收据 REL-S1-09")),
    dict(rel="REL-S2-L02", hold="HOLD-S2-L02", slot="SLOT-R", cup="CUP-BETA", mark="MARK-BETA",
         signed=S2_SIGNED, witness="CHECK-S2-L02", ret="RET-S2-L02", returned=S2_RETURN, cond="intact"),
    dict(rel="REL-S2-04", hold="HOLD-S2-04", slot="SLOT-L", cup="CUP-PALE-04", mark="MARK-PALE-04",
         signed=S2_SIGNED, witness="CHECK-S2-04", ret="RET-S2-04", returned=S2_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-04", session="S2寒露席", morphology="釉面网状开片，胎体未见裂",
                   cause="glaze_defect", note="同批暖白釉多杯细碎开片，指向釉料或烧成批次")),
    dict(rel="REL-S2-06", hold="HOLD-S2-06", slot="SLOT-L", cup="CUP-PALE-06", mark="MARK-PALE-06",
         signed=S2_SIGNED, witness="CHECK-S2-06", late=dict(receipt="RET-LATE-I1", cond="intact")),
    dict(rel="REL-S3-R03", hold="HOLD-S3-R03", slot="SLOT-R", cup="CUP-PALE-03", mark="MARK-PALE-03",
         signed=S3_SIGNED, witness="CHECK-S3-R03", ret="RET-S3-R03", returned=S3_RETURN, cond="intact"),
    dict(rel="REL-S3-05", hold="HOLD-S3-05", slot="SLOT-L", cup="CUP-PALE-05", mark="MARK-PALE-05",
         signed=S3_SIGNED, witness="CHECK-S3-05", late=dict(receipt="RET-LATE-D1", cond="damaged",
             report="CRACK-LATE-1", session="S3霜降展（晚到归还）",
             morphology="口沿一处直线惊裂并延伸至杯腹", cause="thermal_shock",
             note="与 CUP-ALPHA 测量 profile 完全相同而 ALPHA 未裂，指向使用温差而非色釉测量")),
    dict(rel="REL-S3-07", hold="HOLD-S3-07", slot="SLOT-L", cup="CUP-PALE-07", mark="MARK-PALE-07",
         signed=S3_SIGNED, witness="CHECK-S3-07", ret="RET-S3-07", returned=S3_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-07", session="S3霜降展", morphology="底足磕裂并伴小崩口",
                   cause="impact", note="归还时底标旁有磕碰痕，疑搬运叠放造成")),
    dict(rel="REL-S3-08", hold="HOLD-S3-08", slot="SLOT-L", cup="CUP-PALE-08", mark="MARK-PALE-08",
         signed=S3_SIGNED, witness="CHECK-S3-08", ret="RET-S3-08", returned=S3_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-08", session="S3霜降展", morphology="釉面开片呈网状，口沿釉层剥落",
                   cause="glaze_defect", note="第二批暖白釉开片，与 CUP-PALE-04 同属釉系嫌疑")),
    # --- TABLE-BACK / GLAZE-INK ---
    dict(rel="REL-S1-BL01", hold="HOLD-S1-BL01", slot="SLOT-BL", cup="CUP-OTHER", mark="MARK-OTHER",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S1_SIGNED, witness="CHECK-S1-BL01",
         ret="RET-S1-BL01", returned=S1_RETURN, cond="intact"),
    dict(rel="REL-S1-BL03", hold="HOLD-S1-BL03", slot="SLOT-BL", cup="CUP-INK-03", mark="MARK-INK-03",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S1_SIGNED, witness="CHECK-S1-BL03",
         ret="RET-S1-BL03", returned=S1_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-INK3", session="S1秋茶会", morphology="底足横向磕裂",
                   cause="impact", note="侧席搬运磕碰留下的机械伤")),
    dict(rel="REL-S2-BL02", hold="HOLD-S2-BL02", slot="SLOT-BL", cup="CUP-INK-02", mark="MARK-INK-02",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S2_SIGNED, witness="CHECK-S2-BL02",
         ret="RET-S2-BL02", returned=S2_RETURN, cond="intact"),
    dict(rel="REL-S3-BL05", hold="HOLD-S3-BL05", slot="SLOT-BL", cup="CUP-INK-05", mark="MARK-INK-05",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S3_SIGNED, witness="CHECK-S3-BL05",
         ret="RET-S3-BL05", returned=S3_RETURN, cond="intact"),
    dict(rel="REL-S3-BL04", hold="HOLD-S3-BL04", slot="SLOT-BL", cup="CUP-INK-04", mark="MARK-INK-04",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S3_SIGNED, witness="CHECK-S3-BL04",
         ret="RET-S3-BL04", returned=S3_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-INK4", session="S3霜降展", morphology="墨边釉面细密开片",
                   cause="glaze_defect", note="墨边带批次性开片迹象")),
    dict(rel="REL-S3-BR06", hold="HOLD-S3-BR06", slot="SLOT-BR", cup="CUP-INK-06", mark="MARK-INK-06",
         setting="TABLE-BACK", family="GLAZE-INK", signed=S3_SIGNED, witness="CHECK-S3-BR06",
         outstanding=True),
    # --- TABLE-CORNER / GLAZE-CEL ---
    dict(rel="REL-S1-CL01", hold="HOLD-S1-CL01", slot="SLOT-CL", cup="CUP-CEL-01", mark="MARK-CEL-01",
         setting="TABLE-CORNER", family="GLAZE-CEL", signed=S1_SIGNED, witness="CHECK-S1-CL01",
         ret="RET-S1-CL01", returned=S1_RETURN, cond="intact"),
    dict(rel="REL-S2-CL02", hold="HOLD-S2-CL02", slot="SLOT-CL", cup="CUP-CEL-02", mark="MARK-CEL-02",
         setting="TABLE-CORNER", family="GLAZE-CEL", signed=S2_SIGNED, witness="CHECK-S2-CL02",
         ret="RET-S2-CL02", returned=S2_RETURN, cond="intact"),
    dict(rel="REL-S3-CL03", hold="HOLD-S3-CL03", slot="SLOT-CL", cup="CUP-CEL-03", mark="MARK-CEL-03",
         setting="TABLE-CORNER", family="GLAZE-CEL", signed=S3_SIGNED, witness="CHECK-S3-CL03",
         ret="RET-S3-CL03", returned=S3_RETURN, cond="damaged",
         crack=dict(report="CRACK-H-CEL3", session="S3霜降展", morphology="口沿惊裂",
                   cause="thermal_shock", note="角席热水注入温差导致的单次热震")),
    dict(rel="REL-S3-CL04", hold="HOLD-S3-CL04", slot="SLOT-CL", cup="CUP-CEL-04", mark="MARK-CEL-04",
         setting="TABLE-CORNER", family="GLAZE-CEL", signed=S3_SIGNED, witness="CHECK-S3-CL04",
         ret="RET-S3-CL04", returned=S3_RETURN, cond="intact"),
]


def _add_master_data(conn):
    seed_module.seed(conn)
    stock.new_family(conn, {"family": "GLAZE-CEL", "label": "角席青灰釉带",
                           "chart_ref": "CHART-CEL-1"}, "admin")
    vacancies.add_setting(conn, {"setting": "TABLE-BACK", "label": "后排陈列茶席"}, "admin")
    vacancies.add_setting(conn, {"setting": "TABLE-CORNER", "label": "角席青灰茶位"}, "admin")
    vacancies.add(conn, {"setting": "TABLE-BACK", "vacancy": "SLOT-BL", "family": "GLAZE-INK",
                         "lightness": 80, "a_axis": 0.1, "b_axis": 4.0, "height_mm": 65,
                         "finish": "matte", "delta_limit": 3, "height_limit": 3,
                         "intake_ref": "INTAKE-BL", "note": "后排左位墨边带实测空位"}, "operator")
    vacancies.add(conn, {"setting": "TABLE-BACK", "vacancy": "SLOT-BR", "family": "GLAZE-INK",
                         "lightness": 80, "a_axis": 0.1, "b_axis": 4.0, "height_mm": 70,
                         "finish": "matte", "delta_limit": 3, "height_limit": 4,
                         "intake_ref": "INTAKE-BR", "note": "后排右位高身墨边杯空位"}, "operator")
    vacancies.add(conn, {"setting": "TABLE-CORNER", "vacancy": "SLOT-CL", "family": "GLAZE-CEL",
                         "lightness": 78, "a_axis": 2.0, "b_axis": 6.0, "height_mm": 68,
                         "finish": "matte", "delta_limit": 4, "height_limit": 4,
                         "intake_ref": "INTAKE-CL", "note": "角席青灰釉实测空位"}, "operator")
    for code, family, mark, lightness, a, b, height, finish in MASTER_CUPS:
        stock.add_cup(conn, {"cup": code, "family": family, "revision": 1, "physical_mark": mark,
                             "lightness": lightness, "a_axis": a, "b_axis": b, "height_mm": height,
                             "finish": finish}, "operator")


def _insert_chain(conn, ch):
    setting = ch.get("setting", "TABLE-FRONT")
    family = ch.get("family", "GLAZE-PALE")
    snap = "SNAP-" + ch["rel"]
    bundle = {"candidates": [], "exclusion_counts": {}}
    fp = sha([setting, ch["slot"], 1, 1, bundle])
    conn.execute(
        "INSERT INTO candidate_snapshots(code,setting,vacancy,vacancy_revision,glaze_revision,"
        "results,fingerprint,created_at) VALUES (?,?,?,?,?,?,?,?)",
        (snap, setting, ch["slot"], 1, 1, pack(bundle), fp, ch["signed"]))
    state = "collected" if (ch.get("late") or ch.get("outstanding")) else "returned"
    conn.execute(
        "INSERT INTO cup_holds(code,snapshot,cup,expires_at,created_at,prepared_by,state) "
        "VALUES (?,?,?,?,?,?,?)",
        (ch["hold"], snap, ch["cup"], ch["signed"] + 1800, ch["signed"], "operator", state))
    conn.execute(
        "INSERT INTO counter_witnesses(hold,cup_mark,witnessed_glaze,receipt,note) VALUES (?,?,?,?,?)",
        (ch["hold"], ch["mark"], 1, ch["witness"], "柜台核底标与当前釉图一致"))
    representation = {"cup": ch["cup"], "physical_mark": ch["mark"],
                      "chart_ref": CHART_REF[family], "glaze_revision": 1, "setting": setting,
                      "vacancy": ch["slot"], "vacancy_revision": 1,
                      "counter_receipt": ch["witness"], "shortlist": fp}
    proof = pack(representation)
    conn.execute(
        "INSERT INTO display_releases(code,hold,proof,fingerprint,signed_at) VALUES (?,?,?,?,?)",
        (ch["rel"], ch["hold"], proof, sha(representation), ch["signed"]))
    if ch.get("ret"):
        conn.execute("INSERT INTO cup_returns(hold,receipt,condition,recorded_at) VALUES (?,?,?,?)",
                     (ch["hold"], ch["ret"], ch["cond"], ch["returned"]))
        cup_state = "quarantine" if ch["cond"] == "damaged" else "stock"
        conn.execute("UPDATE spare_cups SET status=? WHERE code=?", (cup_state, ch["cup"]))
        stock.event(conn, ch["cup"], "return:" + ch["cond"], 1, ch["ret"])
    elif ch.get("late") or ch.get("outstanding"):
        conn.execute("UPDATE spare_cups SET status='checked_out' WHERE code=?", (ch["cup"],))
        stock.event(conn, ch["cup"], "collected", 1, ch["rel"])
    if ch.get("crack"):
        cr = ch["crack"]
        conn.execute(
            "INSERT INTO inspection_crack_reports(report_code,cup,hold,release,return_receipt,"
            "session_code,observed_at,morphology,cause_code,cause_note,reported_by) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (cr["report"], ch["cup"], ch["hold"], ch["rel"], ch["ret"], cr["session"],
             ch["returned"], cr["morphology"], cr["cause"], cr["note"], "柜台柜员-林"))


def build(conn):
    """Build the full ledger and run today's late returns, acceptance and recalc.

    Returns the final :func:`domain.inspection.choose_group` decision.
    """
    _add_master_data(conn)

    # An advice for SLOT-R that was ranked during reconciliation but never
    # converted into a hold/order (没接单的建议). Frozen basis = today's build
    # state at planning time; the top pick is CUP-ALPHA.
    advice = matching.query(conn, {"setting": "TABLE-FRONT", "vacancy": "SLOT-R",
                                  "snapshot": "SNAP-ADVICE-R3"}, "viewer")
    assert advice["candidates"][0]["cup"] == "CUP-ALPHA", advice["candidates"][0]
    conn.execute("UPDATE candidate_snapshots SET created_at=? WHERE code='SNAP-ADVICE-R3'", (S3_SIGNED,))

    # Historical chains (on-time returns, cracks, the overdue cup and the
    # three records whose physical returns arrive only today).
    for ch in CHAINS:
        _insert_chain(conn, ch)

    # Today's late-arriving returns are replayed through the real return
    # command: each is attributed to its original hold/receipt by construction.
    for ch in CHAINS:
        late = ch.get("late")
        if not late:
            continue
        result = releases.returned(conn, {
            "hold": ch["hold"], "cup_mark": ch["mark"], "condition": late["cond"],
            "return_receipt": late["receipt"]}, "operator")
        assert result["receipt"] == late["receipt"]
        if late.get("report"):
            inspection.crack_intake(conn, {
                "report": late["report"], "cup": ch["cup"], "hold": ch["hold"],
                "release": ch["rel"], "return_receipt": late["receipt"],
                "session": late["session"], "morphology": late["morphology"],
                "cause": late["cause"], "cause_note": late["note"],
                "reported_by": "柜台柜员-林"}, "operator")

    # This morning's accepted order (接单) for the FRONT left slot: its
    # snapshot basis is frozen before any recomputation annotation.
    accepted = matching.query(conn, {"setting": "TABLE-FRONT", "vacancy": "SLOT-L",
                                      "snapshot": "SNAP-ACCEPT-07"}, "viewer")
    assert accepted["candidates"][0]["cup"] == "CUP-ALPHA", accepted["candidates"][0]
    holds_res = holds.reserve(
        conn, {"snapshot": "SNAP-ACCEPT-07", "cup": "CUP-ALPHA", "hold": "HOLD-ACCEPT-07",
               "seconds": 1800}, "operator")
    assert holds_res["state"] == "reserved"
    holds.attest(conn, {
        "hold": "HOLD-ACCEPT-07", "cup_mark": "MARK-ALPHA", "glaze_revision": 1,
        "receipt": "CHECK-ACCEPT-07", "note": "开席前柜台核对底标与暖白釉图"}, "operator")
    signed = releases.sign(conn, {"hold": "HOLD-ACCEPT-07", "release": "REL-ACCEPT-07",
                                  "counter_receipt": "CHECK-ACCEPT-07"}, "admin")
    assert signed["code"] == "REL-ACCEPT-07"

    # Concurrency-safe recalculation: keep the acceptance basis, annotate the
    # original order when the current preferred cup changes.
    ann_order = inspection.recompute(conn, {
        "annotation": "ANN-ORDER-01", "target_kind": "release", "target": "REL-ACCEPT-07"}, "operator")
    assert ann_order["changed"] is True and ann_order["recalc_top"] == "CUP-PALE-02", ann_order

    recalc_advice = matching.query(conn, {"setting": "TABLE-FRONT", "vacancy": "SLOT-R",
                                           "snapshot": "SNAP-RECALC-R7"}, "viewer")
    assert recalc_advice["candidates"][0]["cup"] == "CUP-PALE-02", recalc_advice["candidates"][0]
    ann_advice = inspection.recompute(conn, {
        "annotation": "ANN-ADVICE-R3", "target_kind": "advice", "target": "SNAP-ADVICE-R3",
        "recalc_snapshot": "SNAP-RECALC-R7"}, "operator")
    assert ann_advice["changed"] is True, ann_advice

    decision = inspection.choose_group(
        conn, {"next_session": "S4-冬至茶会", "next_date": "2026-12-05"}, "viewer")
    return decision
