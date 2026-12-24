"""Пілот кімнати 011: одна модель на N задачах ArXivMath з обмеженим виходом → точність, $/задачу.

Стоп-кран: спільний журнал --ledger і --budget (перевіряє найгірший виклик ДО виклику, як review.py).
Суддя: як у MathArena (configs/judges/answer_judge.yaml) — Gemini 3.8 Flash порівнює фінальну відповідь з еталоном;
ціна судді теж іде в журнал (окремо, не в ціну умови). Тексти задач у репо не пишемо — лише номери й відповіді.
  python pilot/run_pilot.py --data arxivmath-1126.parquet --model gpt-6.3-astra --effort low --max-out 3000 \
      --n 20 --tag A1 --out pilot/results/A1.jsonl --ledger pilot/results/spend.json --budget 3
"""
from __future__ import annotations
import argparse, json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llm import call_openai, call_google  # noqa: E402

PRICES = {"gpt-6.3-astra": (8.0, 40.0), "gpt-6.2-sol": (2.0, 10.0), "gemini-4-carbon": (4.0, 20.0),
          "gemini-3.8-flash": (0.75, 3.75)}
SOLVER = ("You are given a research-level mathematics question. Solve it and put the final answer within \\boxed{}. "
          "If you cannot find a full solution, make your best guess. You have a strict length budget: keep reasoning "
          "short and always end with the boxed answer.")
JUDGE = (Path(__file__).with_name("judge_prompt.txt")).read_text()


def boxed(text: str) -> str | None:
    i = text.rfind("\\boxed{")
    if i < 0:
        return None
    j, depth = i + 7, 1
    while j < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        j += 1
    return text[i + 7:j - 1] if depth == 0 else None


def call(model, system, user, effort, max_out):
    fn = call_openai if model.startswith("gpt-") else call_google
    text, tin, tout, _ = fn(model, system, user, effort, max_out)
    pin, pout = PRICES[model]
    return text, tin / 1e6 * pin + tout / 1e6 * pout, tout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--effort", default="low"); ap.add_argument("--max-out", type=int, default=3000)
    ap.add_argument("--n", type=int, default=20); ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--ledger", required=True)
    ap.add_argument("--budget", type=float, default=3.0); ap.add_argument("--threads", type=int, default=5)
    a = ap.parse_args()
    probs = pd.read_parquet(a.data).sort_values("problem_idx").head(a.n)
    led_p = Path(a.ledger); led_p.parent.mkdir(parents=True, exist_ok=True)
    led = json.loads(led_p.read_text()) if led_p.exists() else {"spent": 0.0, "runs": []}
    worst = len(probs) * (a.max_out / 1e6 * PRICES[a.model][1] + 0.01)   # + вхід і суддя, з запасом
    if led["spent"] + worst > a.budget:
        sys.exit(f"СТОП: ${led['spent']:.2f} + найгірший прогін ${worst:.2f} > бюджет ${a.budget}.")

    def one(row):
        t0 = time.time()
        try:
            text, cost, tout = call(a.model, SOLVER, row.problem, a.effort, a.max_out)
        except SystemExit as e:   # review.post виходить через sys.exit на HTTP-помилці
            return {"idx": int(row.problem_idx), "error": str(e)[:300], "cost": 0.0}
        ans = boxed(text)
        correct, jcost = 0, 0.0
        if ans is not None:
            jt, jcost, _ = call("gemini-3.8-flash", "", JUDGE.format(problem_statement=row.problem,
                                ground_truth_solutions=row.answer, student_answer=f"\\boxed{{{ans}}}"), "low", 2000)
            m = re.search(r"<points>\s*(\d)", jt)
            correct = int(m.group(1)) if m else 0
        return {"idx": int(row.problem_idx), "answer": ans, "gold": row.answer, "correct": correct, "cost": round(cost, 5),
                "judge_cost": round(jcost, 5), "out_tokens": tout, "sec": round(time.time() - t0)}

    with ThreadPoolExecutor(a.threads) as ex:
        res = list(ex.map(one, probs.itertuples()))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in res) + "\n")
    spent = sum(r["cost"] + r.get("judge_cost", 0) for r in res)
    acc = sum(r.get("correct", 0) for r in res) / len(res)
    led["spent"] += spent
    led["runs"].append({"tag": a.tag, "model": a.model, "effort": a.effort, "max_out": a.max_out, "n": len(res),
                        "acc": round(acc, 3), "usd_per_problem": round(sum(r["cost"] for r in res) / len(res), 4),
                        "spent": round(spent, 4), "errors": sum("error" in r for r in res)})
    led_p.write_text(json.dumps(led, ensure_ascii=False, indent=1))
    print(json.dumps(led["runs"][-1], ensure_ascii=False), f"сесія ${led['spent']:.2f}")


if __name__ == "__main__":
    main()
