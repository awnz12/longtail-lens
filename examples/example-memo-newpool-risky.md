# DD Memo — ETH (Ethereum)

> **LIVE RUN** — generated from the live CoinGecko API (Analyst plan) on 2026-12-07 ~18:28 UTC (8 Dec 2026 WIB). Token: "ETH (Ethereum)" clone token on Solana, Solana address `BLhUTPWDfc3H9T3rBuixAgkpysMfULyWn95vZrpJEMBi`.

- **Network:** Solana (`BLhUTPWDfc3H9T3rBuixAgkpysMfULyWn95vZrpJEMBi`)
- **Generated:** 2026-12-07 18:28 UTC
- **Verdict:** EXTREME risk profile — **7/100**

## Narrative

ETH (Ethereum) screens as a EXTREME risk profile with a composite score of 7/100 under the Long-Tail Lens rule set. Key concerns: FDV_RESERVE_MISMATCH: token claims $28,263,579,855 in FDV/market cap but no pool liquidity is observable at all (no pools returned, or every pool reserve is zero/missing).; MISSING_MARKET_DATA: token claims $28,263,579,855 in FDV/market cap but reports zero 24h volume and no 24h price change — no observable trading activity backs the claimed value. This memo is a rule-based screen of CoinGecko data, not financial advice.

## Score breakdown

| Dimension | Score | Notes |
|---|---|---|
| liquidity | 20/100 | No pool liquidity data returned by the API. |
| pool_age | 30/100 | Pool creation date not returned by the API. |
| holder_concentration | 35/100 | Holder distribution not returned by the API. |
| market_activity | 35/100 | Volume/market-cap data incomplete. |
| trust_signals | 60/100 | GeckoTerminal trust score: 48/100. |

## Red flags

- 🚩 FDV_RESERVE_MISMATCH: token claims $28,263,579,855 in FDV/market cap but no pool liquidity is observable at all (no pools returned, or every pool reserve is zero/missing).
- 🚩 MISSING_MARKET_DATA: token claims $28,263,579,855 in FDV/market cap but reports zero 24h volume and no 24h price change — no observable trading activity backs the claimed value.

## Identity & market

- Price: $1,346 (— / 24h)
- Market cap: — · FDV: $28,263,579,855
- 24h volume: $0.00
- Source: `GET /onchain/networks/solana/tokens/{address}`

## Liquidity & top pool

- No pool data returned by the API.
- Source: `GET /onchain/networks/solana/tokens/{address}/pools`

## Holders

- Holder count: —
- Top 10 holders: — of supply
- Source: `GET /onchain/networks/solana/tokens/{address} (holders distribution)`

---
Data provided by [CoinGecko](https://www.coingecko.com) (CoinGecko API).

*Long-Tail Lens is a rule-based screening tool. Scores are computed from the explicit rules in scoring.py over CoinGecko data. This is not financial advice and not a guarantee of safety.*
