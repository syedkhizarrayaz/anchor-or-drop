"""Seeded template generator for synthetic operational-loss narratives.

Every random choice comes from one random.Random(seed) instance, so a seed
fully determines the data set. No language model is used anywhere in this
file: the answer key is exact because the generator writes the text and the
gold record from the same draws.

Seeds used in the study: 42, 7, 2026.
"""
import datetime as dt
import random
import re

from .normalise import MONTHS
from .scenarios import SCENARIOS
from .taxonomy import CURRENCIES, CURRENCY_SYMBOL, DEPARTMENTS, EVENT_TYPES

GENERATOR_VERSION = "1.0"

# Probabilities that a field is deliberately left out of the narrative.
P_NO_EVENT_DATE = 0.10
P_NO_DISCOVERY = 0.25
P_NO_LOSS = 0.10
P_RECOVERY = 0.45
P_NO_CAUSE = 0.10
P_NO_DEPT = 0.08
P_ABBREV = 0.30
P_OPENING = 0.50

OPENINGS = [
    "Incident summary from the unit.",
    "Reported by the operations manager.",
    "Entry made by the unit risk coordinator.",
    "Loss event report.",
    "Note for the operational risk team.",
]
EVENT_FULL = [
    "On {ed}, {what} in {dept}.",
    "{Dept} reported that on {ed} {what}.",
    "{What} in {dept} on {ed}.",
]
EVENT_DATE_ONLY = ["On {ed}, {what}.", "{What} on {ed}."]
EVENT_DEPT_ONLY = ["{What} in {dept}.", "{Dept} reported that {what}."]
EVENT_BARE = ["{What}."]
CAUSE_T = [
    "Root cause: {cause}.",
    "The investigation attributed the event to {cause}.",
    "Cause identified as {cause}.",
    "The review concluded that the event was due to {cause}.",
]
NO_CAUSE_T = [
    "The root cause is still under investigation.",
    "No cause has been established yet.",
]
DISCOVERY_T = [
    "The event was discovered on {dd} during {how}.",
    "It came to light on {dd}.",
    "Detected on {dd} by {who}.",
    "The problem was identified on {dd} through {how}.",
]
NO_DISCOVERY_T = ["The date of discovery was not recorded."]
HOW = ["a routine reconciliation", "an internal audit", "a customer complaint",
       "end-of-day checks", "a management review", "a regulator query"]
WHO = ["the unit manager", "internal audit", "the control team", "a customer", "the finance team"]
HOW_INTERNAL = [h for h in HOW if "customer" not in h]
WHO_INTERNAL = [w for w in WHO if "customer" not in w]
NOT_CUSTOMER_FACING = {"Employment Practices and Workplace Safety", "Damage to Physical Assets"}
LOSS_T = [
    "The gross loss was {amt}.",
    "Gross loss booked: {amt}.",
    "The bank wrote off {amt}.",
    "Total loss to the bank came to {amt}.",
    "Loss amount: {amt}.",
]
NO_LOSS_T = [
    "The loss amount is still being assessed.",
    "No loss figure has been booked so far.",
]
RECOVERY_T = [
    "{amt} was recovered from the insurer.",
    "Recovery to date: {amt}.",
    "Of this, {amt} has been recovered.",
    "An amount of {amt} was recovered through legal action.",
]
NO_RECOVERY_T = ["Nothing has been recovered so far."]
CLOSINGS = [
    "Controls in the unit are being reviewed.",
    "The matter has been reported to senior management.",
    "An action plan has been agreed with the business.",
    "Follow-up is with operational risk.",
]
LIMITS = [10_000, 25_000, 50_000, 100_000, 250_000, 500_000, 1_000_000]
DEDUCTIBLES = [5_000, 10_000, 25_000, 50_000]

# Abbreviations bank staff use in free text. Applied to template text only,
# never to gold spans.
ABBREV = {
    "transactions": "txns", "transaction": "txn", "accounts": "a/cs", "account": "a/c",
    "payments": "pmts", "payment": "pmt", "amount": "amt", "management": "mgmt",
    "customers": "custs", "customer": "cust", "investigation": "invstgn",
    "operational": "op", "reconciliation": "recon",
}
_ABBREV_RE = re.compile(r"\b(" + "|".join(sorted(ABBREV, key=len, reverse=True)) + r")\b")


def _cap(s):
    return s[0].upper() + s[1:]


def _sig(v, digits):
    """Round a positive number to the given significant digits (as int)."""
    if v <= 0:
        return 0
    from math import floor, log10
    p = digits - 1 - floor(log10(v))
    return int(round(v, p))


def fmt_date(d, style):
    if style == "iso":
        return d.isoformat()
    if style == "dmy_long":
        return "%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)
    if style == "mdy_long":
        return "%s %d, %d" % (MONTHS[d.month - 1], d.day, d.year)
    if style == "d_mon_y":
        return "%02d-%s-%d" % (d.day, MONTHS[d.month - 1][:3], d.year)
    if style == "dmy_slash":
        # only used when the day is above 12, so day/month cannot be confused
        return "%02d/%02d/%d" % (d.day, d.month, d.year)
    raise ValueError(style)


def _pick_date_style(rng, d):
    styles = ["iso", "dmy_long", "mdy_long", "d_mon_y"]
    if d.day > 12:
        styles.append("dmy_slash")
    return rng.choice(styles)


def fmt_amount(v, cur, rng):
    styles = ["code_pre", "code_pre", "code_post", "symbol", "plain"]
    if v % 1000 == 0 and v < 1_000_000:
        styles.append("k")
    if v % 10_000 == 0 and v >= 1_000_000:
        styles.append("million")
    style = rng.choice(styles)
    if style == "symbol" and cur not in CURRENCY_SYMBOL:
        style = "code_pre"
    if style == "code_pre":
        return "%s %s" % (cur, format(v, ","))
    if style == "code_post":
        return "%s %s" % (format(v, ","), cur)
    if style == "symbol":
        return "%s%s" % (CURRENCY_SYMBOL[cur], format(v, ","))
    if style == "plain":
        return "%s %d" % (cur, v)
    if style == "k":
        return "%s %dk" % (cur, v // 1000)
    if style == "million":
        num = ("%.2f" % (v / 1_000_000)).rstrip("0").rstrip(".")
        return "%s %s %s" % (cur, num, rng.choice(["million", "mn"]))
    raise ValueError(style)


def _abbrev(template, rng):
    def sub(m):
        return ABBREV[m.group(1)] if rng.random() < 0.6 else m.group(1)
    return _ABBREV_RE.sub(sub, template)


def _draw_loss(rng):
    v = 10 ** rng.uniform(3.3, 6.7)
    mode = rng.random()
    if mode < 0.5:
        return _sig(v, 2)
    if mode < 0.8:
        return _sig(v, 3)
    return int(round(v))


def make_record(rng, index, seed, event_type):
    scen = rng.choice([s for s in SCENARIOS if s.event_type == event_type])
    line = rng.choice(scen.lines)
    dept = rng.choice(DEPARTMENTS[line])
    what = rng.choice(scen.what)
    cause = rng.choice(scen.causes)
    cur = rng.choice(CURRENCIES)
    use_abbrev = rng.random() < P_ABBREV
    # staff and property events do not involve customer accounts or complaints
    customer_facing = event_type not in NOT_CUSTOMER_FACING

    def tpl(options):
        t = rng.choice(options)
        return _abbrev(t, rng) if use_abbrev else t

    if use_abbrev:
        what = _abbrev(what, rng)

    has_event_date = rng.random() >= P_NO_EVENT_DATE
    has_discovery = rng.random() >= P_NO_DISCOVERY
    has_loss = rng.random() >= P_NO_LOSS
    has_recovery = has_loss and rng.random() < P_RECOVERY
    has_cause = rng.random() >= P_NO_CAUSE
    has_dept = rng.random() >= P_NO_DEPT

    event_d = dt.date(2023, 1, 1) + dt.timedelta(days=rng.randrange(0, 1000))
    disc_d = event_d + dt.timedelta(days=rng.randint(0, 45))
    report_d = disc_d + dt.timedelta(days=rng.randint(1, 9))
    audit_d = event_d - dt.timedelta(days=rng.randint(60, 400))
    meet_d = report_d + dt.timedelta(days=rng.randint(5, 40))

    loss = _draw_loss(rng)
    recovery = _sig(loss * rng.uniform(0.05, 0.9), 2)
    if recovery >= loss or recovery <= 0:
        recovery = max(1, loss // 2)

    gold = {"event_date": None, "discovery_date": None, "gross_loss_amount": None,
            "currency": None, "recovery_amount": None, "business_line": None,
            "cause": None, "event_type": event_type}
    spans = {}
    mention_amounts, mention_dates = [], []

    # ---- event sentence
    ed_txt = fmt_date(event_d, _pick_date_style(rng, event_d))
    if has_event_date and has_dept:
        t = tpl(EVENT_FULL)
    elif has_event_date:
        t = tpl(EVENT_DATE_ONLY)
    elif has_dept:
        t = tpl(EVENT_DEPT_ONLY)
    else:
        t = tpl(EVENT_BARE)
    event_sentence = t.format(ed=ed_txt, what=what, What=_cap(what), dept=dept, Dept=_cap(dept))
    if has_event_date:
        gold["event_date"] = event_d.isoformat()
        spans["event_date"] = ed_txt
        mention_dates.append(event_d.isoformat())
    if has_dept:
        gold["business_line"] = line
        spans["business_line"] = _cap(dept) if "{Dept}" in t else dept

    blocks = []

    # ---- cause
    if has_cause:
        blocks.append(tpl(CAUSE_T).format(cause=cause))
        gold["cause"] = cause
        spans["cause"] = cause
    else:
        blocks.append(tpl(NO_CAUSE_T))

    # ---- discovery
    if has_discovery:
        dd_txt = fmt_date(disc_d, _pick_date_style(rng, disc_d))
        how = rng.choice(HOW if customer_facing else HOW_INTERNAL)
        who = rng.choice(WHO if customer_facing else WHO_INTERNAL)
        blocks.append(tpl(DISCOVERY_T).format(dd=dd_txt, how=how, who=who))
        gold["discovery_date"] = disc_d.isoformat()
        spans["discovery_date"] = dd_txt
        mention_dates.append(disc_d.isoformat())
    elif rng.random() < 0.3:
        blocks.append(tpl(NO_DISCOVERY_T))

    # ---- loss (+ recovery, kept together so "Of this" reads correctly)
    if has_loss:
        loss_txt = fmt_amount(loss, cur, rng)
        loss_block = tpl(LOSS_T).format(amt=loss_txt)
        gold["gross_loss_amount"] = float(loss)
        gold["currency"] = cur
        spans["gross_loss_amount"] = loss_txt
        mention_amounts.append(float(loss))
        if has_recovery:
            rec_txt = fmt_amount(recovery, cur, rng)
            loss_block += " " + tpl(RECOVERY_T).format(amt=rec_txt)
            gold["recovery_amount"] = float(recovery)
            spans["recovery_amount"] = rec_txt
            mention_amounts.append(float(recovery))
        elif rng.random() < 0.3:
            loss_block += " " + tpl(NO_RECOVERY_T)
        blocks.append(loss_block)
    else:
        blocks.append(tpl(NO_LOSS_T))

    # ---- distractors: figures and dates that are not the answer
    taken = {loss, recovery}

    def fresh(v):
        while v in taken:
            v += 1000
        taken.add(v)
        return v

    def d_report():
        mention_dates.append(report_d.isoformat())
        return tpl(["The incident was logged in the loss register on {d}."]).format(
            d=fmt_date(report_d, _pick_date_style(rng, report_d)))

    def d_exposure():
        v = fresh(_sig(loss * rng.uniform(1.5, 4.0), 2))
        mention_amounts.append(float(v))
        return tpl(["Potential exposure was first estimated at {a}."]).format(a=fmt_amount(v, cur, rng))

    def d_limit():
        v = fresh(rng.choice(LIMITS))
        mention_amounts.append(float(v))
        return tpl(["The approved limit for the unit is {a}."]).format(a=fmt_amount(v, cur, rng))

    def d_prior():
        v = fresh(_sig(10 ** rng.uniform(3.3, 6.5), 2))
        mention_amounts.append(float(v))
        return tpl(["A similar case in {y} cost {a}."]).format(y=event_d.year - rng.randint(1, 3), a=fmt_amount(v, cur, rng))

    def d_ticket():
        return tpl(["Ticket INC-{n} was raised with the service desk."]).format(n=rng.randint(10000, 99999))

    def d_customers():
        return tpl(["{n} customer accounts were affected."]).format(n=rng.randint(2, 480))

    def d_audit():
        mention_dates.append(audit_d.isoformat())
        return tpl(["The last audit of the unit was completed on {d}."]).format(
            d=fmt_date(audit_d, _pick_date_style(rng, audit_d)))

    def d_meeting():
        mention_dates.append(meet_d.isoformat())
        return tpl(["The next review meeting is set for {d}."]).format(
            d=fmt_date(meet_d, _pick_date_style(rng, meet_d)))

    def d_deductible():
        v = fresh(rng.choice(DEDUCTIBLES))
        mention_amounts.append(float(v))
        return tpl(["The insurance deductible under the policy is {a}."]).format(a=fmt_amount(v, cur, rng))

    makers = [d_report, d_exposure, d_limit, d_prior, d_ticket, d_customers, d_audit, d_meeting, d_deductible]
    if not customer_facing:
        makers.remove(d_customers)
    k = rng.choices([0, 1, 2, 3], weights=[0.15, 0.35, 0.35, 0.15])[0]
    chosen = rng.sample(makers, k)
    distractor_names = [f.__name__[2:] for f in chosen]
    for f in chosen:
        blocks.append(f())

    rng.shuffle(blocks)
    parts = []
    if rng.random() < P_OPENING:
        parts.append(rng.choice(OPENINGS))
    parts.append(event_sentence)
    parts.extend(blocks)
    if rng.random() < 0.6:
        parts.append(tpl(CLOSINGS))
    text = " ".join(parts)

    return {
        "id": "s%d-%04d" % (seed, index),
        "seed": seed,
        "scenario": scen.sid,
        "split": "test" if scen.holdout else "train",
        "text": text,
        "gold": gold,
        "gold_spans": spans,
        "mentions": {"amounts": sorted(set(mention_amounts)), "dates": sorted(set(mention_dates))},
        "distractors": distractor_names,
        "abbreviated": use_abbrev,
    }


def generate(seed, n):
    """Generate n narratives for one seed, balanced over the seven event types."""
    rng = random.Random(seed)
    return [make_record(rng, i, seed, EVENT_TYPES[i % len(EVENT_TYPES)]) for i in range(n)]


def eval_subset(records, n_per_type, seed):
    """Stratified sample of held-out narratives for the language-model runs.
    Uses its own generator so it does not disturb the data stream. The sample
    for a smaller n_per_type is a subset of the sample for a larger one."""
    rng = random.Random(seed * 1000 + 17)
    out = []
    for et in EVENT_TYPES:
        pool = [r for r in records if r["split"] == "test" and r["gold"]["event_type"] == et]
        rng.shuffle(pool)
        out.extend(pool[:n_per_type])
    return sorted(out, key=lambda r: r["id"])
