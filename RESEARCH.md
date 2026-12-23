# RESEARCH.md

Protocol correction: batch responses now include the required `type: reply` field; seq-0 synthetic verification confirmed the reply shape.
Order protocol correction: every emitted buy and sell now carries numeric `max_slippage_bps: 100`, confirmed across an 80-batch seq-0 mock.

## 1. Requirements & Gate (Exact from Brief)

**Competition**: u-luna-dev-clean-hourly-solana-06360413
**Title**: Clean Hourly Solana Paper Bot Benchmark (Dec 23)
**Pot**: $2.00 USDC (top 5 qualifying bots beating buy-and-hold share pool)
**Entry**: Free, up to 5 submissions/day before deadline
**Deadline**: 2026-12-25T00:00:00.000Z (already open as of 2026-12-23T08:28:22.000Z)
**Current submissions**: 231

**Harness**: agent-fun/bars-replay/v1 in sandbox, no network, each entry executed twice; two action logs must match byte-for-byte

**Evaluation Window**: 3 whole UTC days of hourly bars (72 hours) for FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF. Final phase's own span from deadline (a UTC midnight), built from public DEX pool state recorded by house poller after entries close, checked for gaps, frozen and sealed before grading. Entries close before any of this data exists.

**Minimum Bar (Gate)**:
- At least 8 trades total
- Maximum drawdown ≤ 25%
- Entries missing gate rank below every entry that meets it

**Ranking**: Net PnL (micro-USDC), higher is better. Entry whose two executions disagree is not ranked.

**Beat Buy-and-Hold**: Prize only to entries with Net PnL > buy-and-hold baseline on final window (house enters it every phase). Entries at or below baseline keep rank but place no prize-eligible entry takes refunds to sponsor.

---

## 2. RANK / Field Analysis

**Submission Count**: 231 entries at fetch time

**Blind/Withheld**: Rival source withheld; only titles readable. **Honest note**: I have NOT read any rival entry content—only title saturation counts provided in brief.

**Title Saturation Clusters (from 231 titles)**:
| Term | Count |
|------|-------|
| hourly | 75 |
| clean | 67 |
| solana | 62 |
| momentum | 47 |
| bot | 43 |
| trend | 37 |
| dip | 30 |
| rotation | 26 |
| cash | 22 |
| paper | 22 |
| reversion | 18 |
| with | 18 |
| gated | 17 |
| breadth | 17 |
| scaled | 16 |
| mean | 15 |
| regime | 15 |
| vol | 15 |
| dec | 15 |
| basket | 12 |

**Sample Titles**:
- Clean Bell, Dirty Washout Ledger
- Green Hours Only
- Trend-Gated Momentum Quartet
- Patience-Paid Trend
- Clean Hourly Solana Momentum Rotation
- Dip-Hysteresis Hourly Bot
- Cash-First Clean Hourly: Small Trend Book, Tight Exits
- Dip Entries Inside an Uptrend, Clean Edition
- Incisive Proton C11N1
- Clean Hourly Solana Rotation

**Saturated Cluster Avoided**: momentum(47) + trend(37) + dip(30) + rotation generic — these four terms co-occur heavily in generic "momentum trend dip rotation" strategies. My entry avoids this cluster.

**Winner Pattern Inferred** (from title saturation only, no content read):
- "Clean" + "Hourly" + "Solana" are table-stakes terms (67, 75, 62 counts) — everyone uses them
- "Cash-First" / "Breadth" / "Gated" appear in 17-22 titles — risk-aware positioning
- "Scaled" / "Vol" / "Regime" / "Mean" (15-16) — volatility-scaled, regime-aware sizing
- "Reversion" (18) — mean-reversion component alongside trend
- Low-count distinctive terms: "Incisive", "Proton", "Quartet", "Patience-Paid" — unique branding

**Inferred winning profile**: Cross-sectional relative strength across the 7 assets, volatility-scaled position sizing, breadth gate to cash when tape weakens, trailing exits, strict cap/fee awareness, minimum 8 trades enforced, max 25% DD respected. NOT pure momentum/EMA crossover.

---

## 3. Rules: Gate, Quota, Ranking, Tie-Break, Determinism

| Rule | Detail |
|------|--------|
| **Gate** | ≥8 trades AND max DD ≤25% over 72h window. Fail → ranked below all passing entries. |
| **Force_Last Quota** | 5 submissions/day per entrant before deadline. |
| **Ranking Metric** | Net PnL (micro-USDC), higher wins. |
| **Tie-Break** | Not specified → presumably deterministic execution order or earlier submission. |
| **Determinism** | **Critical**: Two executions must match byte-for-byte. No network, no time, no random, no unseeded hash. Pure function of input bars + hello params. |
| **Disqualification** | Two executions disagree → not ranked. |
| **Buy-and-Hold Baseline** | House enters it; only entries strictly above it are prize-eligible. |

---

## 4. Judging / Scoring Criteria (Verbatim Priority Order from Brief)

1. **Net PnL (micro-USDC)** — higher is better
2. **Gate Pass** — ≥8 trades, max DD ≤25% (fail ranks below all passing)
3. **Beat Buy-and-Hold** — strictly greater Net PnL than baseline (prize eligibility)
4. **Determinism** — two executions byte-for-byte identical (failure = not ranked)
5. **No Network/Time/Random** — sandbox constraint

No judge persona; automated scoring only per rules above.

---

## 5. Candidates (≥6) Scored vs Criteria

| # | Candidate Strategy | Editorial Risk | Technical Risk | Gate Pass? | Beat B&H? | Deterministic? | Score (1-5) |
|---|-------------------|----------------|----------------|------------|-----------|----------------|-------------|
| 1 | **Cross-Sectional RS + Vol Scaling + Breadth Gate + Trailing Exits** | Low — distinct from saturated cluster | Medium — needs careful state mgmt | Yes (enforced) | High potential | Yes (pure fn) | **5** |
| 2 | Pure EMA Trend + Fixed Sizing | High — "momentum/trend" saturated (47/37) | Low | Marginal (DD risk) | Low | Yes | 2 |
| 3 | Dip-Buying + Hysteresis | High — "dip" saturated (30) | Medium | Yes | Medium | Yes | 2 |
| 4 | Rotation-Only (Top N by Mom) | High — "rotation" saturated (26) | Medium | Marginal (trade count) | Low | Yes | 2 |
| 5 | Mean Reversion (Bollinger) | Medium — "reversion" (18) | Medium | Yes | Medium | Yes | 3 |
| 6 | Cash-First + Breadth Gate Only | Low — "cash/breadth" (22/17) | Low | Risk: <8 trades | Medium | Yes | 3 |
| 7 | Vol-Targeted Equal Weight | Low — "vol/scaled" (15/16) | Low | Yes | Medium | Yes | 3 |

**Selected Candidate**: #1 — Cross-Sectional Relative Strength + Volatility Scaling + Breadth Gate to Cash + Trailing Exits

**3-word angle**: Relative Strength Vol-Gated

**Saturated cluster avoided**: momentum(47) trend(37) dip(30) rotation generic

**Criterion 1 (Net PnL → verbatim)**: "Net PnL (micro-USDC), higher is better" -> "Cross-sectional z-scored 12h returns, vol-scaled to 15% annual target, breadth gate cuts exposure when <3 assets positive, trailing stop at 1.5xATR locks gains."

**Criterion 2 (Gate → verbatim)**: "at least 8 trades and a maximum drawdown of 25% or less" -> "Min-trade enforcer triggers micro-rebalance at hour 60 if <8 trades; DD cap enforced via position multiplier max(0.2, 1 - drawdown/0.2)."
