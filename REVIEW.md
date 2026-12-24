# External review and what changed

Before publishing, I sent a first draft of this README and the analysis code to a model from a vendor other than
the one that helped write them (GPT-6.3 Astra, acting as a strict reviewer). It rejected two of the three claims.
The draft had reported small positive council gains above $0.30. With the fixes below, those gains turned negative
or into a null result.

| # | Reviewer's point | What I changed |
|---|---|---|
| 1 | The vote used the gold labels: all correct answers were merged before voting. | The main vote groups answers by text only, with no labels (`vote.majority3`, tested against a reference implementation). The label-assisted variant is reported only as an upper bound. |
| 2 | Tie-break priors and costs used the scoring half. A model missing from other months fell back to its accuracy on the whole month. | Inside each split, priors, costs and tiers come from the selection half only. I added a chronological check: choose on earlier months, score on the next. |
| 3 | "Equal cost" was really "the single model may cost up to the council's cost", with no repeated-sampling baseline. | Self-consistency over three attempts is added as a single-model option. The title now says "under the same dollar cap", and actual costs are reported. |
| 4 | Intervals that contain zero do not show equivalence. | The text now says no advantage was found. Equivalence is claimed only where the CI falls inside a ±3 pp margin, and that margin is flagged as chosen after seeing the data. Per-month gains and leave-one-month-out ranges are in `summary.json`. |
| 5 | The error-overlap analysis matched pairs only on the weaker model's accuracy, and a lift of about 5 can come purely from problem difficulty. | Pairs are now matched on both accuracies, and I compare the absolute P(both wrong). The lift interpretation and the claim "a council helps only when lift ≈ 1" are removed. |
| 6 | The headroom number was in-sample, and "only 4.8 pp" is a judgment, not a finding. | The oracle gain and the vote gain are both computed on the held-out half, relative to the member chosen on the selection half. |
| 7 | The offline analysis was not pre-registered. Also: pin the data revisions and do not equate "new" with "uncontaminated". | Both are stated explicitly. Hugging Face revisions are pinned in `data_manifest.json`. |

Not done: debate or critique rounds, and self-consistency with more than three attempts. Both need new API calls.
