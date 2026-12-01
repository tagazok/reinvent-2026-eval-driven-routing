"""Local, $0 scorers for the SQuAD 2.0, IFEval and BigCodeBench sets (data/build_{squad,ifeval,bigcodebench}.py).
No model is called.

  squad_v2_f1>=0.8        SQuAD 2.0   official EM / F1 (SQuAD v2.0 evaluate script: normalize_answer, max over gold
                                      answers, unanswerable gold = [""]); PASS = per-item F1 >= 0.8
  ifeval_prompt_strict    IFEval      official Google checker (vendor/instruction_following_eval, verbatim);
                                      PASS = prompt-level strict (every instruction followed, strict)
  bcb_unit_tests_pass@1   BigCodeBench the task's official unittest TestCases run against the answer's code in a
                                      no-network bubblewrap sandbox; PASS = all tests pass within the time limit

    uv run --group ifeval python -m routing_demo.core.scorers_ds selftest            # gold / reference answers score as correct
    uv run python -m routing_demo.core.scorers_ds bcb-gold --set dev_bcb [--python P]  # canonical solutions in the sandbox ($0)
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import string
import subprocess
import sys
import tempfile
import zipfile

from routing_demo import paths

VENDOR = paths.VENDOR_DIR
CACHE = paths.DATA_DIR / ".cache"

_FINAL = re.compile(r"final answer\s*[:\-]?\s*(.+)", re.I)


def final_line(text: str) -> str | None:
    m = list(_FINAL.finditer(text or ""))
    return m[-1].group(1).strip() if m else None


# ------------------------------------------------------------------ SQuAD 2.0 (official EM / F1)
SQUAD_PASS_F1 = 0.8
NO_ANSWER_STRINGS = {"unanswerable", "no answer", "none", "n a", "not answerable", "cannot be answered", ""}


def normalize_answer(s: str) -> str:
    """SQuAD v2.0 official: lower, remove punctuation, articles and extra whitespace."""
    def remove_articles(text):
        return re.sub(r"\b(a|an|the)\b", " ", text, flags=re.UNICODE)

    def white_space_fix(text):
        return " ".join(text.split())

    def remove_punc(text):
        exclude = set(string.punctuation)
        return "".join(ch for ch in text if ch not in exclude)

    return white_space_fix(remove_articles(remove_punc(s.lower())))


def get_tokens(s: str) -> list[str]:
    return normalize_answer(s).split() if s else []


def compute_exact(a_gold: str, a_pred: str) -> int:
    return int(normalize_answer(a_gold) == normalize_answer(a_pred))


def compute_f1(a_gold: str, a_pred: str) -> float:
    gold_toks, pred_toks = get_tokens(a_gold), get_tokens(a_pred)
    common = collections.Counter(gold_toks) & collections.Counter(pred_toks)
    num_same = sum(common.values())
    if len(gold_toks) == 0 or len(pred_toks) == 0:
        # If either is no-answer, then F1 is 1 if they agree, 0 otherwise
        return float(gold_toks == pred_toks)
    if num_same == 0:
        return 0.0
    precision = num_same / len(pred_toks)
    recall = num_same / len(gold_toks)
    return (2 * precision * recall) / (precision + recall)


def squad_prediction(answer: str) -> str:
    """The answer span the model committed to: the last 'Final answer:' line (else the last non-empty line).
    A no-answer reply ('unanswerable' etc.) maps to the empty string, the official no-answer prediction."""
    f = final_line(answer)
    if f is None:
        lines = [l.strip() for l in (answer or "").splitlines() if l.strip()]
        f = lines[-1] if lines else ""
    f = f.strip().strip("*`").strip()
    pairs = {'"': '"', "'": "'", "“": "”", "‘": "’"}
    if len(f) >= 2 and pairs.get(f[0]) == f[-1]:   # one wrapping pair of quotes only, never inner marks
        f = f[1:-1].strip()
    if normalize_answer(f) in NO_ANSWER_STRINGS:
        return ""
    return f


def score_squad(answer: str, gold_answers: list[str]) -> dict:
    golds = [a for a in gold_answers if normalize_answer(a)] or [""]
    pred = squad_prediction(answer)
    em = max(compute_exact(g, pred) for g in golds)
    f1 = max(compute_f1(g, pred) for g in golds)
    return {"pass": f1 >= SQUAD_PASS_F1, "em": em, "f1": round(f1, 4), "pred": pred, "has_answer": golds != [""]}


# ------------------------------------------------------------------ IFEval (official checker)
PUNKT = {"url": "https://raw.githubusercontent.com/nltk/nltk_data/550b6625bcef1f2abff2ff770a5a0d272c9c6b2a/"
                "packages/tokenizers/punkt.zip",
         "sha256": "51c3078994aeaf650bfc8e028be4fb42b4a0d177d41c012b6a983979653660ec"}
NLTK_DIR = CACHE / "nltk_data"
_IFE = None


def _ensure_punkt() -> None:
    target = NLTK_DIR / "tokenizers" / "punkt"
    if not (target / "PY3" / "english.pickle").exists():
        z = NLTK_DIR / "punkt.zip"
        if not z.exists():
            import urllib.request
            NLTK_DIR.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(PUNKT["url"], timeout=180) as r:
                z.write_bytes(r.read())
        if hashlib.sha256(z.read_bytes()).hexdigest() != PUNKT["sha256"]:
            raise SystemExit("punkt.zip sha256 mismatch")
        (NLTK_DIR / "tokenizers").mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as f:
            f.extractall(NLTK_DIR / "tokenizers")


def _ifeval():
    global _IFE
    if _IFE is None:
        try:
            import nltk
        except ImportError as e:
            raise SystemExit("IFEval scoring needs the 'ifeval' dependency group: uv run --group ifeval ...") from e
        if nltk.__version__ != "3.8.1":
            raise SystemExit(f"IFEval scoring pins nltk 3.8.1 (official punkt pickle); found {nltk.__version__}")
        _ensure_punkt()
        if str(NLTK_DIR) not in nltk.data.path:
            nltk.data.path.insert(0, str(NLTK_DIR))
        man = json.loads((VENDOR / "instruction_following_eval" / "VENDOR.json").read_text())
        for name, sha in man["files_sha256"].items():
            got = hashlib.sha256((VENDOR / "instruction_following_eval" / name).read_bytes()).hexdigest()
            if got != sha:
                raise SystemExit(f"vendored IFEval file {name} edited (sha256 mismatch)")
        if str(VENDOR) not in sys.path:
            sys.path.insert(0, str(VENDOR))
        from instruction_following_eval import evaluation_lib  # noqa: PLC0415
        _IFE = evaluation_lib
    return _IFE


def score_ifeval(row: dict, response: str) -> dict:
    """Official strict + loose checks. pass = prompt-level strict (pre-registered primary)."""
    ev = _ifeval()
    inp = ev.InputExample(key=int(row["source_id"]), instruction_id_list=list(row["instruction_id_list"]),
                          prompt=row["prompt"], kwargs=[dict(k) for k in row["kwargs"]])
    p2r = {row["prompt"]: response or ""}
    s = ev.test_instruction_following_strict(inp, p2r)
    lo = ev.test_instruction_following_loose(inp, p2r)
    return {"pass": bool(s.follow_all_instructions), "strict_prompt": bool(s.follow_all_instructions),
            "loose_prompt": bool(lo.follow_all_instructions),
            "strict_instr": [bool(x) for x in s.follow_instruction_list],
            "loose_instr": [bool(x) for x in lo.follow_instruction_list]}


# ------------------------------------------------------------------ BigCodeBench (sandboxed unit tests)
BCB_TIMEOUT_S = 120.0          # per task wall clock (official cap is 240 s; most tasks finish in seconds)
BCB_MAX_AS_MB = 30 * 1024      # official defaults: --max-as-limit 30720, --max-data-limit 30720, --max-stack-limit 10
BCB_MAX_DATA_MB = 30 * 1024
BCB_MAX_STACK_MB = 10
BCB_PYTHON_ENV = "BCB_PYTHON"  # path to the eval env's python (see DATASETS-bigcodebench.md section 2a)
BCB_NLTK_DATA = CACHE / "bcb_nltk_data"   # punkt + stopwords (setup_bcb_env.sh); tasks' nltk.download() has no network

_HARNESS = r'''
import io, os, resource, sys, types, unittest, contextlib
mb = 1024 * 1024
for lim, v in ((resource.RLIMIT_AS, AS), (resource.RLIMIT_DATA, DATA), (resource.RLIMIT_STACK, STACK)):
    try:
        resource.setrlimit(lim, (v * mb, v * mb))
    except (ValueError, OSError):
        pass
src = open("solution_and_tests.py").read()
mod = types.ModuleType("__test__")
mod.__dict__.update({"__builtins__": __builtins__, "__file__": "__test__.py", "__package__": None})
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        exec(compile(src, "__test__.py", "exec"), mod.__dict__)
        sys.modules["__test__"] = mod
        suite = unittest.TestLoader().loadTestsFromTestCase(getattr(mod, "TestCases"))
        res = unittest.TestResult()
        suite.run(res)
except BaseException as e:  # noqa: BLE001
    print("HARNESS_ERROR", type(e).__name__, str(e)[:300])
    sys.exit(3)
print("TESTS_RUN", res.testsRun, "FAILURES", len(res.failures), "ERRORS", len(res.errors))
for t, tb in (res.failures + res.errors)[:3]:
    print("FAIL", t.id(), tb.strip().splitlines()[-1][:300])
sys.exit(0 if res.wasSuccessful() and res.testsRun > 0 else 1)
'''


def extract_code(answer: str) -> str:
    blocks = re.findall(r"```(?:python|py|Python)?[ \t]*\n(.*?)```", answer or "", re.S)
    return max(blocks, key=len) if blocks else (answer or "")


def bcb_python(explicit: str | None = None) -> str:
    p = explicit or os.environ.get(BCB_PYTHON_ENV)
    if not p:
        raise SystemExit(f"BigCodeBench scoring needs the eval env: set {BCB_PYTHON_ENV}=<env>/bin/python "
                         "(DATASETS-bigcodebench.md section 2a)")
    if not pathlib.Path(p).exists():
        raise SystemExit(f"{p} not found")
    return p


def _bwrap_cmd(py: str, work: str) -> list[str]:
    """No network, no home directory (no credentials), read-only system + eval env, private /tmp."""
    bw = shutil.which("bwrap")
    if not bw:
        raise SystemExit("bubblewrap (bwrap) not found: BigCodeBench code is never run unsandboxed")
    env_root = str(pathlib.Path(py).parent.parent)                 # <venv>
    real = pathlib.Path(os.path.realpath(py))
    base_root = str(real.parent.parent)                             # base interpreter install (uv python)
    # the venv's python may point at a symlinked install dir (uv: cpython-3.10-... -> cpython-3.10.22-...):
    # mount the real install at that path too, without exposing anything else under $HOME
    alias = []
    if os.path.islink(py):
        link = pathlib.Path(os.path.abspath(os.path.join(os.path.dirname(py), os.readlink(py))))
        link_root = str(link.parent.parent)
        if link_root != base_root:
            alias = ["--ro-bind", base_root, link_root]
    cmd = [bw, "--unshare-all", "--die-with-parent", "--new-session",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", env_root, env_root, "--ro-bind", base_root, base_root, *alias,
           "--bind", work, "/work", "--chdir", "/work",
           "--clearenv", "--setenv", "HOME", "/work", "--setenv", "PATH", f"{env_root}/bin:/usr/bin:/bin",
           "--setenv", "MPLBACKEND", "Agg", "--setenv", "TZ", "UTC", "--setenv", "TF_CPP_MIN_LOG_LEVEL", "3",
           "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "OMP_NUM_THREADS", "1"]
    if BCB_NLTK_DATA.is_dir():
        cmd += ["--ro-bind", str(BCB_NLTK_DATA), "/nltk_data", "--setenv", "NLTK_DATA", "/nltk_data"]
    for d in ("/bin", "/lib", "/lib64", "/sbin"):
        if os.path.islink(d):
            cmd += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d):
            cmd += ["--ro-bind", d, d]
    return cmd + [py, "harness.py"]


def score_bcb(row: dict, answer: str, python: str | None = None, timeout: float = BCB_TIMEOUT_S,
              code: str | None = None) -> dict:
    """Runs model-written code ONLY inside bwrap (no network, no $HOME). pass = all TestCases pass."""
    py = bcb_python(python)
    prog = (code if code is not None else extract_code(answer)) + "\n\n" + row["test"] + "\n"
    with tempfile.TemporaryDirectory(prefix="bcb-") as d:
        pathlib.Path(d, "solution_and_tests.py").write_text(prog)
        pathlib.Path(d, "harness.py").write_text(
            f"AS, DATA, STACK = {BCB_MAX_AS_MB}, {BCB_MAX_DATA_MB}, {BCB_MAX_STACK_MB}\n" + _HARNESS)
        try:
            r = subprocess.run(_bwrap_cmd(py, d), capture_output=True, timeout=timeout, text=True)
            status = "pass" if r.returncode == 0 else ("error" if r.returncode == 3 else "fail")
            tail = (r.stdout + r.stderr).strip().splitlines()[-4:]
        except subprocess.TimeoutExpired:
            status, tail = "timeout", ["timeout"]
    return {"pass": status == "pass", "status": status, "detail": tail}


# ------------------------------------------------------------------ multiple choice A-J (MMLU-Pro)
def extract_letter(answer: str, letters: str = "ABCDEFGHIJ") -> str | None:
    """Letter from the last 'Final answer:' line if present (first letter token there), else the last letter token."""
    f = final_line(answer)
    pat = rf"\b([{letters}])\b"
    if f:
        m = re.findall(pat, f.replace("*", " ").replace("(", " ").replace(")", " "))
        return m[0] if m else None
    m = re.findall(pat, answer or "")
    return m[-1] if m else None


def score_mc(answer: str, expected: str, letters: str = "ABCDEFGHIJ") -> dict:
    got = extract_letter(answer, letters)
    return {"pass": got == expected, "pred": got}


# ------------------------------------------------------------------ BIG-Bench Hard (exact match on the official target)
def _bbh_clean(t: str) -> str:
    t = re.sub(r"[*`$]", "", t).strip()
    t = re.sub(r"^\\boxed\{(.*)\}$", r"\1", t).strip()
    return t.strip(" \"'").rstrip(".").strip()


def bbh_extract(answer: str, expected: str) -> str | None:
    """Normalise the final answer to the official target's form (decided by the target's form only)."""
    f = final_line(answer)
    if f is None:
        lines = [x for x in (answer or "").splitlines() if x.strip()]
        f = lines[-1] if lines else ""
    f = _bbh_clean(f)
    if re.fullmatch(r"\([A-R]\)", expected):
        m = re.search(r"\(([A-R])\)", f) or re.search(r"\b([A-R])\b", f)
        return f"({m.group(1)})" if m else None
    if re.fullmatch(r"-?\d+", expected):
        m = re.search(r"-?\d+", f.replace(",", ""))
        return m.group(0) if m else None
    if re.fullmatch(r"[\]\)\}> ]+", expected):
        return " ".join(re.findall(r"[\]\)\}>]", f))
    if expected in ("True", "False", "Yes", "No", "yes", "no", "valid", "invalid"):
        m = re.match(r"[A-Za-z]+", f)
        if not m:
            return None
        w = m.group(0).lower()
        return next((e for e in ("True", "False", "Yes", "No", "yes", "no", "valid", "invalid")
                     if e.lower() == w and e[0].isupper() == expected[0].isupper()), w)
    return " ".join(re.split(r"[\s,]+", f.lower())).strip()  # word_sorting


def score_bbh(answer: str, expected: str) -> dict:
    got = bbh_extract(answer, expected)
    return {"pass": got == expected, "pred": got}


# ------------------------------------------------------------------ DROP (official evaluator, vendored verbatim)
DROP_PASS_F1 = 0.8
_DROP = None


def _drop():
    global _DROP
    if _DROP is None:
        man = json.loads((VENDOR / "drop_eval" / "VENDOR.json").read_text())
        for name, sha in man["files_sha256"].items():
            if hashlib.sha256((VENDOR / "drop_eval" / name).read_bytes()).hexdigest() != sha:
                raise SystemExit(f"vendored drop_eval/{name} changed")
        if str(VENDOR) not in sys.path:
            sys.path.insert(0, str(VENDOR))
        from drop_eval import drop_eval  # noqa: PLC0415  (needs uv group 'drop': numpy, scipy)
        _DROP = drop_eval
    return _DROP


def drop_pred(answer: str) -> list[str] | str:
    f = final_line(answer)
    if f is None:
        lines = [x for x in (answer or "").splitlines() if x.strip()]
        f = lines[-1] if lines else ""
    f = re.sub(r"[*`]", "", f).strip().rstrip(".").strip()
    parts = [p.strip() for p in f.split("|") if p.strip()]
    return parts if len(parts) > 1 else f


def score_drop(answer: str, golds: list[dict]) -> dict:
    """Official get_metrics against answer + validated_answers, max over golds (as evaluate_json does).
    PASS = F1 >= DROP_PASS_F1 (pre-registered, same threshold as SQuAD 2.0)."""
    d = _drop()
    pred = drop_pred(answer)
    best_em, best_f1 = 0.0, 0.0
    for g in golds:
        em, f1 = d.get_metrics(pred, d.answer_json_to_strings(g)[0])
        best_em, best_f1 = max(best_em, float(em)), max(best_f1, float(f1))
    return {"pass": best_f1 >= DROP_PASS_F1, "em": best_em, "f1": best_f1, "pred": pred}


# ------------------------------------------------------------------ HotpotQA (official answer metric, vendored verbatim)
HOTPOT_PASS_F1 = 0.8
_HOTPOT = None


def _hotpot():
    global _HOTPOT
    if _HOTPOT is None:
        man = json.loads((VENDOR / "hotpot_eval" / "VENDOR.json").read_text())
        for name, sha in man["files_sha256"].items():
            if hashlib.sha256((VENDOR / "hotpot_eval" / name).read_bytes()).hexdigest() != sha:
                raise SystemExit(f"vendored hotpot_eval/{name} changed")
        if str(VENDOR) not in sys.path:
            sys.path.insert(0, str(VENDOR))
        sys.modules.setdefault("ujson", json)   # only its file-reading main uses ujson
        from hotpot_eval import hotpot_evaluate_v1  # noqa: PLC0415
        _HOTPOT = hotpot_evaluate_v1
    return _HOTPOT


def score_hotpot(answer: str, expected: str) -> dict:
    """Official exact_match_score / f1_score on the last 'Final answer:' line. PASS = F1 >= 0.8."""
    h = _hotpot()
    f = final_line(answer)
    if f is None:
        lines = [x for x in (answer or "").splitlines() if x.strip()]
        f = lines[-1] if lines else ""
    pred = re.sub(r"[*`]", "", f).strip()
    f1 = float(h.f1_score(pred, expected)[0])
    return {"pass": f1 >= HOTPOT_PASS_F1, "em": float(h.exact_match_score(pred, expected)), "f1": f1, "pred": pred}


# ------------------------------------------------------------------ intent classification (CLINC150, Banking77)
def intent_pred(answer: str) -> str:
    f = final_line(answer)
    if f is None:
        lines = [x for x in (answer or "").splitlines() if x.strip()]
        f = lines[-1] if lines else ""
    f = re.sub(r"[*`\"']", "", f).strip().rstrip(".").strip().lower()
    return re.sub(r"[\s\-]+", "_", f)


def score_intent(answer: str, expected: str) -> dict:
    """Exact match on the intent name: last 'Final answer:' line, markdown / quotes / trailing period stripped,
    lower-cased, spaces and hyphens -> underscores."""
    got = intent_pred(answer)
    return {"pass": got == expected.lower(), "pred": got}


# ------------------------------------------------------------------ dispatch
def score_row(r: dict, answer: str, bcb_py: str | None = None) -> dict:
    m = r["metric"]
    if m == "squad_v2_f1>=0.8":
        return score_squad(answer, r["gold_answers"])
    if m == "ifeval_prompt_strict":
        return score_ifeval(r, answer)
    if m == "bcb_unit_tests_pass@1":
        return score_bcb(r, answer, bcb_py)
    if m == "exact_match_letter_aj":
        return score_mc(answer, r["expected"])
    if m == "drop_f1>=0.8":
        return score_drop(answer, r["expected"])
    if m == "intent_exact_match":
        return score_intent(answer, r["expected"])
    if m == "hotpot_f1>=0.8":
        return score_hotpot(answer, r["expected"])
    if m == "bbh_exact_match":
        return score_bbh(answer, r["expected"])
    raise ValueError(f"unknown metric {m}")


def _load(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def selftest() -> None:
    """Gold answers score as correct for SQuAD; IFEval checker loads and rejects an empty reply."""
    bad = []
    for f in ("dev_squad.jsonl", "heldout_squad.jsonl"):
        for r in _load(HERE / "data" / f):
            ans = f"Final answer: {r['gold_answers'][0] if r['gold_answers'] else 'unanswerable'}"
            s = score_squad(ans, r["gold_answers"])
            if not (s["pass"] and s["em"] == 1):
                bad.append(r["id"])
    ife = _load(HERE / "data" / "dev_ifeval.jsonl")
    empty_pass = [r["id"] for r in ife if score_ifeval(r, "")["pass"]]
    print(json.dumps({"squad_gold_not_correct": bad, "ifeval_rows": len(ife),
                      "ifeval_empty_reply_passes": empty_pass}))
    sys.exit(1 if bad else 0)


def bcb_gold(set_name: str, python: str | None, workers: int, out: str | None) -> dict:
    """Canonical solutions through the same sandbox ($0). Tells whether the local env can score a task at all."""
    from concurrent.futures import ThreadPoolExecutor
    rows = _load(HERE / "data" / f"{set_name}.jsonl")
    py = bcb_python(python)

    def one(r):
        return r["id"], score_bcb(r, "", py, code=r["code_prompt"] + "\n" + r["canonical_solution"])

    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = dict(pool.map(one, rows))
    freeze = CACHE / "bcb-env.freeze.txt"
    summary = {"_label": "Canonical solutions run through the same no-network sandbox, before any model answer. "
                         "Items whose gold fails here are excluded from the pre-registered primary metric for every "
                         "arm (DATASETS-bigcodebench.md section 2a); unmasked numbers are reported next to it.",
               "set": set_name, "n": len(rows), "gold_pass": sum(v["pass"] for v in res.values()),
               "by_status": dict(collections.Counter(v["status"] for v in res.values())),
               "env_freeze_sha256": hashlib.sha256(freeze.read_bytes()).hexdigest() if freeze.exists() else None,
               "timeout_s": BCB_TIMEOUT_S, "network": False,
               "per_item": {k: v["pass"] for k, v in sorted(res.items())},
               "failed": {k: v for k, v in sorted(res.items()) if not v["pass"]}}
    if out:
        pathlib.Path(out).write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: summary[k] for k in ("set", "n", "gold_pass", "by_status")}))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["selftest", "bcb-gold"])
    ap.add_argument("--set", default="dev_bcb")
    ap.add_argument("--python")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "selftest":
        selftest()
    else:
        bcb_gold(a.set, a.python, a.workers, a.out)


if __name__ == "__main__":
    main()
