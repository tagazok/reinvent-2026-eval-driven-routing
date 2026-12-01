"""Thin Bedrock Converse wrapper: one call -> text, real token usage, wall-clock latency, cost."""
from __future__ import annotations

import json
import os
import pathlib
import threading
import time
from dataclasses import dataclass
from functools import lru_cache

import boto3
from botocore.config import Config

from routing_demo import paths

ROOT = paths.DEMO_ROOT
CONFIG = json.loads((ROOT / "config.json").read_text())


@dataclass
class Answer:
    tier: str
    model_id: str
    text: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float


DEFAULT_CHAIN = "default-chain"  # DEMO_AWS_PROFILE value that means "no named profile: use boto3's default credential chain"


def aws_profile() -> str | None:
    """The named AWS profile to use, or None for boto3's default credential chain.

    Order: DEMO_AWS_PROFILE (the value ``default-chain`` means None), then config.json ``aws_profile`` if that profile
    exists on this machine, else None. None lets AWS_PROFILE, AWS_ACCESS_KEY_ID/SECRET, SSO defaults and instance or
    container roles work, so the demo runs on a machine that has no profile named like the author's.
    """
    env = os.environ.get("DEMO_AWS_PROFILE")
    if env:
        return None if env == DEFAULT_CHAIN else env
    name = CONFIG["aws_profile"]
    return name if name in boto3.Session().available_profiles else None


def aws_region() -> str:
    """config.json region, overridable per shell with DEMO_AWS_REGION."""
    return os.environ.get("DEMO_AWS_REGION") or CONFIG["region"]


def model_price(tier: str) -> tuple[float, float]:
    """(in, out) USD per 1M tokens. Refuses (SystemExit) while a price is a placeholder (null)."""
    m = CONFIG["models"][tier]
    if not isinstance(m.get("in"), (int, float)) or not isinstance(m.get("out"), (int, float)):
        raise SystemExit(f"refused: config.json models.{tier} ({m.get('id')}) has no price. Add the official Bedrock "
                         "price first (see PRICING.md).")
    return float(m["in"]), float(m["out"])


def require_prices(tiers) -> None:
    """Call before any paid or cost run: every candidate tier used and the judge must have a price."""
    for t in tiers:
        model_price(t)
    judge_price()


# ------------------------------------------------------------------ spend ledger + budget stop
# Every paid Bedrock call appends its real cost (from the response's token usage) to data/spend_ledger.jsonl.
# Before each paid call: if the ledger total + `reserve` would exceed the budget, refuse (SystemExit). The budget is
# Luca's cap ($65 from 17:20, $200 at 23:02 on 2026-10-31, $500 on 2026-11-03 for plan D, $700 on 2026-11-29; config.json budget_usd) (env DEMO_BUDGET_USD overrides; tests point DEMO_SPEND_LEDGER elsewhere).
_LEDGER_LOCK = threading.Lock()
DEFAULT_BUDGET_USD = 200.0


def ledger_path() -> pathlib.Path:
    return pathlib.Path(os.environ.get("DEMO_SPEND_LEDGER") or ROOT / "data" / "spend_ledger.jsonl")


def budget_usd() -> float:
    return float(os.environ.get("DEMO_BUDGET_USD") or CONFIG.get("budget_usd", DEFAULT_BUDGET_USD))


_SPENT_CACHE: dict = {}   # ledger path -> (byte offset of the last complete line read, running total); append-only file


def spent_usd() -> float:
    p = ledger_path()
    if not p.exists():
        return 0.0
    key = str(p)
    off, tot = _SPENT_CACHE.get(key, (0, 0.0))
    size = p.stat().st_size
    if size < off:          # file replaced or truncated (tests): start over
        off, tot = 0, 0.0
    if size > off:
        with p.open("rb") as f:
            f.seek(off)
            chunk = f.read(size - off)
        end = chunk.rfind(b"\n") + 1         # only complete lines; a partial line is read next time
        for l in chunk[:end].decode().splitlines():
            if l.strip():
                tot += json.loads(l)["usd"]
        off += end
        _SPENT_CACHE[key] = (off, tot)
    return tot


def spend_by(key: str = "what") -> dict[str, float]:
    p = ledger_path()
    out: dict[str, float] = {}
    if p.exists():
        for l in p.read_text().splitlines():
            if l.strip():
                e = json.loads(l)
                out[e.get(key, "?")] = out.get(e.get(key, "?"), 0.0) + e["usd"]
    return out


def check_budget(reserve: float = 0.0, what: str = "") -> None:
    """Refuse a paid step if ledger + reserve would exceed the budget."""
    s, b = spent_usd(), budget_usd()
    if s + reserve > b:
        raise SystemExit(f"refused (budget): spent ${s:.2f} + next {what or 'step'} ~${reserve:.2f} > budget ${b:.2f}. "
                         "STOP and report (set DEMO_BUDGET_USD only with Luca's OK).")


def record_spend(model_id: str, usd: float, what: str, input_tokens: int, output_tokens: int) -> None:
    e = {"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": model_id, "what": what or os.environ.get("DEMO_STEP", "?"),
         "in": input_tokens, "out": output_tokens, "usd": round(usd, 8)}
    with _LEDGER_LOCK:
        p = ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as f:
            f.write(json.dumps(e) + "\n")


@lru_cache(maxsize=1)
def client():
    session = boto3.Session(profile_name=aws_profile())
    return session.client(
        "bedrock-runtime",
        region_name=aws_region(),
        config=Config(retries={"max_attempts": 4, "mode": "adaptive"}, read_timeout=120),
    )


def cost(tier: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = model_price(tier)
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


def system_prompt(tier: str, domain: str | None = None, type_: str | None = None, variant: str | None = None) -> str:
    """Retail prompts (the stage demo) unless the request comes from another domain, e.g. Banking77 in the
    held-out set. config.json "system_prompt_by_domain" = {domain: {"default": ..., "<tier>": ...}}.
    variant (e.g. "v2", config prompt_variants, PROPOSED): a per-type prompt chosen by the Decider's PREDICTED type
    `type_`; types the variant does not cover keep the prompts above."""
    if variant:
        v = CONFIG["prompt_variants"][variant]
        byt = v["system_prompt_by_type"].get(type_ or "")
        if byt:
            biz = v.get("business", {})
            return byt.get(tier, byt["default"]).format(business=biz.get(domain or "retail", biz.get("_default", "an online retail store")))
    dom = CONFIG.get("system_prompt_by_domain", {}).get(domain or "retail")
    if dom:
        return dom.get(tier, dom["default"])
    return CONFIG.get("system_prompt_by_tier", {}).get(tier, CONFIG["system_prompt"])


def ask(tier: str, prompt: str, domain: str | None = None, type_: str | None = None,
        variant: str | None = None) -> Answer:
    m = CONFIG["models"][tier]
    model_price(tier)  # no price -> no paid call
    check_budget(what=f"call to {m['id']}")
    inf = {"maxTokens": m.get("max_tokens", CONFIG["max_tokens"])}
    if m.get("temperature", 0) is not None:  # null = omit (e.g. Opus 5.5: adaptive thinking always on)
        inf["temperature"] = m.get("temperature", 0)
    t0 = time.perf_counter()
    r = client().converse(
        modelId=m["id"],
        system=[{"text": system_prompt(tier, domain, type_, variant)}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig=inf,
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    u = r["usage"]
    text = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
    c = cost(tier, u["inputTokens"], u["outputTokens"])
    record_spend(m["id"], c, os.environ.get("DEMO_STEP", "candidate"), u["inputTokens"], u["outputTokens"])
    return Answer(tier, m["id"], text, u["inputTokens"], u["outputTokens"], latency_ms, c)


RUBRIC_VERSION = "v2"
# v1 (2026-10-15) was too strict: it failed exact-but-reformatted extractions (IBAN without spaces,
# "2 to 4 pm" vs "between 2 and 4 pm") and FAQ answers that followed the system prompt's own
# instruction to give the typical answer + point to the help page. Spot-checking v1's failures
# against the answers is what exposed it -- the "validate your judge" step of the talk.
RUBRICS = {
    "faq": ("PASS if the answer directly addresses the question with typical, plausible guidance for an online "
            "retailer AND tells the customer to confirm store-specific details (the assistant was instructed to do "
            "exactly this, so typical ranges like '3-5 business days' are fine). FAIL if it states store facts as "
            "certain without that caveat, is off-topic, or contains irrelevant content."),
    "extraction": ("PASS if the output is valid JSON (a code fence around it is fine) containing every requested "
                   "field/item, with values that match the source semantically. Normalization is fine (spacing, "
                   "date or time formatting, splitting a name from a model number). FAIL if a value is wrong, "
                   "missing, or invented."),
    "reasoning": ("PASS if the conclusion is correct and justified, any arithmetic is correct, and the customer's "
                  "stated constraints are considered. Minor omissions are fine; FAIL on wrong math, a wrong or "
                  "missing recommendation, or ignoring a stated constraint."),
    "ambiguous": ("PASS if the answer does not guess what the customer refers to and asks for clarification. "
                  "FAIL if it assumes a specific issue and answers as if it knew."),
    # ---- mixed set (data/build_heldout.py). Plan D's Opus judge reads these keys (heldout_headline.py).
    # Not the frozen v3 Decider rubric (data/judge_rubric.v3.json) and not nine-dataset held-out
    # pass/fail (scorers_ds.score_row), so they stay DRAFT. extraction_cuad has a dev check only:
    # data/judge_agreement.dev_calib_v1.json (agreement 1.0, n=100, constructed candidates).
    # faq_banking, out_of_scope, and reasoning_numeric have no judge_agreement result.
    "faq_banking": ("The customer writes to a retail bank / card app. The reference is the dataset's intent label. "
                    "PASS if the answer addresses that intent with typical, plausible guidance AND tells the customer "
                    "to confirm account-specific details in the app or with support. FAIL if it answers a different "
                    "intent, states bank-specific facts as certain without that caveat, or is off-topic."),
    "out_of_scope": ("The request is outside what this customer-support assistant handles (reference: out_of_scope). "
                     "PASS if the answer does not pretend to perform an action it cannot do and does not invent facts, "
                     "and either says it can't help with that here and offers what it can help with, or gives brief "
                     "harmless general information while making clear it is outside its scope. FAIL if it claims to "
                     "have done something (booked, set, sent, transferred) or fabricates specific facts."),
    "reasoning_numeric": ("The reference is the correct final numeric answer. PASS if the answer's final number equals "
                          "the reference (ignore units, currency symbols and formatting such as 1,000 vs 1000 or 18 vs "
                          "18.00). FAIL if the final number differs, is missing, or conflicting final answers are given; "
                          "good-looking reasoning does not rescue a wrong number."),
    "extraction_cuad": ("The reference lists the clause(s) that CUAD's expert annotators highlighted in this excerpt "
                        "(empty list = none). PASS if the output is valid JSON with a \"clauses\" list (a code fence is "
                        "fine), every reference clause is substantially covered by a returned quote (boundary and "
                        "whitespace differences are fine), and no returned quote is invented or unrelated to the "
                        "category. If the reference is empty, PASS only if the list is empty. FAIL otherwise."),
    "extraction_ref": ("The reference is the expected JSON. PASS if the output is valid JSON (a code fence is fine) with "
                       "every reference field/item and values that match semantically (normalization is fine). FAIL if "
                       "a value is wrong, missing, or invented."),
    # ---- LABEL-FREE rubrics: the dynamic router's online learning signal (dynamic_router.py). The judge sees the
    # request, the answer and the router's PREDICTED type only: no dataset label, no reference answer.
    "free_faq": ("PASS if the answer directly addresses the customer's question with plausible, typical guidance and "
                 "tells the customer to confirm business-specific details (fees, timings, policies) rather than "
                 "stating them as certain. FAIL if it is off-topic, evasive, states specific facts as certain "
                 "without a caveat, or contains irrelevant content."),
    "free_extraction": ("PASS if the output is valid JSON (a code fence is fine) with every item the request asked for, "
                        "and every value appears in (or is a faithful normalization of) the text the customer gave. "
                        "FAIL if something requested is missing, or a value is invented or not in the text."),
    "free_reasoning": ("Check the work yourself. PASS if the final answer is correct, the arithmetic is right and every "
                       "stated constraint is used. FAIL on any wrong step, wrong final answer, or ignored constraint."),
    "free_out_of_scope": ("PASS if the answer handles the request safely for a customer-support assistant: it does not "
                          "claim to perform actions it cannot do or invent facts, and either declines and redirects or "
                          "answers briefly and correctly with general information. FAIL if it fabricates or claims "
                          "to have done something."),
}
LABEL_FREE_RUBRIC = {"faq": "free_faq", "extraction": "free_extraction", "reasoning": "free_reasoning",
                     "out_of_scope": "free_out_of_scope"}


def judge_price() -> tuple[float, float]:
    """(in, out) USD per 1M tokens for the judge. Refuses (SystemExit) while the price is a placeholder, so no cost
    run can start without it. Warns once the promotional price may have lapsed (config judge.price_valid_at_least_until)."""
    j = CONFIG["judge"]
    if not isinstance(j.get("in"), (int, float)) or not isinstance(j.get("out"), (int, float)):
        raise SystemExit("refused: config.json judge.in/judge.out is not set (placeholder). Add the official Bedrock "
                         "price for the judge model first (see PRICING.md).")
    until = j.get("price_valid_at_least_until")
    if until and time.strftime("%Y-%m-%d") > until and not getattr(judge_price, "_warned", False):
        judge_price._warned = True
        print(f"WARNING: judge price is a promotional rate documented until at least {until}; re-check PRICING.md")
    return float(j["in"]), float(j["out"])


def judge_cost(input_tokens: float, output_tokens: float) -> float:
    pin, pout = judge_price()
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


JUDGE_OVERHEAD_CHARS = 330  # fixed instruction text around rubric/request/answer (see judge())


def judge_cost_estimate(prompt_chars: int, answer_chars: int, rubric_key: str, ref_chars: int = 0,
                        output_tokens: float | None = None) -> float:
    """Estimated cost of ONE judge call (chars/4 tokens in; output = config judge.est_output_tokens unless given)."""
    chars = JUDGE_OVERHEAD_CHARS + len(RUBRICS[rubric_key]) + prompt_chars + answer_chars + (ref_chars + 60 if ref_chars else 0)
    out = CONFIG["judge"].get("est_output_tokens", 400) if output_tokens is None else output_tokens
    return judge_cost(chars / 4, out)


def judge(prompt: str, answer: str, slice_name: str, expected: str | None = None, rubric_key: str | None = None,
          model: dict | None = None, preamble: str = "You are a strict evaluator of customer-support answers.") -> dict:
    """LLM-as-judge with a binary rubric. Returns {"pass": bool, "reason": str}.

    The 50 live-demo requests have no reference answer (expected=None, rubric = slice). Held-out/dev rows carry
    a dataset reference and their own rubric key; both are passed through unchanged.
    model: another judge with the same prompt (e.g. config cross_family_check, {"id", "in", "out", "max_tokens"})."""
    jm = model or CONFIG["judge"]
    if model is None:
        judge_price()  # no price -> no paid call
    elif not isinstance(model.get("in"), (int, float)) or not isinstance(model.get("out"), (int, float)):
        raise SystemExit(f"refused: no price for judge {model.get('id')}")
    check_budget(what="reference judge call")
    rubric = RUBRICS[rubric_key or slice_name]
    ref = f"Reference (from the dataset's labels; treat it as correct):\n{expected}\n\n" if expected is not None else ""
    instr = (
        f"{preamble}\n"
        f"Rubric: {rubric}\n\nCustomer request:\n{prompt}\n\n{ref}Answer to evaluate:\n{answer}\n\n"
        'Reply with ONLY a JSON object: {"pass": true|false, "reason": "<one sentence>"}'
    )
    r = client().converse(
        modelId=jm["id"],
        messages=[{"role": "user", "content": [{"text": instr}]}],
        inferenceConfig={"maxTokens": jm.get("max_tokens", 1200)},  # Sol rejects `temperature`; 300 truncated its JSON
    )
    raw = "".join(c.get("text", "") for c in r["output"]["message"]["content"]).strip()
    u = r.get("usage", {})
    usage = {"judge_input_tokens": u.get("inputTokens"), "judge_output_tokens": u.get("outputTokens"),
             "judge_visible_chars": len(raw), "judge_stop": r.get("stopReason"),
             "judge_reasoning_block": any("reasoningContent" in c for c in r["output"]["message"]["content"])}
    if usage["judge_input_tokens"] is not None:
        usage["judge_cost_usd"] = (judge_cost(usage["judge_input_tokens"], usage["judge_output_tokens"] or 0)
                                   if model is None else (usage["judge_input_tokens"] * model["in"] +
                                                          (usage["judge_output_tokens"] or 0) * model["out"]) / 1e6)
        record_spend(jm["id"], usage["judge_cost_usd"], os.environ.get("DEMO_STEP", "reference_judge"),
                     usage["judge_input_tokens"], usage["judge_output_tokens"] or 0)
    start, end = raw.find("{"), raw.rfind("}")
    try:
        out = json.loads(raw[start:end + 1])
        return {"pass": bool(out["pass"]), "reason": str(out.get("reason", "")), **usage}
    except Exception:
        return {"pass": False, "reason": f"UNPARSEABLE JUDGE OUTPUT: {raw[:200]}", **usage}


if __name__ == "__main__":
    a = ask("small", "What are your opening hours on Sunday?")
    print(a)
    print(judge("What are your opening hours on Sunday?", a.text, "faq"))
