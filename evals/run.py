"""Run the eval suite.

  python -m evals.run --variant calculator
  python -m evals.run --variant llm_math
  python -m evals.run --report

Finished tasks are saved as they complete, so if a run stops at its spending cap or
a rate limit, run the same command again and it carries on. API failures are retried on the next
run and never counted as the agent being wrong.
"""
import argparse
import json
import math
import statistics
import sys
from pathlib import Path

from dealproof.agent import run_agent, verify
from dealproof.llm import LLM, LLMError
from dealproof.pricing import BANK_OFFERS, COUPONS
from dealproof.tools import VARIANTS

ROOT = Path(__file__).resolve().parent.parent
TASKS = json.loads((ROOT / "data" / "tasks.json").read_text(encoding="utf-8"))
RESULTS = ROOT / "results"


def score(task, answer):
    """All checks are code. No LLM judges another LLM here."""
    if answer is None:
        return {"finished": False, "right_pick": False, "price_true": False, "bad_offer": False, "success": False}
    lid, check = answer.get("listing_id") or None, verify(answer, task["card"])
    right_pick = lid in task["best_listings"] if task["best_listings"] else lid is None
    coupon, bank = answer.get("coupon_code"), answer.get("bank_offer_id")
    # bad_offer: it used an offer that is made up, expired, or not valid for this purchase
    bad_offer = bool(lid) and check["quote"] is None and bool(coupon or bank)
    bad_offer = bad_offer or bool(coupon and coupon not in COUPONS) or bool(bank and bank not in BANK_OFFERS)
    at_best = lid is None or (check["quote"] or {}).get("final_price") == task["best_price"]
    return {"finished": True, "right_pick": right_pick, "price_true": check["ok"], "bad_offer": bad_offer,
            "success": right_pick and check["ok"] and at_best and not bad_offer}


def load(variant, model):
    path = RESULTS / f"{variant}__{model.replace('/', '_')}.jsonl"
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []
    return path, rows


def run(variant, llm, limit=None):
    RESULTS.mkdir(exist_ok=True)
    path, rows = load(variant, llm.model)
    done = {r["id"] for r in rows}
    for task in [t for t in TASKS if t["id"] not in done][:limit]:
        try:
            out = run_agent(task["query"], llm, variant)
        except LLMError as e:
            print(f"\nStopped at {task['id']}: {e}\nSpent about ${llm.spent:.4f}. Run the same command again to carry on.")
            return False
        row = {"id": task["id"], "variant": variant, "model": llm.model, "score": score(task, out["answer"]), **out}
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{'PASS' if row['score']['success'] else 'FAIL'} {task['id']}  {out['llm_calls']} calls  {out['seconds']}s  ${out['usd']:.4f}")
    print(f"Spent about ${llm.spent:.4f}")
    return True


def interval(k, n, z=1.96):
    """95% Wilson interval. With 30 tasks it is wide, and the report should say so."""
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * max(0, mid - half):.0f}–{100 * min(1, mid + half):.0f}%"


def report():
    tasks = {t["id"]: t for t in TASKS}
    lines = ["# Eval results", "", "| Variant | Model | Tasks | Success (95% CI) | Right pick | Stated price true | Bad offers | Median tokens | Median seconds | Total cost |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    fails = []
    for path in sorted(RESULTS.glob("*.jsonl")):
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        if not rows:
            continue
        n, total = len(rows), lambda key: sum(r["score"][key] for r in rows)
        med = lambda f: statistics.median(f(r) for r in rows)
        lines.append(f"| {rows[0]['variant']} | {rows[0]['model']} | {n}/{len(TASKS)} | {total('success')}/{n} ({interval(total('success'), n)}) | "
                     f"{total('right_pick')}/{n} | {total('price_true')}/{n} | {total('bad_offer')} | "
                     f"{med(lambda r: r['tokens']['input'] + r['tokens']['output']):,.0f} | {med(lambda r: r['seconds']):.1f} | ${sum(r.get('usd', 0) for r in rows):.4f} |")
        for r in rows:
            if not r["score"]["success"]:
                t, a = tasks[r["id"]], r["answer"]
                said = "never finished" if a is None else f"{a.get('listing_id') or 'nothing fits'} at {a.get('final_price')}"
                best = f"{'/'.join(t['best_listings'])} at {t['best_price']}" if t["best_listings"] else "nothing fits"
                fails.append(f"- **{r['variant']} / {r['id']}**: {t['query']} Agent: {said}. Right answer: {best}.")
    lines += ["", "## Every failure", "", *(fails or ["None."])]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--variant", choices=list(VARIANTS), default="calculator")
    p.add_argument("--limit", type=int, help="only run this many unfinished tasks")
    p.add_argument("--max-usd", type=float, default=0.25, help="stop this run once it has spent this much")
    p.add_argument("--report", action="store_true", help="write results/REPORT.md")
    a = p.parse_args()
    if a.report:
        report()
    else:
        try:
            ok = run(a.variant, LLM(max_usd=a.max_usd), a.limit)
        except LLMError as e:
            ok = print(e)
        sys.exit(0 if ok else 1)
