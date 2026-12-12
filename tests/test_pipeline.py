"""Checks that the data and the scorer behave as the report says they do.

    python -m unittest discover -s tests -v
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aod import config
from aod.anchor import gate, quote_in_source
from aod.evaluate import aggregate, process
from aod.generator import eval_subset, generate
from aod.normalise import (amounts_equal, dates_in_text, numbers_in_text, parse_amount,
                           parse_date, token_f1)
from aod.parse import parse_output
from aod.scenarios import SCENARIOS
from aod.taxonomy import EVENT_TYPES, EXTRACT_FIELDS


def oracle_reply(rec, anchor):
    """A perfect answer built from the gold record."""
    obj = {}
    for f in EXTRACT_FIELDS:
        v = rec["gold"][f]
        if anchor:
            obj[f] = {"value": v, "quote": rec["gold_spans"].get(f) if v is not None else None}
        else:
            obj[f] = v
    if anchor and rec["gold"]["currency"] is not None:
        obj["currency"]["quote"] = rec["gold_spans"]["gross_loss_amount"]
    obj["event_type"] = rec["gold"]["event_type"]
    return json.dumps(obj)


class TestGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {s: generate(s, config.N_PER_SEED) for s in config.SEEDS}

    def test_same_seed_same_data(self):
        for s in config.SEEDS:
            self.assertEqual(json.dumps(self.data[s], sort_keys=True),
                             json.dumps(generate(s, config.N_PER_SEED), sort_keys=True))

    def test_different_seeds_differ(self):
        texts = [tuple(r["text"] for r in self.data[s]) for s in config.SEEDS]
        self.assertEqual(len(set(texts)), len(config.SEEDS))

    def test_size_and_balance(self):
        self.assertGreaterEqual(sum(len(v) for v in self.data.values()), 1500)
        for rows in self.data.values():
            counts = [sum(r["gold"]["event_type"] == et for r in rows) for et in EVENT_TYPES]
            self.assertLessEqual(max(counts) - min(counts), 1)
            lines = {r["gold"]["business_line"] for r in rows if r["gold"]["business_line"]}
            self.assertEqual(len(lines), 8)

    def test_six_scenarios_per_type_two_held_out(self):
        for et in EVENT_TYPES:
            sc = [s for s in SCENARIOS if s.event_type == et]
            self.assertEqual(len(sc), 6)
            self.assertEqual(sum(s.holdout for s in sc), 2)

    def test_gold_spans_are_verbatim(self):
        for rows in self.data.values():
            for r in rows:
                for f, span in r["gold_spans"].items():
                    self.assertIn(span, r["text"], (r["id"], f))
                    self.assertIsNotNone(r["gold"][f])

    def test_every_mention_is_found_by_the_generic_reader(self):
        for rows in self.data.values():
            for r in rows:
                nums, dates = numbers_in_text(r["text"]), dates_in_text(r["text"])
                for a in r["mentions"]["amounts"]:
                    self.assertTrue(any(amounts_equal(a, n) for n in nums), (r["id"], a, r["text"]))
                for d in r["mentions"]["dates"]:
                    self.assertIn(d, dates, (r["id"], d, r["text"]))

    def test_gold_dates_and_amounts_are_not_reused_by_distractors(self):
        for rows in self.data.values():
            for r in rows:
                g = r["gold"]
                if g["gross_loss_amount"] is not None and g["recovery_amount"] is not None:
                    self.assertNotEqual(g["gross_loss_amount"], g["recovery_amount"])
                self.assertEqual(len(r["mentions"]["amounts"]), len(set(r["mentions"]["amounts"])))

    def test_eval_subset_is_heldout_and_stratified(self):
        for s, rows in self.data.items():
            sub = eval_subset(rows, config.EVAL_PER_TYPE, s)
            self.assertEqual(len(sub), config.EVAL_PER_TYPE * len(EVENT_TYPES))
            self.assertTrue(all(r["split"] == "test" for r in sub))
            self.assertEqual([r["id"] for r in sub],
                             [r["id"] for r in eval_subset(rows, config.EVAL_PER_TYPE, s)])


class TestScoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = generate(42, 210)

    def test_oracle_scores_perfectly_with_and_without_the_rule(self):
        for anchor in (False, True):
            res = [process(r, oracle_reply(r, anchor), anchor, anchor) for r in self.rows]
            m = aggregate(res)
            self.assertEqual(m["precision"], 1.0)
            self.assertEqual(m["recall"], 1.0)
            self.assertEqual(m["hallucination_rate"], 0.0)
            self.assertEqual(m["false_fill_rate"], 0.0)
            self.assertEqual(m["event_type_macro_f1"], 1.0)
            self.assertEqual(m["schema_failure_rate"], 0.0)
            if anchor:
                self.assertEqual(m["drop_rate"], 0.0)

    def test_invented_figure_is_counted_and_paraphrase_is_dropped(self):
        r = next(x for x in self.rows if x["gold"]["gross_loss_amount"] is not None)
        obj = json.loads(oracle_reply(r, True))
        obj["gross_loss_amount"] = {"value": 987654321, "quote": "about nine hundred million"}
        off = aggregate([process(r, json.dumps(obj), True, False)])
        on = aggregate([process(r, json.dumps(obj), True, True)])
        self.assertEqual(off["hallucinated_values"], 1)
        self.assertEqual(on["hallucinated_values"], 0)
        self.assertEqual(on["dropped"], 1)
        self.assertEqual(on["dropped_not_verbatim"], 1)

    def test_value_for_unstated_field_is_a_false_fill(self):
        r = next(x for x in self.rows if x["gold"]["recovery_amount"] is None
                 and x["gold"]["gross_loss_amount"] is not None)
        obj = json.loads(oracle_reply(r, False))
        obj["recovery_amount"] = 1234
        m = aggregate([process(r, json.dumps(obj), False, False)])
        self.assertEqual(m["false_fills"], 1)
        self.assertLess(m["precision"], 1.0)

    def test_zero_recovery_counts_as_no_value(self):
        r = next(x for x in self.rows if x["gold"]["recovery_amount"] is None)
        obj = json.loads(oracle_reply(r, False))
        obj["recovery_amount"] = 0
        self.assertEqual(aggregate([process(r, json.dumps(obj), False, False)])["false_fills"], 0)

    def test_unparseable_reply_is_a_schema_failure(self):
        m = aggregate([process(self.rows[0], "I could not find the loss amount.", False, False)])
        self.assertEqual(m["schema_failure_rate"], 1.0)
        self.assertEqual(m["emitted"], 0)
        self.assertEqual(m["event_type_accuracy"], 0.0)

    def test_fenced_json_is_read(self):
        txt = "```json\n" + oracle_reply(self.rows[0], False) + "\n```"
        self.assertTrue(parse_output(txt, False)["schema_ok"])


class TestGateAndNormalisers(unittest.TestCase):
    SRC = "On 14 March 2025, a payment was keyed twice in Payments Operations. Gross loss booked: USD 125,000."

    def test_strict_gate(self):
        self.assertTrue(quote_in_source("gross loss  BOOKED: usd 125,000", self.SRC))
        self.assertFalse(quote_in_source("the loss was USD 125,000", self.SRC))
        self.assertFalse(quote_in_source('"USD 125,000"', self.SRC))
        self.assertTrue(quote_in_source('"USD 125,000".', self.SRC, mode="lenient"))
        self.assertFalse(quote_in_source("", self.SRC))
        self.assertFalse(quote_in_source(None, self.SRC))

    def test_gate_reasons(self):
        kept, dec = gate({"a": 1, "b": 2, "c": None, "d": 4},
                         {"a": "USD 125,000", "b": None, "c": None, "d": "one hundred thousand"},
                         self.SRC, ["a", "b", "c", "d"])
        self.assertEqual(kept, {"a": 1, "b": None, "c": None, "d": None})
        self.assertEqual([dec[k]["reason"] for k in "abcd"], ["kept", "no_quote", "", "not_verbatim"])

    def test_amounts(self):
        cases = {"USD 125,000": 125000, "$1,250,000.50": 1250000.5, "125k": 125000, "PKR 3.4 mn": 3400000,
                 "EUR 2 million": 2000000, 98000: 98000, "98000.0": 98000, "1.2bn": 1.2e9}
        for raw, want in cases.items():
            self.assertTrue(amounts_equal(parse_amount(raw), float(want)), raw)
        self.assertIsNone(parse_amount("unknown"))
        self.assertIsNone(parse_amount(None))

    def test_dates(self):
        for raw in ["2025-03-14", "14 March 2025", "March 14, 2025", "14-Mar-2025", "14/03/2025", "14th March 2025"]:
            self.assertEqual(parse_date(raw), "2025-03-14", raw)
        self.assertIsNone(parse_date("March 2025"))
        self.assertIsNone(parse_date("2025-13-45"))

    def test_token_f1(self):
        self.assertEqual(token_f1("a manual keying error by the operator", "manual keying error by operator"), 1.0)
        self.assertEqual(token_f1("flood", "fire"), 0.0)


if __name__ == "__main__":
    unittest.main()
