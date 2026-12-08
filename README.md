# Long-Tail Lens — Solana Token Due-Diligence Agent

**One Solana token address in, one traceable due-diligence memo out.**

Long-Tail Lens is an agent built for the **Long Tail hackathon (CoinGecko
API × Superteam Earn), AI Agents track**. Solana's long tail mints thousands
of tokens nobody has time to vet by hand. Long-Tail Lens does the first pass
automatically: it pulls a token's market, liquidity, pool-age, holder and
trust data from the CoinGecko API, runs it through an explicit rule-based
risk engine, and writes a memo where **every number names the endpoint it
came from**.

Two modes, one pipeline:

1. **Check mode (on demand)** — give it a Solana token address, get a full
   DD memo (Markdown + static HTML): identity & market, liquidity and pool
   age, holder concentration, category peers, a per-dimension score
   breakdown, explicit red flags, and a plain-language narrative.
2. **Scout mode (autonomous)** — screens new Solana pools through the
   CoinGecko Onchain **Megafilter** endpoint (Analyst plan), applies an
   explicit gate (pool age 1–30 days, ≥ $25k reserve, ≥ $10k 24h volume,
   no parabolic 24h move), and runs every survivor through the same DD
   pipeline to produce a daily brief — including *why* each rejected pool
   was rejected.

The verdict is computed by rules written in `longtail_lens/scoring.py` —
never by an LLM. The narrative only restates the structured result.

## Live results at a glance

Verified end-to-end against the **live CoinGecko API** (Analyst plan,
7 Dec 2026 ~18:28 UTC). Full outputs in `examples/`; screenshots below
are styled renders of those exact memo files (rendered with
`docs/render_screenshots.py`, captured with headless Chromium).

**JUP — an established blue-chip screens clean (MODERATE 71/100):**

![DD memo for Jupiter (JUP): MODERATE 71/100](docs/images/memo-jup.png)

**A homoglyph fake-USDT — caught by the data-inconsistency checks
(EXTREME 34/100):**

![DD memo for the homoglyph fake-USDT: EXTREME 34/100, EXTREME_POOL_MOVE red flag](docs/images/memo-fake-usdt.png)

**Scout mode over live Megafilter results — the feed is dominated by
clone tokens, and the deep-DD verdicts grade them EXTREME:**

![Scout brief over live Megafilter results](docs/images/scout-brief.png)

### Why the inconsistency patch matters (before → after)

The five dimension scores take each API field at face value, so a
manipulated payload can look healthy dimension by dimension while its
fields contradict each other. Three checks run on top of the weighted
total (full rationale in `longtail_lens/scoring.py`):

- **EXTREME_POOL_MOVE** — any pool's |24h move| > 500% caps the total
  at 34. The fake-USDT's pool "moved" **+95,325,377,213%** in 24h.
- **FDV_RESERVE_MISMATCH** (−15) — claimed FDV/market cap ≥ $10M while
  observable pool liquidity is entirely absent.
- **MISSING_MARKET_DATA** (−10) — claimed value ≥ $10M with zero 24h
  volume *and* no 24h price change.

| Token (live) | Before patch | After patch |
|---|---|---|
| Fake-USDT (homoglyph) | MODERATE 58 | **EXTREME 34** |
| "ETH (Ethereum)" clone | EXTREME 32 | **EXTREME 7** |
| JUP (blue-chip) | MODERATE 71 | MODERATE 71 — unchanged |
| PYTH (mid-cap) | MODERATE 62 | MODERATE 62 — unchanged |

FDV_RESERVE_MISMATCH is deliberately **not** a ratio test: JUP's FDV is
~996× its top-pool reserve and PYTH's ~1,647×, because both trade mostly
on centralised exchanges — a ratio rule would false-positive on exactly
the legitimate tokens. The patch fires only when claimed value is large
and observable on-chain liquidity/market data is *entirely absent*, or
when a pool move is beyond any credible market move. The two legitimate
tokens are untouched; the two fakes drop to EXTREME.

## Setup

Requirements: Python 3.11+ (standard library only — nothing to install).

```bash
git clone <this repo> && cd longtail-lens
cp .env.example .env   # add your CoinGecko API key
```

`.env`:

```
CG_API_KEY=<your key>     # Analyst (hackathon) or Demo key
CG_API_PLAN=pro           # "pro" for Analyst/paid keys, "demo" for Demo keys
```

## Run it

```bash
# Check one token (live CoinGecko data)
python -m longtail_lens check JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN

# Scout new Solana pools (needs the Analyst plan for Megafilter)
python -m longtail_lens scout

# Fully offline demo on saved API-shaped fixtures (no key needed)
python -m longtail_lens check --fixture fixtures/bundle_bluechip.json
python -m longtail_lens check --fixture fixtures/bundle_newpool.json
python -m longtail_lens scout  --fixture fixtures/bundle_scout.json

# Tests (offline, stdlib unittest)
python -m unittest discover -s tests
```

Output lands in `out/`: `memo-<symbol>.md`, `memo-<symbol>.html`, and
`scout-brief.md`. API responses are cached locally (`.cache/`, 5 min TTL)
and rate-limit responses are retried with exponential backoff.

## How CoinGecko API is used

CoinGecko data is the core of the product — every memo section is an API
response, normalized and scored:

| Memo section | Endpoint |
|---|---|
| Identity, price, market cap, FDV, volume, holder distribution | `GET /onchain/networks/solana/tokens/{address}` |
| Trust score (GeckoTerminal GT Score), description, categories | `GET /onchain/networks/solana/tokens/{address}/info` |
| Pool liquidity, pool age, pool volume | `GET /onchain/networks/solana/tokens/{address}/pools` |
| Category peers (market context) | `GET /coins/markets?category={slug}` |
| Scout candidate discovery | `GET /onchain/pools/megafilter` (Analyst plan) |

Data provided by [CoinGecko](https://www.coingecko.com). The key is read
from the environment only (`x-cg-pro-api-key` header), is never logged, and
is never committed — see `.env.example`.

## How Solana is used

- The agent works entirely on **Solana onchain data** served by CoinGecko:
  token addresses, DEX pools, reserves, pool creation times and holder
  distribution on the `solana` network.
- Scout mode watches Solana pool creation in near-real time (Megafilter),
  which is only possible with onchain data — there is no off-chain
  equivalent for brand-new long-tail pools.
- No Solana program deployment is required for the data-only integration
  allowed by the hackathon rules.

## Scoring rules (summary)

Composite 0–100 from five weighted dimensions: liquidity (30%), holder
concentration (25%), pool age (20%), market activity (15%), trust signals
(10%). Bands: ≥75 LOW, ≥55 MODERATE, ≥35 HIGH, <35 EXTREME risk profile.
Missing data lowers the score and is called out in the memo — it is never
filled in by guesswork. On top of the weighted total, three
data-inconsistency checks catch manipulated payloads whose fields look
healthy one by one but contradict each other: EXTREME_POOL_MOVE (any
pool's |24h move| > 500% caps the score at 34), FDV_RESERVE_MISMATCH
(−15: ≥$10M claimed value with zero observable pool liquidity) and
MISSING_MARKET_DATA (−10: ≥$10M claimed value with zero volume and no
price change). Full rules: `longtail_lens/scoring.py`.

## Known limitations (honest)

- **Holder data on live payloads.** The live token endpoint did not
  return a holder distribution for the Solana tokens tested, so on live
  runs the holder-concentration dimension scores its conservative
  default (35/100) — and every memo says so explicitly instead of
  hiding it. (The fixture payloads carry the richer shape; wiring the
  dedicated top-holders endpoint is the obvious next step.)
- **Live numbers drift.** Two live runs of the same token an hour apart
  can score a few points apart because the underlying volume/turnover
  moved (PYTH read 52, then 62, on 7 Dec). The rule set is fixed; the
  market isn't.
- **A screen, not a verdict on safety.** Long-Tail Lens flags
  inconsistencies and thin data; a clean score is not a guarantee, and
  nothing here is financial advice.

## Project layout

```
longtail_lens/   client (auth/backoff/cache), pipeline (normalize),
                 scoring (rule engine), narrative, render, scout, cli
fixtures/        saved CoinGecko-shaped payloads for offline runs/tests
tests/           unittest suite (runs with no key, no network)
examples/        sample outputs (regenerated from live runs pre-submission)
docs/            screenshots of the live memos + the render script
```

## Status

Built from scratch during the Long Tail hackathon window (Dec 2026).
Core verified end-to-end against the **live** CoinGecko API on 8 Dec
2026 (Analyst hackathon key): check mode on real Solana tokens and a
live Scout run — see `examples/` for the live outputs and the
screenshots above. Analyst-plan
endpoints (Megafilter) require the hackathon API key; after the
hackathon access window the check mode still runs on a Demo key for
basic endpoints.

*Long-Tail Lens is a screening tool, not financial advice.*
