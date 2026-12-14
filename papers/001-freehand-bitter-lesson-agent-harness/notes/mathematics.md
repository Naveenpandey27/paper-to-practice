# 4 · The mathematics that matters

The paper is empirical; its maths is about **when a preset pays**, **how cost is counted**, and **how to compare
harnesses honestly**. Equations marked *(ours)* are our formalisations of claims the paper makes in words.

## 4.1 When does a preset pay off? *(ours)*

The paper: *"A preset pays off as long as the errors it prevents outweigh the correct adjustments it blocks."*
For a preset π applied over a task with T turns:

$$
\mathrm{Value}(\pi) \;=\; \underbrace{p_{\text{err}}\,G}_{\text{errors prevented}} \;-\; \underbrace{p_{\text{block}}\,L}_{\text{better decisions overridden}} \;-\; \underbrace{T\cdot c_{\text{tok}}\cdot |\pi|}_{\text{overhead paid every turn}}
$$

- $p_{\text{err}}$: probability the model would have made the mistake π prevents; $G$: what that mistake costs.
- $p_{\text{block}}$: probability π overrides a decision the model would have made better with in-task evidence; $L$: what that costs.
- $|\pi|$: tokens the preset adds per turn (a tool schema or rules block sits in **every** request: the paper measures
  ~5.2K–15.1K tokens of static prefix vs ~0.35K for Freehand, Table 1).

As models improve, $p_{\text{err}} \downarrow$ and $p_{\text{block}} \uparrow$, so Value(π) changes sign: **crutch → cage**.

## 4.2 Cost per task

With list prices $p$ (USD / 10⁶ tokens), summed over every request $t$ (Appendix C):

$$
C \;=\; \frac{1}{10^6}\sum_{t=1}^{T}\Big(I^{\text{uncached}}_t\,p_{\text{in}} + I^{\text{cache-read}}_t\,p_{\text{cr}} + I^{\text{cache-write}}_t\,p_{\text{cw}} + O_t\,p_{\text{out}}\Big)
$$

Claude Opus 5.5: $p_{\text{in}}=4,\ p_{\text{cr}}=0.20,\ p_{\text{cw}}=5,\ p_{\text{out}}=20$. Each request re-sends the whole
context, so **input cost grows like $\sum_t \text{context}_t$**: roughly quadratic in turns if context only grows. That
is why fewer turns and a smaller context compound, and why the paper reports 44–91 % fewer cumulative input tokens.

## 4.3 Is editing the transcript worth it? *(ours)*

Suppose at turn $k$ the model removes $\Delta$ tokens, leaving $S$ tokens after the edit point that must be re-cached. The
prefix is cached, so each later turn pays $p_{\text{cr}}$ per token it re-reads. Editing breaks the cache from the edit point:

$$
\text{saving} \approx \underbrace{\Delta\,(T-k)\,p_{\text{cr}}}_{\text{smaller context, every remaining turn}}
\quad\text{vs.}\quad
\text{cost} \approx \underbrace{S\,(p_{\text{cw}} - p_{\text{cr}})}_{\text{one cache rebuild}} \; + \; \underbrace{\text{(lost reasoning)}}_{\text{dropped thinking, Claude}}
$$

So pruning pays when $\Delta\,(T-k) \gg S\,(p_{\text{cw}}/p_{\text{cr}} - 1) = 24\,S$ for Opus 5.5: **big, stale outputs,
early, on long tasks**. On a ~14-turn task it rarely pays, which matches the paper's observation (Table 8) that models
left the transcript untouched on 99.8 % of short AutomationBench tasks *with no rule telling them to*. The meter is what
lets the model make this trade-off.

## 4.4 Comparing two harnesses on the same tasks (Appendix G.1)

For task $i$ and round $r$, scores $y^F_{ir}$ (Freehand) and $y^B_{ir}$ (baseline). Average within a task first, then pair
by task, because **the task is the independent unit, not the trial**:

$$
d_i = \bar y^F_i - \bar y^B_i, \qquad \Delta = \frac{1}{N}\sum_{i=1}^{N} d_i, \qquad R = \frac{\bar c^F}{\bar c^B}\ \ (\text{cost ratio}, <1 \Rightarrow \text{cheaper})
$$

- **Sign-flip permutation test:** under H₀ the two harnesses are exchangeable on each task, so flip the sign of each
  $d_i$ at random: $p = \big(1 + \#\{|\bar d^{(b)}| \ge |\bar d_{\text{obs}}|\}\big)/(B+1)$.
- **Two-level cluster bootstrap CI:** resample tasks with replacement, then rounds within each task, independently per harness.
- **Crutch → cage interaction (difference-in-differences):**

$$
\delta_i = \big(\bar s^{FH}_{\text{frontier},i} - \bar s^{FP}_{\text{frontier},i}\big) - \big(\bar s^{FH}_{\text{lower},i} - \bar s^{FP}_{\text{lower},i}\big), \qquad H_0: \mathbb{E}[\delta_i]=0
$$

Paper result: +13.7 pp in the Claude family (Sonnet 5.5 → Opus 5.5), p < 0.001. Our analysis script
(`experiments/analyze.py`) implements Δ, R, the paired bootstrap CI and the sign-flip test.

## 4.5 Runtime normalisation (Appendix H, for completeness)

$$
T_{\text{aligned}} = \frac{T_{\text{llm}}}{\rho_{\text{api}}}\,\bar\rho^{(m)}_{\text{api}} + \frac{T_{\text{exec}}}{\rho_{\text{exec}}}
$$

Model-wait time and local-execution time are rescaled separately for API-speed drift and host hardware. We don't need
this: all our arms run on one machine in one time window, so we report raw wall-clock and tool-execution time.
