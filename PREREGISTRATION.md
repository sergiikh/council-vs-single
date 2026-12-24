# Pre-registration of the live pilot

Committed on 2026-12-20 at 08:09 UTC, in my lab's private repository, before any paid call. The pilot ran
between 08:30 and 08:41 UTC on the same day. The text below is the forecast section of the task card, quoted
verbatim in Ukrainian and then translated. "b" is the budget per problem. "A" is one top model with one attempt.
"Б" is several attempts with a vote. "В" is a council with a critique round and a controller. "Г" is the council's
plain vote without critique.

> - При b ≈ $0,06: А ≈ 65%; Б = А + 3–6 п.п. (голосування рятує випадкові промахи); В = Б ± 3 п.п., але $ за розв'язану гірші,
>   ніж у Б; Г ≈ В. Механізм: моделі помиляються на тих самих задачах (β), а критика тягне до згоди, не до істини.
> - Спростує: В обганяє Б більш ніж на 2× розкиду (орієнтовно ≥ 8 п.п. на 96 задачах) — тоді рада справді варта грошей.
> - Розкид: умову А проганяємо двічі на пілоті; різниця рахується, лише якщо > 2× розкиду.
> - **Поріг після пілоту:** Astra при b ≥ 90% → математика «стеля» навіть дешево: зупиняємось, публікуємо крок 0 як результат
>   і шукаємо складніший домен (код з тестами). 35–85% → основний прогін. < 35% → піднімаємо b.

Translation:
- At b ≈ $0.06: A ≈ 65%. Б = A + 3–6 pp, because voting fixes random misses. В = Б ± 3 pp, with a worse cost per
  solved problem than Б. Г ≈ В. Mechanism: models fail on the same problems, and critique pulls towards agreement
  rather than towards the truth.
- What would refute it: В beats Б by more than twice the noise, roughly ≥ 8 pp on 96 problems.
- Noise: run A twice in the pilot. A difference counts only if it is more than twice the noise.
- Rule after the pilot: Astra ≥ 90% at b → stop, publish the $0 analysis, and look for a harder domain.
  35–85% → run the main experiment. Below 35% → raise b.

## What happened
- A = 25%, so the forecast of 65% was wrong by 40 pp. Astra at this budget is far weaker than I assumed.
- The rule said to raise b. I decided not to spend more and did the offline analysis on 436 problems instead.
- I did not do the second run of A for noise.
- The offline analysis in the README came afterwards. It was exploratory, not pre-registered, and it does not test
  the critique condition (В). Its self-consistency baseline uses only three attempts.
