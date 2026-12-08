# Examples

All memos in this folder are **LIVE RUNS** generated from the real
CoinGecko API (Analyst plan, hackathon key) on **7 Dec 2026 ~18:28 UTC
(8 Dec 2026 WIB)**, after the data-inconsistency patch (see below). They
replaced the earlier offline fixture outputs; the fixture payloads
themselves remain in `fixtures/` for the offline test suite.

| File | Subject | Verdict |
|---|---|---|
| `example-memo-bluechip.md` | Jupiter (JUP), established Solana blue-chip | MODERATE — 71/100 |
| `example-memo-midcap.md` | Pyth Network (PYTH), mid-cap oracle token | MODERATE — 62/100 |
| `example-memo-newpool-risky.md` | "ETH (Ethereum)" clone token on Solana, 2-day-old pool found by Scout | EXTREME — 7/100 |
| `example-memo-fake-usdt.md` | Homoglyph fake-USDT (ՍЅᎠТ) on Solana, caught by Scout | EXTREME — 34/100 |
| `example-scout-brief.md` | Scout brief over live Megafilter results (20 pools screened, 20 passed the gate, top candidates deep-DD'd) | — |

## What the data-inconsistency patch changed

The dimension rules score each field at face value, so manipulated
payloads used to look healthy dimension-by-dimension. Three checks now
run on top of the weighted total (full rationale in `scoring.py`):

- **EXTREME_POOL_MOVE** — any pool's |24h move| > 500% caps the total
  score at 34. The fake-USDT's pool "moved" +95,325,377,213% in 24h;
  before the patch this token scored **MODERATE 58/100**, now
  **EXTREME 34/100**.
- **FDV_RESERVE_MISMATCH** (−15) — claimed FDV/market cap ≥ $10M while
  observable pool liquidity is entirely absent. (Deliberately not a
  ratio test: JUP's FDV is ~996× its top-pool reserve and PYTH's
  ~1,647×, because both trade mostly on CEXes.)
- **MISSING_MARKET_DATA** (−10) — claimed value ≥ $10M with zero 24h
  volume and no 24h price change.

The "ETH" clone fires the last two: **32/100 before the patch, 7/100
after**. JUP (71) and PYTH (62, keeps its near-zero on-chain activity
flag) are unchanged by the patch — no false positives on the legitimate
tokens. (PYTH read HIGH 52 in the ~17:50 UTC run the same day; its
volume/turnover moved between runs — live data drifts, the rule set
didn't.)

Notes on live data (as returned by the API, never filled in by
guesswork):

- The live token endpoint did not return holder-distribution data for
  these Solana tokens, so the holder-concentration dimension scores its
  conservative default and the memos say so explicitly.
- The Scout feed itself was dominated by clone/impersonation tokens
  (fake "ETH", "AR", "ZEC", "XMR", "USDT" namesakes) posting absurd
  multi-billion-dollar "reserves" — the deep-DD verdicts in the brief
  now grade them EXTREME, as they should.
