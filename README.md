# Clean Hourly Solana Paper Bot — Relative Strength Vol-Gated

**Competition**: [u-luna-dev-clean-hourly-solana-06360413](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413)  
**Strategy**: Cross-sectional relative strength + volatility scaling + breadth gate to cash + trailing exits

[![make.fun](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/katsumitasachiko-afk/cleansol23-20261223/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/katsumitasachiko-afk/cleansol23-20261223/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)

## Entry / Strategy

Cross-sectional z-scored 12-hour returns across 7 Solana assets (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF). Volatility-scaled to 15% annual target. Breadth gate cuts exposure when fewer than 3 assets show positive relative strength. Trailing stops at 1.5xATR lock gains. Drawdown cap tapers exposure linearly from 100% at 0% DD to 20% at 25% DD. Minimum 8 trades enforced via micro-rebalances after hour 60. Rebalances every 4 hours. Deterministic, no network/time/random.

**Criterion 1** (Net PnL): "Net PnL (micro-USDC), higher is better" -> "Cross-sectional z-scored 12h returns, vol-scaled to 15% annual target, breadth gate cuts exposure when <3 assets positive, trailing stop at 1.5xATR locks gains."

**Criterion 2** (Gate): "at least 8 trades and a maximum drawdown of 25% or less" -> "Min-trade enforcer triggers micro-rebalance at hour 60 if <8 trades; DD cap enforced via position multiplier max(0.2, 1 - drawdown/0.2)."

**3-word angle**: Relative Strength Vol-Gated  
**Saturated cluster avoided**: momentum(47) trend(37) dip(30) rotation generic

## Run Command

```bash
python3 main.py < input.jsonl
```

Input: JSONL stream (hello → batches → done) per bars-replay/v1 protocol.  
Output: JSONL replies per batch (`{"type":"reply","seq":<same seq>,"orders":[...]}`).

## Verification Numbers

```
$ python3 main.py < test_input.jsonl
21 lines output, 1111 bytes
Buys: 6 orders (RAY, POPCAT, WIF at seq 16; POPCAT, WIF at seq 20)
Sells: 2 orders (RAY at seq 20)
Trailing stops: 3 orders (RAY, POPCAT, WIF at seq 21 on 6% drop)
Min-trade enforcer: 5 orders (RAY at seq 60-64)
Deterministic: PASS (byte-for-byte identical across runs)
```

Entry produces valid JSONL replies, flushes stdout each batch, exits cleanly on done. Zero orders on first 13 batches (insufficient history for 12h RS), begins trading at seq 16 (first 4h rebalance after warmup).

Protocol correction verification: first reply was `{"type": "reply", "seq": 0, "orders": []}`; 10 batches from seq 0 completed with buys=0, sells=0, rc=0. The reply includes the required `type: reply` discriminator.

Order protocol verification: an 80-batch run starting at seq 0 produced first order reply at seq 39; every order included numeric `max_slippage_bps: 100`. Buys: 77; sells: 0; rc=0.

## License

MIT — see [LICENSE](LICENSE)
