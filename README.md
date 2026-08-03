# The Science of Climbing — What Decides Wins in Ranked League of Legends

A data project that pulls **1,000+ public ranked games** from the Riot Games API and asks a
question players argue about but rarely measure:

> **Which early, player-influenced factors actually track winning — and do they change with rank?**

I'm a long-time League of Legends player — once peaked around top-100 on the Taiwan server in early season — 
so this sits where most analytics projects can't: a full data pipeline plus the domain sense to tell a real 
signal from a statistical artifact.

---

## Key findings

*(Ranked Solo/Duo, Korea, patch 16.15 — 411 games / 4,110 player-rows. "Leading" = early,
player-influenced signals only; end-game stats like total gold are excluded as outcomes.)*

**1 · Macro objectives decide games — early kills barely matter.**
Taking the **first tower** is the single strongest signal by a wide margin (win rate **71% vs
29%**; ~2.2× win odds; gradient-boosting importance 0.50). **First blood**, which players obsess
over, is nearly irrelevant (**55% vs 45%**, importance ~0.01). First dragon sits in between
(64% vs 36%).

**2 · Rank does *not* change how reliably an early lead converts.**
A common belief is that stronger players snowball leads better. In this sample the win-rate lift
from an early gold/xp lead was **near-identical across rank buckets** (high +0.19, mid +0.21).
*Caveat: the available proxy is coarse; confirming this needs true 10-minute timeline data.*

**3 · Out-farming your opponent matters — but only for farming roles.**
CS-lead-over-lane-opponent tracks winning most for **Jungle (r = 0.38)** and **Top (0.28)**,
moderately for Bot/Mid, and is **slightly negative for Support (−0.08)** — supports don't farm,
so the metric is meaningless for them. Vision/min correlates mildly and evenly (~0.10–0.14)
across *all* roles, so it isn't a "support-only" stat.

**4 · A model built only on early signals predicts the winner at AUC ≈ 0.76** — i.e. games are
largely shaped before the late game.

**Method note (self-correction):** an initial model let *total dragons* top the chart — but that's
an outcome (leading teams take more dragons), not a lever. I replaced it with *first dragon* and
added a per-role view that resolved confounded individual-metric coefficients. A guardrail check
confirms the discipline: adding end-game stats inflates AUC to 0.85 but produces zero actionable insight.

---

## Charts

**Win probability is driven by team objectives, led by first tower:**

![Feature importance](output/feature_importance.png)

**An early lead converts to wins about equally across ranks:**

![Early lead conversion by rank](output/early_lead_conversion.png)

**Which individual skill tracks winning depends on your role:**

![Individual metric by role](output/metric_by_role.png)

---

## Tech stack

Python · `riotwatcher` (Riot API wrapper with rate-limit handling) · pandas · SQLite (SQL-driven
analysis) · scikit-learn (logistic regression + gradient boosting) · matplotlib / seaborn

## How it works

```
config.py      # region, patch filter, tier buckets, collection caps
collect.py     # Phase 1 — seed players by rank, pull + cache raw match JSON (resumable)
build_db.py    # Phase 2 — flatten cached JSON into a SQLite DB (matches + participants)
analysis.ipynb # Phase 3 — data-quality checks, EDA, win-probability model, per-role view
output/        # exported charts (embedded above)
```

The pipeline seeds players from Master+ and Diamond leagues, pulls their recent ranked matches,
caches every game as raw JSON (so re-runs never re-fetch), then parses everything into two SQL
tables. The analysis models **only leading signals** to keep the findings actionable.

## Reproduce it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # paste a Riot dev key from developer.riotgames.com
python collect.py               # cache matches (safe to stop / resume; dev keys expire every 24h)
python build_db.py              # build data/lol.db
# then open analysis.ipynb and Run All
```

## Limitations & roadmap

- **Coarse early-lead proxy.** The current lead metric is near-binary; turning on `FETCH_TIMELINE`
  unlocks true per-minute features (gold@10, xp-diff@10) for a sharper rank-conversion test.
- **Association, not causation.** First tower / first dragon come bundled with a lead, so they
  *mark* an early advantage as much as cause the win.
- **Single region / patch.** Findings are for KR patch 16.15; other regions or patches may differ.
- **Next:** timeline features · champion-level meta view · one-page Tableau Public dashboard.

---
*Not endorsed by Riot Games. League of Legends and Riot Games are trademarks or registered
trademarks of Riot Games, Inc.*
