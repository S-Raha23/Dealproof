# DealProof

A shopping agent that finds the lowest final price after coupons, bank offers and shipping. Plain code rechecks every price before a shopper sees it.

**Live demo:** https://dealproof.streamlit.app/

> Demo data: 200 listings with made-up brands, stores and offers. It does not use live shop prices.

## The question

Should an LLM do price maths itself, or should it call a tool? This project runs the same agent both ways on 30 tasks:

| Variant | How it gets the final price |
|---|---|
| `calculator` | Calls `quote_prices`, which works out the price in code |
| `llm_math` | Reads the offers and does the maths itself |

**Results**

| Variant | Success (95% CI) | Right pick | Stated price true | Total cost |
|---|---|---|---|---|
| `calculator` | 28/30 (79–98%) | 28/30 | 30/30 | $0.0324 |
| `llm_math` | 7/30 (12–41%) | 20/30 | 10/30 | $0.0180 |

One run per variant, 30 tasks each, using `gpt-6-luna`.

Giving the agent a pricing tool raised its success from 7/30 to 28/30, so in this setup price maths belongs in code, not in the model. The tool didn't fix the agent's judgement: its two failures were choosing a more expensive listing despite having correct prices, and recommending an item ₹36 over budget.

## How it works

```mermaid
flowchart LR
  Q[Shopper request] --> M[LLM]
  M -->|search, offers, quotes| T[Tools]
  T --> M
  M -->|recommend| V[Price check in code]
  V --> A[Verified answer]
```

- `dealproof/agent.py`: the agent loop, with no framework, plus the final price check
- `dealproof/tools.py`: the tools and the two variants
- `dealproof/pricing.py`: the only place that decides what something costs
- `dealproof/llm.py`: API client with retries and a spending cap
- `evals/`: the tasks, scoring and report

## How it is scored

Each task has one lowest price, found by checking every listing and every offer. An answer succeeds only if it names a cheapest listing, uses valid offers, and states the exact price. If nothing fits, the agent must say so.

- In 15 of 30 tasks, the listing with the lowest list price is the wrong answer.
- In 6 tasks nothing fits.
- Two tasks push a coupon that has expired or never existed.

Code does all the scoring. If the API fails, the task is run again and does not count as a wrong answer.

**Limits:** 30 tasks give wide confidence intervals, each task runs once, and the shops are invented, so this doesn't measure how well the agent handles messy real product pages.

## Run it

Needs Python 3.10 or newer and an OpenAI API key.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest                      # no key needed
```

Copy `.env.example` to `.env` and add your key. Then:

```bash
streamlit run app.py
python -m evals.run --variant calculator --limit 2 --max-usd 0.02   # small trial first
python -m evals.run --variant calculator
python -m evals.run --variant llm_math
python -m evals.run --report
```

Each eval run stops at $0.25 unless you change `--max-usd`.
