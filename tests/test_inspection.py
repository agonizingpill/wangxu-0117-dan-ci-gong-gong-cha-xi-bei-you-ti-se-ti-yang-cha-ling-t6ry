"""Tests for the pre-banquet group selection, reconciliation and recalc marks."""
from runtime import storage
from runtime.errors import BusinessError
from tests import CupCase
from domain import inspection, releases, scenario_ledger


class InspectionSelectionTests(CupCase):
    def build_ledger(self):
        with storage.transaction(self.path) as conn:
            decision = scenario_ledger.build(conn)
        return decision

    def test_pristine_seed_has_no_crack_group_or_winner(self):
        with storage.transaction(self.path, write=False) as conn:
            decision = inspection.choose_group(conn, {}, "viewer")
        self.assertIsNone(decision["winner"])
        self.assertEqual(decision["groups"], [])
        self.assertEqual(decision["reconciliation"]["receipts"], 0)

    def test_task_ledger_selects_the_exclusive_front_pale_pair(self):
        decision = self.build_ledger()
        winner = decision["winner"]
        self.assertEqual((winner["setting"], winner["family"]),
                         ("TABLE-FRONT", "GLAZE-PALE"))
        self.assertEqual(winner["pair"], "TABLE-FRONT × GLAZE-PALE")
        scores = {g["pair_label"]: g for g in decision["groups"]}
        self.assertEqual(scores["TABLE-FRONT × GLAZE-PALE"]["crack_count"], 5)
        self.assertEqual(scores["TABLE-BACK × GLAZE-INK"]["crack_count"], 2)
        self.assertEqual(scores["TABLE-CORNER × GLAZE-CEL"]["crack_count"], 1)
        # The accepted ALPHA order is the distance-zero committed cup and leads
        # the ordered checklist; all five footprint cups carry risk strata.
        checklist = winner["inspection_cups"]
        self.assertEqual([c["cup"] for c in checklist],
                         ["CUP-ALPHA", "CUP-PALE-02", "CUP-PALE-06", "CUP-PALE-03", "CUP-BETA"])
        self.assertEqual({c["cup"] for c in checklist},
                         {"CUP-ALPHA", "CUP-BETA", "CUP-PALE-02", "CUP-PALE-03", "CUP-PALE-06"})
        self.assertTrue(all(c["risk_causes"] for c in checklist))
        # The winner is the only group with all three cause classes and 100 score.
        self.assertEqual(scores["TABLE-FRONT × GLAZE-PALE"]["discrimination"]["cause_classes"],
                         ["thermal_shock", "glaze_defect", "impact"])
        self.assertEqual(winner["priority_score"], 100.0)

    def test_reconciliation_counts_are_exact_and_outstanding_is_not_intact(self):
        self.build_ledger()
        with storage.transaction(self.path, write=False) as conn:
            decision = inspection.choose_group(conn, {}, "viewer")
        rec = decision["reconciliation"]
        self.assertEqual(rec["receipts"], 20)
        self.assertEqual(rec["returned_intact"], 10)
        self.assertEqual(rec["returned_damaged"], 8)
        self.assertEqual(rec["overdue_outstanding"], 1)
        self.assertEqual(rec["current_acceptances"], 1)
        self.assertEqual(rec["unreconciled"], [])
        self.assertEqual(rec["outstanding_cups"][0]["cup"], "CUP-INK-06")
        # The overdue cup is excluded from the next-event footprint/risk count.
        back = next(g for g in decision["groups"] if g["pair_label"] == "TABLE-BACK × GLAZE-INK")
        self.assertNotIn("CUP-INK-06", back["footprint_cups"])
        self.assertEqual(back["next_event_risk_count"], 4)
        with storage.transaction(self.path, write=False) as conn:
            late = conn.execute(
                "SELECT receipt,hold,condition FROM cup_returns "
                "WHERE receipt IN ('RET-LATE-D1','RET-LATE-D2','RET-LATE-I1') ORDER BY receipt"
            ).fetchall()
        self.assertEqual({r["receipt"]: (r["hold"], r["condition"]) for r in late}, {
            "RET-LATE-D1": ("HOLD-S3-05", "damaged"),
            "RET-LATE-D2": ("HOLD-S1-09", "damaged"),
            "RET-LATE-I1": ("HOLD-S2-06", "intact"),
        })

    def test_recalc_annotations_mark_original_orders_without_rewriting_proof(self):
        self.build_ledger()
        with storage.transaction(self.path, write=False) as conn:
            decision = inspection.choose_group(conn, {}, "viewer")
            # The original signed receipt still passes its digest integrity check.
            viewed = releases.inspect(conn, {"release": "REL-ACCEPT-07"}, "viewer")
            self.assertEqual(viewed["state"], "collected")
            self.assertEqual(viewed["proof"]["cup"], "CUP-ALPHA")
            self.assertEqual(viewed["proof"]["counter_receipt"], "CHECK-ACCEPT-07")
            annotations = {a["annotation_code"]: dict(a) for a in decision["recalc_annotations"]}
        order_mark = annotations["ANN-ORDER-01"]
        self.assertEqual(order_mark["target_kind"], "release")
        self.assertEqual(order_mark["target_ref"], "REL-ACCEPT-07")
        self.assertEqual(order_mark["original_top_cup"], "CUP-ALPHA")
        self.assertEqual(order_mark["recalc_top_cup"], "CUP-PALE-02")
        self.assertEqual(order_mark["changed"], 1)
        self.assertEqual(order_mark["original_snapshot"], "SNAP-ACCEPT-07")
        advice_mark = annotations["ANN-ADVICE-R3"]
        self.assertEqual(advice_mark["target_kind"], "advice")
        self.assertEqual(advice_mark["original_top_cup"], "CUP-ALPHA")
        self.assertEqual(advice_mark["recalc_snapshot"], "SNAP-RECALC-R7")
        self.assertEqual(advice_mark["recalc_top_cup"], "CUP-PALE-02")
        self.assertEqual(advice_mark["changed"], 1)

    def test_commands_are_available_and_viewer_cannot_intake_cracks(self):
        self.build_ledger()
        picked = self.call("inspect.pick", {"next_session": "S4-冬至茶会"}, "viewer")
        self.assertEqual(picked["winner"]["pair"], "TABLE-FRONT × GLAZE-PALE")
        ledger = self.call("inspect.ledger", {}, "viewer")
        self.assertEqual(ledger["summary"]["receipts"], 20)
        self.deny("inspect.crack", {"report": "X"}, "forbidden", role="viewer")
        with self.assertRaises(BusinessError):
            self.call("inspect.recalc", {"annotation": "X", "target_kind": "release",
                                         "target": "NOPE"}, "operator")
