# Does simple cross-vendor voting justify its extra cost? Three-vendor LLM councils vs single models on fresh math

I compare councils of three LLMs from three different vendors, which take a majority vote over final answers, with
the best single-model option under the same dollar cap. A single-model option is one call, or self-consistency
over three calls of the same model. The test set is 436 research-level math problems with known answers, taken
from arXiv papers published between December 2025 and November 2026 (MathArena's ArXivMath). The analysis reuses
model outputs that MathArena already published, so reproducing it costs $0. A small live pilot cost $2.71.

## Summary

1. **I found no budget at which three-vendor voting beats the best single-model option.** I chose the best
   council and the best single-model option under the same cap on one half of each month's problems, then scored
   both on the other half. Priors, costs and tiers were estimated on the first half only, over 100 splits per month.
   - **Below $2 per problem**, the council was worse: −2.6 pp below $0.30 (95% CI over months −4.4 to −1.0, 7 months)
     and −2.0 pp at $0.30–2 (−3.8 to −0.4, 11 months).
   - **Above $2**, the difference was −0.5 pp (−1.7 to +0.7). That is inside a ±3 pp margin, which I chose after
     seeing the data. The council cost $14.2 per problem against $3.7 for the single model.
   - A chronological check, choosing on earlier months and scoring on the next one, gives the same picture:
     −3.5 pp at $0.30–2 (−5.9 to −1.2), with intervals that include zero in the other two tiers.
2. **Voting does worse than the council's own best member.** An oracle that always picked the right member would
   add 4.9–6.9 pp over the member that looked best on the selection half. Majority voting loses 0.6–2.2 pp instead.
   Voting loses whenever the two weaker members agree on the same wrong answer and outvote a correct strongest
   member. In this data that happens more often than the reverse, where they outvote a wrong strongest member.
3. **A second vendor adds very little error diversity.** I matched 302 same-vendor model pairs to cross-vendor pairs
   whose two models have similar accuracy (both within 5 pp). Same-vendor pairs were both wrong on 26.8% of problems,
   cross-vendor pairs on 25.8%. If the errors were independent, it would be 16.9%. Switching vendor removes about
   1 pp of the 9–10 pp of shared errors (difference 0.9 pp, CI 0.5 to 1.2).

Scope: this is voting on checkable answers. It does not test a debate or critique round, or tasks without a
reference answer. See Limitations.

## Why this question

Multi-agent setups are often sold as "more models, better answers", and they cost several times more. Prior work
(listed below) mostly compares debate with self-consistency on open or small models, and counts tokens. I found no
study that compares councils of frontier models from different vendors with the best single-model option
**in dollars**. Dollars are what a deployed system actually pays, and token counts are a poor proxy, because prices
and hidden reasoning tokens differ a lot between vendors.

## Data

[MathArena](https://matharena.ai/) (ETH Zürich) publishes a new ArXivMath set every month: questions taken from
that month's arXiv papers, each with one final answer. It also publishes every model's raw output, its cost at list
price, and a 0/1 grade from an LLM judge that compares the answer with the reference answer.

| | |
|---|---|
| Problems | 436 over 11 months (Dec 2025 to Nov 2026; there is no July 2026 set) |
| Model configurations | 86 from 15 vendors |
| Graded attempts | 29,658, each with its dollar cost |
| Three-vendor councils | 18,222 |
| Self-consistency options (3 attempts per problem available) | 155 model-months |

The Hugging Face revisions are pinned in `data_manifest.json`. Within a month, a model enters only if it answered
every problem, so a council and its baselines always see the same problems. The problems come from papers published
that month. That makes them newer than most models' training data, but it does not prove the models never saw them.

## Method

- **One protocol for everything.** The accuracy and cost of a single call come from attempt 0. Self-consistency
  (SC-3) votes over attempts 0–2 of one model and costs their sum.
- **Council vote without labels** (`src/vote.py`, tested against a slow reference implementation). The council
  groups answers by normalized text, and the largest group wins. A three-way tie goes to the member with the best
  accuracy on the selection half. Equivalent answers written differently are not merged, which can hurt the council.
  So I also report a label-assisted variant that merges all correct answers. It is an optimistic upper bound, and
  it changes the results by at most 0.5 pp.
- **Cost.** A council costs the sum of its members' costs. Budget tiers and the "same cap" rule use costs from the
  selection half. I report the actual costs on the scoring half.
- **Selection.** Choosing the best of 18,222 councils in-sample flatters councils by luck. So the headline numbers
  choose both sides on half A and score them on half B. Intervals come from a bootstrap over months, because splits
  of the same month are not independent. With only 7–11 months, the intervals are rough.
- **Error overlap.** For each same-vendor pair, I average the cross-vendor pairs of the same month whose weaker and
  stronger models both fall within 5 pp of the pair's accuracies, then compare P(both wrong).

## Results

![held-out gain](figures/heldout_gain.png)

![error overlap](figures/error_overlap.png)

![cost frontier](figures/cost_frontier.png)

The last figure is the in-sample view for the six most recent months. Each orange dot is a council, and the blue
step line is the best single-model option you can buy at that price. It shows the landscape, not evidence, since it
uses the same problems to choose and to score.

All numbers are in `results/summary.json`, including per-month gains, leave-one-month-out ranges and how often
self-consistency was the chosen single option. Per-split, per-pair and chronological tables are in `results/*.csv`.

## Live pilot with a pre-registered forecast ($2.71)

Before running anything, I committed a forecast and a stop rule (`PREREGISTRATION.md`). The pilot gave each model
20 November problems, no tools, one attempt, and at most 3,000 output tokens. Grading used MathArena's answer-judge
prompt on Gemini 3.8 Flash.

| Setup | Accuracy | $ per problem |
|---|---|---|
| GPT-6.3 Astra, effort low | 25% (5/20) | 0.050 |
| GPT-6.2 Sol, effort low | 30% (6/20) | 0.019 |
| Gemini 4 Carbon, thinking low | 0%: it spent all 3,000 tokens thinking and never answered | 0.062 |
| Either Astra or Sol correct (oracle, needs labels) | 40% (8/20) | — |
| *For reference, MathArena's full runs on the same 20 problems:* Astra 95% at $5.54, Sol 90% at $0.78 | | |

My forecast was wrong: I expected about 65% for Astra at this budget and got 25%. The pre-registered rule said
"below 35%, raise the budget". I chose not to spend more and did the offline analysis instead. It covers 22 times
more problems and every price level MathArena ran, at no cost. I also skipped the planned second run of Astra for a
noise estimate. One problem that Astra solved in a two-problem smoke test was wrong in the main pilot run.

## Limitations

- **Voting only.** The published outputs are independent answers, so no critique or debate round can be simulated.
- **One domain.** All problems are math with a final answer. Plans, proofs or code reviews, where one model checks
  another, are a different job.
- **Harness.** MathArena ran models with tools and a large budget. The cost tiers reflect its settings, not the
  cheapest possible setting for each model.
- **Judge.** Correctness comes from MathArena's LLM judge, not from a parser.
- **Membership.** Which models appear depends on what MathArena ran. Late-2026 months have fewer models that answered
  every problem.
- **Statistics.** There are 7–11 months per tier. The ±3 pp margin was set after seeing the data. Pair-level
  dependence (one model appears in many pairs) is handled only by bootstrapping over months.
- **Self-consistency is limited to three attempts.** Larger k could favour single models further. I did not test it.

## Reproduce

```bash
pip install -r requirements.txt
python src/fetch_matharena.py data/raw   # ~1.6 GB of parquet from Hugging Face
python src/analyze.py data/raw           # under a minute on a laptop, writes results/ and figures/
pytest -q tests
```

The live pilot (`pilot/run_pilot.py`) calls paid APIs and needs your own keys. See `pilot/llm.py`.

## Layout

```
src/vote.py              majority vote and answer normalization
src/analyze.py           all analyses, tables and figures
src/fetch_matharena.py   downloads MathArena outputs
tests/test_vote.py       vote tests, including vectorized vs reference
pilot/                   live pilot: runner, judge prompt, raw results, spend ledger
results/, figures/       outputs of src/analyze.py
data_manifest.json       pinned Hugging Face revisions of the MathArena outputs
PREREGISTRATION.md       forecast and stop rule written before the pilot
REVIEW.md                external review of the first draft and what changed
```

## Related work

- Smit et al. 2024, *Should we be going MAD?* — arXiv:2311.17371
- Zhang et al. 2025, *Stop Overvaluing Multi-Agent Debate* — arXiv:2502.08788
- Choi, Zhu, Li 2025, *Debate or Vote* (NeurIPS 2025) — arXiv:2508.17536
- Li et al. 2025, *Rethinking Mixture-of-Agents* (Self-MoA) — arXiv:2502.00674
- Kapoor et al. 2024, *AI Agents That Matter* — arXiv:2407.01502
- Kim et al. 2025, *Towards a Science of Scaling Agent Systems* — arXiv:2512.08296
- Chen 2026, *When Does Combining LMs Help?* — arXiv:2606.27288
- Ferreira et al. 2026, *Beyond Symmetric Agents* — arXiv:2609.35875

## Licenses and credit

Data: MathArena ArXivMath problems and model outputs, CC BY-SA 4.0 (Hugging Face `MathArena/arxivmath-*`).
Problem texts are not redistributed here. `results/` holds derived data and is shared under CC BY-SA 4.0.
`pilot/judge_prompt.txt` comes from MathArena's evaluation code (MIT License, Copyright (c) 2024 SRI Lab, ETH Zurich).
Code in this repository: MIT.
