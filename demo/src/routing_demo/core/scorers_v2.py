"""Local, $0 scorers for the datasets-v2 request types (data/build_datasets_v2.py). No model is called.

  exact_match_letter  long_doc_qa   last 'Final answer: X' (or last standalone A-D) == reference letter
  math_equiv          math_hard     normalized last \\boxed{} / 'Final answer:' == reference; a non-match can go to
                                    the judge with RUBRICS_V2['math_equiv'] (equivalent forms), reported separately
  unit_tests          code          the MBPP asserts run against the answer's code in a subprocess (timeout)
  chrf                translation   chrF++ (char 6-grams + word 2-grams, beta 2), reported next to the judge verdict
  rouge_l             summarization ROUGE-L F1 on lowercase word tokens, reported next to the judge verdict

    uv run python -m routing_demo.core.scorers_v2 selftest     # references score as correct against themselves
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter

# ------------------------------------------------------------------ letter / math
_FINAL = re.compile(r"final answer\s*[:\-]?\s*(.+)", re.I)


def final_line(text: str) -> str | None:
    m = list(_FINAL.finditer(text or ""))
    return m[-1].group(1).strip() if m else None


# Official ARC keys may be A-E or 1-5; we always score in A-E (1=A .. 5=E).
_CANON_CHOICE = {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}


def canon_choice(s: str | None) -> str | None:
    if not s:
        return None
    t = str(s).strip().upper()
    if t in "ABCDE":
        return t
    return _CANON_CHOICE.get(t)


def extract_choice(answer: str) -> str | None:
    """Letter (A-E) or digit (1-5) from 'Final answer:' if present, else the last one in the text."""
    f = final_line(answer)
    src = f if f else (answer or "")
    letters = re.findall(r"\b([A-E])\b", src, flags=re.I)
    digits = re.findall(r"\b([1-5])\b", src)
    if f:
        raw = letters[0] if letters else (digits[0] if digits else None)
    else:
        raw = letters[-1] if letters else (digits[-1] if digits else None)
    return canon_choice(raw)


def score_letter(answer: str, expected: str) -> bool:
    got, exp = extract_choice(answer), canon_choice(expected)
    return bool(got) and got == exp


def _strip_boxed(s: str) -> str:
    import data.build_datasets_v2 as b  # noqa: PLC0415 (same parser as the reference)
    inner = b.last_boxed(s)
    return inner if inner is not None else s


def norm_math(s: str) -> str:
    s = s.strip().strip("$").strip()
    s = re.sub(r"\\(left|right|!|,|;|:|displaystyle)", "", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("^\\circ", "").replace("^{\\circ}", "")
    s = re.sub(r"\\text\{\s*([^}]*)\}", r"\1", s)
    s = re.sub(r"\\mbox\{\s*([^}]*)\}", r"\1", s)
    s = s.replace("\\%", "").replace("%", "").replace(" ", "").rstrip(".")
    s = re.sub(r"^[a-zA-Z]=", "", s)                 # "x=5" -> "5"
    s = re.sub(r"\\frac(\d)(\d)", r"\\frac{\1}{\2}", s)
    s = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", s)      # 1,000 -> 1000
    if re.fullmatch(r"-?\d+\.0+", s):
        s = s.split(".")[0]
    return s


def score_math(answer: str, expected: str) -> bool:
    a = answer or ""
    cand = _strip_boxed(a) if "\\boxed" in a else (final_line(a) or "")
    return bool(cand) and norm_math(cand) == norm_math(expected)


# ------------------------------------------------------------------ code
def extract_code(answer: str) -> str:
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", answer or "", re.S)
    return max(blocks, key=len) if blocks else (answer or "")


def score_code(answer: str, tests: list[str], setup: str = "", timeout: float = 10.0) -> bool:
    """Runs model-written code. Do it in a throwaway container/VM, not on a laptop with credentials."""
    prog = "\n".join([setup or "", extract_code(answer), "", *tests, ""])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.py")
        with open(p, "w") as f:
            f.write(prog)
        try:
            r = subprocess.run([sys.executable, "-I", p], cwd=d, capture_output=True, timeout=timeout,
                               env={"PATH": "/usr/bin:/bin"})
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            return False


# ------------------------------------------------------------------ chrF++ / ROUGE-L
def _ngrams(seq, n):
    return Counter(tuple(seq[i:i + n]) for i in range(len(seq) - n + 1))


def chrf(hyp: str, ref: str, char_n: int = 6, word_n: int = 2, beta: float = 2.0) -> float:
    """chrF++ in [0, 100] (Popovic 2017): average char 1..6-gram and word 1..2-gram P/R, F-beta."""
    h_c, r_c = list(hyp.replace(" ", "")), list(ref.replace(" ", ""))
    h_w, r_w = hyp.split(), ref.split()
    ps, rs = [], []
    for seq_h, seq_r, N in ((h_c, r_c, char_n), (h_w, r_w, word_n)):
        for n in range(1, N + 1):
            hn, rn = _ngrams(seq_h, n), _ngrams(seq_r, n)
            m = sum((hn & rn).values())
            if sum(hn.values()) and sum(rn.values()):
                ps.append(m / sum(hn.values()))
                rs.append(m / sum(rn.values()))
    if not ps:
        return 0.0
    p, r = sum(ps) / len(ps), sum(rs) / len(rs)
    return 0.0 if p + r == 0 else 100 * (1 + beta ** 2) * p * r / (beta ** 2 * p + r)


def rouge_l(hyp: str, ref: str) -> float:
    a, b = re.findall(r"\w+", hyp.lower()), re.findall(r"\w+", ref.lower())
    if not a or not b:
        return 0.0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    lcs = prev[-1]
    if not lcs:
        return 0.0
    p, r = lcs / len(a), lcs / len(b)
    return 2 * p * r / (p + r)


def score_row(r: dict, answer: str) -> dict:
    """Local metric for one dev_v2 row. 'pass' is None where the PASS/FAIL comes from the judge."""
    m = r["metric"]
    if m == "exact_match_letter":
        return {"pass": score_letter(answer, r["expected"])}
    if m == "math_equiv":
        return {"pass": score_math(answer, r["expected"])}
    if m == "unit_tests":
        return {"pass": score_code(answer, r["tests"], r.get("test_setup_code", ""))}
    if m in ("judge+chrF", "judge+rougeL", "judge") and r.get("expected"):
        # judge decides PASS/FAIL; both reference metrics are kept for the pre-registered judge cross-check
        return {"pass": None, "chrf": round(chrf(answer, r["expected"]), 2),
                "rouge_l": round(rouge_l(answer, r["expected"]), 4)}
    return {"pass": None}


def selftest() -> None:
    from routing_demo.core import evalsets
    rows = evalsets.load("dev_v2")
    bad = []
    for r in rows:
        ans = {"exact_match_letter": f"Final answer: {r['expected']}", "math_equiv": f"\\boxed{{{r['expected']}}}",
               "unit_tests": f"```python\n{r['expected']}\n```"}.get(r["metric"], r["expected"])
        s = score_row(r, ans)
        ok = s["pass"] is True or (s["pass"] is None and (s.get("chrf", 100) > 99.9 and s.get("rouge_l", 1) > 0.999))
        if not ok:
            bad.append((r["id"], s))
    print(json.dumps({"rows": len(rows), "reference_not_scored_correct": bad}))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
