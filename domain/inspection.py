"""Choose the single (tea setting, glaze family) group to inspect pre-banquet.

The brief is a reconciliation-and-selection problem over the custody ledger:

* Every historical release is joined to its hold, counter witness and return.
  A chain still ``collected`` is an outstanding (欠还) cup and is never counted
  as intact, even if the counter believes it is fine.
* Suspect groups are the co-occurring (setting, glaze family) pairs. When a
  setting and a glaze family only ever appear together, the two signals are
  reported as one joint suspicion instead of two competing groups.
* Capacity covers exactly one group, so the choice balances three explicit
  criteria: reconciled crack volume, whether the group's own contrasts let an
  examiner distinguish crack causes, and how many cups in the next session's
  footprint share a historical crack risk stratum.
* Late return records stay attached to their original hold/receipt chain; they
  are never booked as new checkouts.
* Recommendations that were never accepted are recomputed with the current
  ledger. An accepted order keeps the snapshot basis frozen at acceptance; a
  recomputation is recorded as an append-only annotation on the original order
  when the preferred cup changes.
"""
from runtime.errors import BusinessError

from domain import matching, stock, vacancies
from domain.inputs import choice, clock, ref, sha, text

CAUSES = {
    "thermal_shock": "热震惊裂（口沿/杯身直线裂，指向热茶注入与温差）",
    "glaze_defect": "釉系缺陷（釉面开片/网状裂，指向釉料或烧成批次）",
    "impact": "机械磕碰（底足/口沿崩裂，指向搬运与摆放）",
    "unknown": "成因待现场查验",
}
CAUSE_ORDER = ("thermal_shock", "glaze_defect", "impact", "unknown")

# Weights of the transparent 0-100 group priority score.
W_CRACK_VOLUME = 0.35
W_DISCRIMINATION = 0.35
W_NEXT_RISK = 0.30

RECONCILE_SQL = """
SELECT r.code AS release, r.signed_at,
       h.code AS hold, h.state AS hold_state, h.created_at AS hold_created, h.prepared_by,
       s.code AS snapshot, s.setting AS setting, s.vacancy AS vacancy,
       s.vacancy_revision AS vacancy_revision, s.glaze_revision AS glaze_revision,
       h.cup AS cup, v.family AS family, v.physical_mark AS physical_mark,
       v.status AS cup_status, v.glaze_revision AS cup_chart_revision, v.finish AS finish,
       v.lightness AS lightness, v.a_axis AS a_axis, v.b_axis AS b_axis, v.height_mm AS height_mm,
       w.cup_mark AS witness_mark, w.receipt AS witness_receipt,
       t.receipt AS return_receipt, t.condition AS return_condition, t.recorded_at AS returned_at,
       c.report_code AS crack_report, c.cause_code AS cause_code, c.morphology AS morphology,
       c.session_code AS session, c.observed_at AS crack_at
FROM display_releases r
JOIN cup_holds h ON h.code = r.hold
JOIN candidate_snapshots s ON s.code = h.snapshot
JOIN spare_cups v ON v.code = h.cup
LEFT JOIN counter_witnesses w ON w.hold = h.code
LEFT JOIN cup_returns t ON t.hold = h.code
LEFT JOIN inspection_crack_reports c ON c.hold = h.code
ORDER BY r.signed_at, r.code, c.id
"""


def _rows(conn, sql, params=()):
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def reconcile_ledger(conn):
    """Return every receipt chain with its custody/reconciliation facts."""
    entries = _rows(conn, RECONCILE_SQL)
    day_start = clock(conn) - clock(conn) % 86400
    for item in entries:
        item["returned"] = item["hold_state"] == "returned" or item["return_receipt"] is not None
        item["outstanding"] = item["hold_state"] == "collected"
        item["current_order"] = item["outstanding"] and item["signed_at"] >= day_start
        item["intact"] = item["return_condition"] == "intact"
        item["damaged"] = item["return_condition"] == "damaged"
        mark_ok = item["witness_mark"] == item["physical_mark"]
        if item["returned"]:
            item["reconciled"] = mark_ok and item["return_receipt"] is not None
        elif item["outstanding"]:
            # 欠还的杯不算完好：chain is only consistent while the physical cup
            # is still registered as checked_out.
            item["reconciled"] = mark_ok and item["cup_status"] == "checked_out"
        else:
            item["reconciled"] = mark_ok
    outstanding = [e for e in entries if e["outstanding"] and not e["current_order"]]
    current_orders = [e for e in entries if e["current_order"]]
    damaged = [e for e in entries if e["damaged"]]
    intact = [e for e in entries if e["intact"]]
    summary = {
        "receipts": len(entries),
        "returned_intact": len(intact),
        "returned_damaged": len(damaged),
        "overdue_outstanding": len(outstanding),
        "current_acceptances": len(current_orders),
        "unreconciled": [
            {"release": e["release"], "hold": e["hold"], "cup": e["cup"],
             "state": e["hold_state"], "reason": "missing_return_or_state_mismatch"}
            for e in entries if not e["reconciled"]
        ],
        "outstanding_cups": [
            {"release": e["release"], "receipt": e["witness_receipt"], "cup": e["cup"],
             "mark": e["physical_mark"], "setting": e["setting"], "vacancy": e["vacancy"],
             "signed_at": e["signed_at"]}
            for e in outstanding
        ],
    }
    return {"entries": entries, "summary": summary}


def crack_intake(conn, body, _role):
    """Record a counter crack observation linked to its original custody chain."""
    report = ref(body, "report")
    cup_code = ref(body, "cup")
    stock.cup(conn, cup_code)  # validates the physical cup exists
    session = text(body, "session", 2, 40)
    morphology = text(body, "morphology", 4, 160)
    cause = choice(body, "cause", tuple(CAUSES))
    note = text(body, "cause_note", 4, 200)
    reporter = text(body, "reported_by", 2, 40)
    hold_code = ref(body, "hold") if body.get("hold") else None
    release_code = ref(body, "release") if body.get("release") else None
    return_receipt = ref(body, "return_receipt") if body.get("return_receipt") else None
    if hold_code is not None:
        row = conn.execute("SELECT cup FROM cup_holds WHERE code=?", (hold_code,)).fetchone()
        if row is None:
            raise BusinessError("Cup reservation does not exist", 404, code="hold_missing")
        if row["cup"] != cup_code:
            raise BusinessError("Crack report cup does not match the hold", code="crack_chain_mismatch")
    if release_code is not None:
        row = conn.execute("SELECT hold FROM display_releases WHERE code=?", (release_code,)).fetchone()
        if row is None:
            raise BusinessError("No signed tea-setting sample receipt", 404, code="release_missing")
        if hold_code is None:
            hold_code = row["hold"]
    if return_receipt is not None:
        row = conn.execute("SELECT hold,condition FROM cup_returns WHERE receipt=?",
                           (return_receipt,)).fetchone()
        if row is None:
            raise BusinessError("Return receipt has no custody record", 404, code="return_missing")
        if hold_code is not None and row["hold"] != hold_code:
            raise BusinessError("Late return must be attributed to its original receipt chain",
                                code="return_receipt_mismatch")
        if row["condition"] != "damaged":
            raise BusinessError("Crack intake must reference a damaged return", code="crack_not_damaged")
        if hold_code is None:
            hold_code = row["hold"]
    conn.execute(
        "INSERT INTO inspection_crack_reports(report_code,cup,hold,release,return_receipt,"
        "session_code,observed_at,morphology,cause_code,cause_note,reported_by) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (report, cup_code, hold_code, release_code, return_receipt,
         session, clock(conn), morphology, cause, note, reporter),
    )
    return {"report": report, "cup": cup_code, "hold": hold_code, "release": release_code,
            "return_receipt": return_receipt, "cause": cause, "cause_label": CAUSES[cause]}


def _setting_families(conn, setting):
    return [r["family"] for r in conn.execute(
        "SELECT DISTINCT family FROM display_vacancies WHERE setting=? ORDER BY family", (setting,))]


def _family_settings(conn, family):
    rows = conn.execute(
        "SELECT DISTINCT s.setting FROM display_releases r "
        "JOIN cup_holds h ON h.code=r.hold JOIN candidate_snapshots s ON s.code=h.snapshot "
        "JOIN spare_cups v ON v.code=h.cup WHERE v.family=? ORDER BY s.setting", (family,))
    return [r["setting"] for r in rows]


def _risk_matches(crack, candidate):
    """Whether a usable next-session cup shares a recurrence stratum with a crack."""
    cause = crack["cause_code"]
    if cause == "glaze_defect":
        return (candidate["family"] == crack["family"]
                and candidate["glaze_revision"] == crack["cup_chart_revision"]
                and candidate["finish"] == crack["finish"])
    if cause == "thermal_shock":
        return (candidate["family"] == crack["family"] and candidate["finish"] == crack["finish"]
                and abs(candidate["height_mm"] - crack["height_mm"]) <= 5)
    if cause == "impact":
        return candidate["family"] == crack["family"]
    return candidate["family"] == crack["family"]


def _discrimination(cracks, family_cups):
    """Score how well inspecting the group can separate the crack causes."""
    classes = sorted({c["cause_code"] for c in cracks}, key=CAUSE_ORDER.index)
    cracked_cups = {c["cup"] for c in cracks}
    intact = [c for c in family_cups if c["code"] not in cracked_cups and c["status"] != "quarantine"]
    matched = []
    for cause in classes:
        examples = [c for c in cracks if c["cause_code"] == cause]
        has_control = any(
            any(_risk_matches({**ex, "cause_code": cause},
                              {"family": cup["family"], "glaze_revision": cup["glaze_revision"],
                               "finish": cup["finish"], "height_mm": cup["height_mm"]})
                for cup in intact)
            for ex in examples
        )
        if has_control:
            matched.append(cause)
    volume_part = 40.0 * min(len(classes), 3) / 3.0
    stratum_part = 30.0 * (len(matched) / len(classes)) if classes else 0.0
    control_part = 30.0 * min(len(intact), 3) / 3.0
    score = round(volume_part + stratum_part + control_part, 1)
    notes = []
    for cause in classes:
        examples = [c for c in cracks if c["cause_code"] == cause]
        notes.append({
            "cause": cause, "label": CAUSES[cause], "instances": len(examples),
            "morphologies": sorted({c["morphology"] for c in examples}),
            "matched_intact_controls": len(matched) > 0 and cause in matched,
        })
    return {"score": score, "cause_classes": classes, "cause_evidence": notes,
            "intact_comparison_cups": [c["code"] for c in intact]}


def _group_metrics(conn, key, entries, cracks_by_group, next_session, next_date):
    setting, family = key
    group_entries = entries
    cracks = cracks_by_group.get(key, [])
    family_rows = _rows(conn, "SELECT * FROM spare_cups WHERE family=? ORDER BY code", (family,))
    family_cups = [dict(r) for r in family_rows]
    chart_rev = stock.head(conn, family)["revision"]

    setting_families = _setting_families(conn, setting)
    family_settings = _family_settings(conn, family)
    paired_exclusive = len(setting_families) == 1 and len(family_settings) == 1

    # Current usable footprint for the next session: every cup the live
    # matching would admit to this setting's vacancies, plus cups already
    # accepted on today's orders for the setting. Overdue outstanding cups
    # are neither intact nor available and stay in the reconciliation list.
    eligible = {}
    slot_matches = {}
    best_distance = {}
    for vacancy in conn.execute(
            "SELECT * FROM display_vacancies WHERE setting=? ORDER BY code", (setting,)).fetchall():
        goal = dict(vacancy)
        for cup in family_cups:
            verdict = matching.explain(conn, goal, cup, chart_rev)
            if verdict["eligible"]:
                eligible[cup["code"]] = cup
                slot_matches.setdefault(cup["code"], []).append(vacancy["code"])
                previous = best_distance.get(cup["code"])
                if previous is None or verdict["distance"] < previous:
                    best_distance[cup["code"]] = verdict["distance"]
    committed = {}
    for e in group_entries:
        if e["current_order"] and e["hold_state"] == "collected":
            committed[e["cup"]] = e
    footprint = dict(eligible)
    for code, e in committed.items():
        footprint.setdefault(code, stock.cup(conn, code))
        best_distance.setdefault(code, 0.0)

    risk = []
    for code, cup in footprint.items():
        cup_view = {"family": cup["family"], "glaze_revision": cup["glaze_revision"],
                    "finish": cup["finish"], "height_mm": cup["height_mm"]}
        reasons = sorted({c["cause_code"] for c in cracks if _risk_matches(c, cup_view)},
                         key=CAUSE_ORDER.index)
        if reasons:
            risk.append({"cup": code, "mark": cup["physical_mark"], "status": cup["status"],
                         "distance": best_distance.get(code),
                         "slots": slot_matches.get(code, []),
                         "committed_release": committed[code]["release"] if code in committed else None,
                         "risk_causes": reasons})
    risk.sort(key=lambda row: (row["distance"] is None, row["distance"] if row["distance"] is not None else 0,
                               row["cup"]))

    discrimination = _discrimination(cracks, family_cups)
    cracked_cups = sorted({c["cup"] for c in cracks})
    return {
        "setting": setting, "family": family,
        "pair_label": f"{setting} × {family}",
        "setting_families": setting_families, "family_settings": family_settings,
        "paired_exclusive": paired_exclusive,
        "joint_suspicion": paired_exclusive,
        "crack_count": len(cracks),
        "cracked_cups": cracked_cups,
        "crack_reports": [{"report": c["crack_report"], "cup": c["cup"], "session": c["session"],
                           "cause": c["cause_code"], "morphology": c["morphology"],
                           "return_receipt": c["return_receipt"]} for c in cracks],
        "discrimination": discrimination,
        "next_session": next_session, "next_date": next_date,
        "footprint_cups": sorted(footprint),
        "next_event_risk_count": len(risk),
        "next_event_risk_cups": risk,
        "overdue_outstanding_in_group": [
            {"release": e["release"], "cup": e["cup"], "receipt": e["witness_receipt"]}
            for e in group_entries if e["outstanding"] and not e["current_order"]
        ],
    }


def choose_group(conn, body, _role):
    """Reconcile the ledger and return the ranked single-group choice."""
    body = body or {}
    next_session = body.get("next_session", "S4-冬至茶会")
    if not isinstance(next_session, str) or not 2 <= len(next_session.strip()) <= 40:
        raise BusinessError("Invalid next session label", 422, code="input")
    next_session = next_session.strip()
    next_date = body.get("next_date", "2026-12-05")
    ledger = reconcile_ledger(conn)
    entries = ledger["entries"]

    cracks = [e for e in entries if e["cause_code"]]
    groups_map = {}
    for c in cracks:
        key = (c["setting"], c["family"])
        groups_map.setdefault(key, []).append(c)

    groups = []
    for key, crack_rows in groups_map.items():
        group_entries = [e for e in entries if (e["setting"], e["family"]) == key]
        metrics = _group_metrics(conn, key, group_entries, groups_map, next_session, next_date)
        groups.append(metrics)

    max_cracks = max((g["crack_count"] for g in groups), default=0)
    max_risk = max((g["next_event_risk_count"] for g in groups), default=0)
    for g in groups:
        crack_index = 100.0 * g["crack_count"] / max_cracks if max_cracks else 0.0
        risk_index = 100.0 * g["next_event_risk_count"] / max_risk if max_risk else 0.0
        g["score_components"] = {
            "crack_volume_index": round(crack_index, 1),
            "discrimination_score": g["discrimination"]["score"],
            "next_risk_index": round(risk_index, 1),
            "weights": {"crack_volume": W_CRACK_VOLUME, "discrimination": W_DISCRIMINATION,
                        "next_risk": W_NEXT_RISK},
        }
        g["priority_score"] = round(
            W_CRACK_VOLUME * crack_index
            + W_DISCRIMINATION * g["discrimination"]["score"]
            + W_NEXT_RISK * risk_index, 2)
    groups.sort(key=lambda g: (-g["priority_score"], -g["crack_count"],
                               -g["next_event_risk_count"], -len(g["discrimination"]["cause_classes"]),
                               g["pair_label"]))
    winner = groups[0] if groups and groups[0]["crack_count"] > 0 else None
    annotations = _annotation_rows(conn)
    return {
        "brief": "柜台连收裂杯，开席前只够查验一组",
        "next_session": next_session, "next_date": next_date,
        "reconciliation": ledger["summary"],
        "rules_applied": [
            "历次领用/归还逐单对账；collected 未还列为欠还，不计完好",
            "茶席与釉系 1:1 成对出现时合并为一个嫌疑组（合报）",
            "按裂杯对账量、成因可分辨性、下场同风险层杯数加权排序，只取首选一组",
            "晚到归还按 hold→release 原收据链归属，不新立领用",
            "未接单建议随当前台账重算；接单依据快照留痕，首选变化在原单追加重算标注",
        ],
        "groups": groups,
        "winner": None if winner is None else {
            "pair": winner["pair_label"], "setting": winner["setting"], "family": winner["family"],
            "priority_score": winner["priority_score"],
            "inspection_cups": winner["next_event_risk_cups"],
            "reference_cracked_cups": winner["cracked_cups"],
        },
        "recalc_annotations": annotations,
    }


def ledger_report(conn, body, _role):
    return reconcile_ledger(conn)


def _annotation_rows(conn):
    return _rows(conn, "SELECT * FROM recalc_annotations ORDER BY id")


def _recheck_shortlist(conn, snapshot_code):
    """Re-evaluate a frozen ranking shortlist against current physical state.

    Unlike ``matching.inspect`` this does not raise ``vacancy_filled``: for an
    accepted order the slot is supposed to be occupied by the accepted cup, and
    the recomputation only asks which archived candidates remain current.
    """
    record = matching.snapshot(conn, snapshot_code)
    target = vacancies.vacancy(conn, record["setting"], record["vacancy"])
    chart = stock.head(conn, target["family"])
    if chart["revision"] != record["glaze_revision"]:
        raise BusinessError("The candidate search uses an older glaze chart", code="glaze_obsolete")
    visible = []
    for item in record["results"]["candidates"]:
        result = matching.explain(conn, target, stock.cup(conn, item["cup"]), chart["revision"])
        if result["eligible"] and result["measurement_fingerprint"] == item["measurement_fingerprint"]:
            visible.append(item)
    return {"snapshot": snapshot_code, "original_candidates": len(record["results"]["candidates"]),
            "current_candidates": visible, "fingerprint": record["fingerprint"]}


def record_annotation(conn, *, code, target_kind, target_ref, setting, vacancy,
                      original_snapshot, original_top, original_fingerprint,
                      method, recalc_top, recalc_fingerprint, changed, detail,
                      recalc_snapshot=None):
    conn.execute(
        "INSERT INTO recalc_annotations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (None, code, target_kind, target_ref, setting, vacancy, original_snapshot,
         original_top, original_fingerprint, method, recalc_snapshot, recalc_top,
         recalc_fingerprint, 1 if changed else 0, detail, clock(conn)),
    )
    return _rows(conn, "SELECT * FROM recalc_annotations WHERE annotation_code=?", (code,))[0]


def recompute(conn, body, _role):
    """Recompute one accepted order or unaccepted advice and annotate the original."""
    code = ref(body, "annotation")
    kind = choice(body, "target_kind", ("release", "advice"))
    target = ref(body, "target")
    supplied_recalc = ref(body, "recalc_snapshot") if body.get("recalc_snapshot") else None

    if kind == "release":
        found = conn.execute("SELECT * FROM display_releases WHERE code=?", (target,)).fetchone()
        if found is None:
            raise BusinessError("No signed tea-setting sample receipt", 404, code="release_missing")
        hold = conn.execute("SELECT * FROM cup_holds WHERE code=?", (found["hold"],)).fetchone()
        original_snapshot = hold["snapshot"]
        original_snap = matching.snapshot(conn, original_snapshot)
        original_top = hold["cup"]
        original_fp = original_snap["fingerprint"]
        setting, vacancy = original_snap["setting"], original_snap["vacancy"]
        # The accepted slot is occupied by the signed cup, so a fresh vacancy
        # rank is refused by design; recheck the frozen shortlist in place.
        view = _recheck_shortlist(conn, original_snapshot)
        current = view["current_candidates"]
        recalc_top = current[0]["cup"] if current else None
        bundle = {"method": "shortlist_recheck", "original_candidates": view["original_candidates"],
                  "current_candidates": current}
        recalc_fp = sha(bundle)
        method, recalc_snapshot = "shortlist_recheck", None
        detail = ("接单依据快照 %s（首选 %s，指纹 %s）原样保留；按当前台账重检原短list，"
                  "当前首选 %s。原收据 proof 与指纹未改写。"
                  % (original_snapshot, original_top, original_fp[:12], recalc_top))
    else:
        original_snap = matching.snapshot(conn, target)
        original_snapshot = target
        original_results = original_snap["results"]["candidates"]
        original_top = original_results[0]["cup"] if original_results else None
        original_fp = original_snap["fingerprint"]
        setting, vacancy = original_snap["setting"], original_snap["vacancy"]
        if supplied_recalc:
            rec = matching.snapshot(conn, supplied_recalc)
            if (rec["setting"], rec["vacancy"]) != (setting, vacancy):
                raise BusinessError("Recalculation snapshot targets another vacancy",
                                    code="snapshot_mismatch")
            recalc_snapshot = supplied_recalc
            recalc_top = rec["results"]["candidates"][0]["cup"] if rec["results"]["candidates"] else None
            recalc_fp = rec["fingerprint"]
            method = "fresh_rank"
        else:
            view = _recheck_shortlist(conn, target)
            current = view["current_candidates"]
            recalc_top = current[0]["cup"] if current else None
            recalc_snapshot = None
            recalc_fp = sha({"current_candidates": current})
            method = "shortlist_recheck"
        detail = ("未接单建议 %s 的接单时排名首选 %s（指纹 %s）；随晚到归还与当前库存重算，"
                  "新首选 %s（%s）。"
                  % (target, original_top, original_fp[:12], recalc_top, method))

    changed = original_top != recalc_top
    annotation = record_annotation(
        conn, code=code, target_kind=kind, target_ref=target, setting=setting, vacancy=vacancy,
        original_snapshot=original_snapshot, original_top=original_top, original_fingerprint=original_fp,
        method=method, recalc_snapshot=recalc_snapshot, recalc_top=recalc_top,
        recalc_fingerprint=recalc_fp, changed=changed, detail=detail)
    return {"annotation": code, "target_kind": kind, "target": target, "changed": changed,
            "original_top": original_top, "recalc_top": recalc_top, "annotation_row": annotation}
