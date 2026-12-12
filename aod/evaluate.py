"""Scoring: field-level precision/recall/F1, hallucination rate, drop rate,
event-type macro-F1 and schema failures.

Definitions (also given in the README):
  emitted        the pipeline output a value for the field (after the gate, if on)
  correct        emitted, the gold record has the field, and the values match
  precision      correct / emitted
  recall         correct / fields present in the gold record
  hallucination  for dates and amounts: an emitted value that is not written
                 anywhere in the narrative (an invented figure)
  false fill     a value emitted for a field the narrative does not state
  drop rate      values removed by anchor-or-drop / values the model proposed
"""
from collections import defaultdict

from .anchor import gate
from .normalise import (amounts_equal, dates_in_text, is_null, norm_currency, norm_label,
                        numbers_in_text, parse_amount, parse_date, text_in_source, token_f1)
from .parse import parse_output
from .taxonomy import (BUSINESS_LINES, EVENT_CODES, EVENT_TYPES, EXTRACT_FIELDS,
                       NUMERIC_DATE_FIELDS)

CAUSE_F1_THRESHOLD = 0.6


def _normalise_field(field, raw):
    if is_null(raw):
        return None
    if field in ("event_date", "discovery_date"):
        return parse_date(raw)
    if field in ("gross_loss_amount", "recovery_amount"):
        return parse_amount(raw)
    if field == "currency":
        return norm_currency(raw)
    if field == "business_line":
        return norm_label(raw, BUSINESS_LINES)
    return str(raw).strip()


def _emitted(field, raw):
    if is_null(raw):
        return False
    if field == "recovery_amount":
        v = parse_amount(raw)
        if v is not None and v == 0:
            return False  # "0 recovered" means no recovery, same as null
    return True


def _match(field, pred, gold):
    if pred is None or gold is None:
        return False
    if field in ("gross_loss_amount", "recovery_amount"):
        return amounts_equal(pred, gold)
    if field == "cause":
        return token_f1(pred, gold) >= CAUSE_F1_THRESHOLD
    return pred == gold


def _supported(field, pred, raw, text):
    """Is an emitted date/amount written somewhere in the narrative?"""
    if pred is None:
        return False
    if field in ("event_date", "discovery_date"):
        return pred in dates_in_text(text)
    return any(amounts_equal(pred, n) for n in numbers_in_text(text))


def process(record, raw_text, anchor_prompt, apply_gate, gate_mode="strict"):
    """Parse one reply, apply the rule if asked, and score it against gold."""
    text, gold = record["text"], record["gold"]
    parsed = parse_output(raw_text, anchor_prompt)
    values, decisions = parsed["values"], None
    if anchor_prompt:
        kept, decisions = gate(values, parsed["quotes"], text, EXTRACT_FIELDS, gate_mode)
        if apply_gate:
            values = kept
    fields = {}
    for f in EXTRACT_FIELDS:
        raw = values.get(f)
        g = gold.get(f)
        # the currency belongs to the loss amount: not scored when no loss is stated
        scored = not (f == "currency" and gold.get("gross_loss_amount") is None)
        emitted = _emitted(f, raw)
        pred = _normalise_field(f, raw) if emitted else None
        correct = emitted and g is not None and _match(f, pred, g)
        row = {
            "scored": scored, "gold_has": g is not None, "emitted": emitted, "correct": bool(correct),
            "false_fill": emitted and g is None,
        }
        if f in NUMERIC_DATE_FIELDS:
            row["unsupported"] = emitted and not _supported(f, pred, raw, text)
        if f == "cause" and emitted:
            row["verbatim"] = text_in_source(raw, text)
            row["exact"] = g is not None and token_f1(pred, g) == 1.0
        if decisions is not None:
            d = decisions[f]
            row["proposed"] = d["proposed"]
            row["gate_kept"] = d["kept"]
            row["gate_reason"] = d["reason"]
            row["lenient_ok"] = d["lenient_ok"]
            if d["proposed"]:
                pv = _normalise_field(f, parsed["values"].get(f))
                row["proposed_correct"] = g is not None and _match(f, pv, g)
                q = parsed["quotes"].get(f)
                row["quote_words"] = len(q.split()) if isinstance(q, str) else 0
                if f in NUMERIC_DATE_FIELDS and d["kept"]:
                    # a verbatim quote that does not contain the value it is meant to support
                    row["value_not_in_quote"] = not _supported(f, pv, None, q)
        fields[f] = row
    et_pred = norm_label(parsed["event_type"], EVENT_TYPES, EVENT_CODES)
    return {
        "parsed": parsed["parsed"], "schema_ok": parsed["schema_ok"], "issues": parsed["issues"],
        "fields": fields, "event_type_pred": et_pred, "event_type_gold": gold["event_type"],
        "values": {f: values.get(f) for f in EXTRACT_FIELDS},
        "quotes": parsed["quotes"] if anchor_prompt else None,
    }


def _prf(tp, emitted, gold_has):
    p = tp / emitted if emitted else 0.0
    r = tp / gold_has if gold_has else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return p, r, f


def macro_f1(golds, preds, labels):
    f1s = []
    for lab in labels:
        tp = sum(1 for g, p in zip(golds, preds) if g == lab and p == lab)
        fp = sum(1 for g, p in zip(golds, preds) if g != lab and p == lab)
        fn = sum(1 for g, p in zip(golds, preds) if g == lab and p != lab)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if (prec + rec) else 0.0)
    return sum(f1s) / len(f1s)


def aggregate(results):
    """Aggregate a list of process() outputs into one metrics dict."""
    n = len(results)
    c = defaultdict(lambda: defaultdict(int))
    for res in results:
        for f, row in res["fields"].items():
            if not row["scored"]:
                continue
            c[f]["gold_has"] += row["gold_has"]
            c[f]["gold_null"] += not row["gold_has"]
            c[f]["emitted"] += row["emitted"]
            c[f]["correct"] += row["correct"]
            c[f]["false_fill"] += row["false_fill"]
            if "unsupported" in row:
                c[f]["unsupported"] += row["unsupported"]
            if "proposed" in row:
                c[f]["proposed"] += row["proposed"]
                c[f]["dropped"] += row["proposed"] and not row["gate_kept"]
                c[f]["dropped_no_quote"] += row["gate_reason"] == "no_quote"
                c[f]["dropped_not_verbatim"] += row["gate_reason"] == "not_verbatim"
                c[f]["dropped_lenient_ok"] += (row["proposed"] and not row["gate_kept"] and row["lenient_ok"])
                c[f]["dropped_correct"] += (row["proposed"] and not row["gate_kept"]
                                            and row.get("proposed_correct", False))
                c[f]["kept"] += row["gate_kept"]
                c[f]["quote_words"] += row.get("quote_words", 0)
                c[f]["kept_numeric_date"] += "value_not_in_quote" in row
                c[f]["value_not_in_quote"] += row.get("value_not_in_quote", False)
                c[f]["value_not_in_quote_correct"] += (row.get("value_not_in_quote", False)
                                                       and row.get("proposed_correct", False))
    per_field = {}
    tot = defaultdict(int)
    for f in EXTRACT_FIELDS:
        k = c[f]
        p, r, f1 = _prf(k["correct"], k["emitted"], k["gold_has"])
        per_field[f] = {"precision": p, "recall": r, "f1": f1, **{a: int(b) for a, b in k.items()}}
        for a, b in k.items():
            tot[a] += b
    p, r, f1 = _prf(tot["correct"], tot["emitted"], tot["gold_has"])
    nd_emitted = sum(c[f]["emitted"] for f in NUMERIC_DATE_FIELDS)
    nd_unsupported = sum(c[f]["unsupported"] for f in NUMERIC_DATE_FIELDS)
    golds = [x["event_type_gold"] for x in results]
    preds = [x["event_type_pred"] or "INVALID" for x in results]
    out = {
        "n": n,
        "precision": p, "recall": r, "f1": f1,
        "emitted": int(tot["emitted"]), "correct": int(tot["correct"]), "gold_has": int(tot["gold_has"]),
        "hallucination_rate": nd_unsupported / nd_emitted if nd_emitted else 0.0,
        "hallucinated_values": int(nd_unsupported), "numeric_date_emitted": int(nd_emitted),
        "false_fill_rate": tot["false_fill"] / tot["gold_null"] if tot["gold_null"] else 0.0,
        "false_fills": int(tot["false_fill"]), "gold_null_slots": int(tot["gold_null"]),
        "event_type_accuracy": sum(g == q for g, q in zip(golds, preds)) / n if n else 0.0,
        # macro average over the event types that occur in the gold labels of this set
        # (all seven in the synthetic data; fewer in the real subset)
        "event_type_macro_f1": macro_f1(golds, preds, [t for t in EVENT_TYPES if t in golds]) if n else 0.0,
        "event_type_support": {t: golds.count(t) for t in EVENT_TYPES if t in golds},
        "schema_failure_rate": sum(not x["schema_ok"] for x in results) / n if n else 0.0,
        "unparsed_rate": sum(not x["parsed"] for x in results) / n if n else 0.0,
        "per_field": per_field,
    }
    if tot["proposed"]:
        out.update({
            "proposed": int(tot["proposed"]), "dropped": int(tot["dropped"]),
            "drop_rate": tot["dropped"] / tot["proposed"],
            "dropped_no_quote": int(tot["dropped_no_quote"]),
            "dropped_not_verbatim": int(tot["dropped_not_verbatim"]),
            "dropped_lenient_ok": int(tot["dropped_lenient_ok"]),
            "dropped_correct": int(tot["dropped_correct"]),
            "dropped_correct_share": tot["dropped_correct"] / tot["dropped"] if tot["dropped"] else 0.0,
            "mean_quote_words": tot["quote_words"] / tot["proposed"],
            "kept_value_not_in_quote": int(tot["value_not_in_quote"]),
            "kept_value_not_in_quote_correct": int(tot["value_not_in_quote_correct"]),
            "kept_value_not_in_quote_rate": (tot["value_not_in_quote"] / tot["kept_numeric_date"]
                                             if tot["kept_numeric_date"] else 0.0),
        })
    return out
