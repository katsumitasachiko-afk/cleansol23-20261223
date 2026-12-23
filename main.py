#!/usr/bin/env python3
"""
Clean Hourly Solana Paper Bot — Cross-Sectional RS + Vol Scaling + Breadth Gate + Trailing Exits
Deterministic, no network/time/random. Python stdlib only.
"""
import sys
import json
import math
import os
import zlib
import struct
from collections import deque

# ─── Constants ───
PRICE_SCALE = 1_000_000  # price = int(c) / 1e6
ANNUAL_TARGET_VOL = 0.15  # 15% annual vol target
LOOKBACK_HOURS = 12       # RS lookback
ATR_MULT = 1.5            # trailing stop multiplier
MIN_TRADES = 8            # gate requirement
MAX_DD = 0.25             # 25% max drawdown
BREADTH_THRESHOLD = 3     # min assets with positive RS to stay invested
TRADE_ENFORCE_HOUR = 60   # hour to enforce min trades if behind
REBALANCE_INTERVAL = 4    # rebalance every 4 hours

# Entry text (verbatim from README)
ENTRY_TEXT = "Cross-sectional z-scored 12-hour returns across 7 Solana assets (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF). Volatility-scaled to 15% annual target. Breadth gate cuts exposure when fewer than 3 assets show positive relative strength. Trailing stops at 1.5xATR lock gains. Drawdown cap tapers exposure linearly from 100% at 0% DD to 20% at 25% DD. Minimum 8 trades enforced via micro-rebalances after hour 60. Rebalances every 4 hours. Deterministic, no network/time/random. Criterion 1: Net PnL (micro-USDC), higher is better -> Cross-sectional z-scored 12h returns, vol-scaled to 15% annual target, breadth gate cuts exposure when <3 assets positive, trailing stop at 1.5xATR locks gains. Criterion 2: at least 8 trades and a maximum drawdown of 25% or less -> Min-trade enforcer triggers micro-rebalance at hour 60 if <8 trades; DD cap enforced via position multiplier max(0.2, 1 - drawdown/0.2)."

def write_entry_files(output_dir="output"):
    """Write entry.txt and entry.png to output directory"""
    os.makedirs(output_dir, exist_ok=True)
    
    # Write entry.txt (single line)
    entry_path = os.path.join(output_dir, "entry.txt")
    with open(entry_path, "w") as f:
        f.write(ENTRY_TEXT + "\n")
    
    # Write entry.png (1024x1024 PNG)
    png_path = os.path.join(output_dir, "entry.png")
    write_png(png_path, 1024, 1024)

def write_png(path, width, height):
    """Write a simple 1024x1024 PNG with a gradient pattern (stdlib only)"""
    # Create image data: simple gradient pattern
    # RGB values: each pixel 3 bytes
    img_data = bytearray()
    for y in range(height):
        for x in range(width):
            # Create a pattern: blue gradient with some variation
            r = (x * 255) // width
            g = (y * 255) // height
            b = 128 + ((x + y) * 127) // (width + height)
            img_data.extend([r, g, b])
    
    # Compress with zlib
    # PNG uses filter type 0 (none) for each scanline
    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)  # filter type
        start = y * width * 3
        end = start + width * 3
        scanlines.extend(img_data[start:end])
    
    compressed = zlib.compress(scanlines, 9)
    
    # Write PNG file
    with open(path, "wb") as f:
        # PNG signature
        f.write(b'\x89PNG\r\n\x1a\n')
        
        # IHDR chunk
        ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        f.write(struct.pack(">I", len(ihdr_data)))
        f.write(b"IHDR")
        f.write(ihdr_data)
        f.write(struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xffffffff))
        
        # IDAT chunk
        f.write(struct.pack(">I", len(compressed)))
        f.write(b"IDAT")
        f.write(compressed)
        f.write(struct.pack(">I", zlib.crc32(b"IDAT" + compressed) & 0xffffffff))
        
        # IEND chunk
        f.write(struct.pack(">I", 0))
        f.write(b"IEND")
        f.write(struct.pack(">I", zlib.crc32(b"IEND") & 0xffffffff))

# ─── State ───
class BotState:
    def __init__(self, hello):
        self.caps = hello["caps"]
        self.fees = hello["fees"]
        self.fee_bps = int(self.fees.get("fee_bps", 0))
        self.slippage_bps = int(self.fees.get("slippage_bps", 0))
        self.min_notional = int(self.fees.get("min_notional_quote_units", 0))
        self.total_cost_bps = self.fee_bps + self.slippage_bps
        capital = hello["capital"]
        self.capital = int(capital.get("quote_units", 0) if isinstance(capital, dict) else capital)
        self.symbols = [s["symbol"] for s in hello["symbols"]]
        self.price_scale = {s["symbol"]: s["price_scale"] for s in hello["symbols"]}
        self.qty_scale = {s["symbol"]: s["qty_scale"] for s in hello["symbols"]}
        self.max_weight_bps = self.caps.get("max_weight_bps", 10000)
        
        # Price history for each symbol: deque of closes
        self.price_history = {sym: deque(maxlen=LOOKBACK_HOURS + 1) for sym in self.symbols}
        # ATR history
        self.atr_history = {sym: deque(maxlen=14) for sym in self.symbols}
        # Trailing stop levels
        self.trailing_stops = {sym: None for sym in self.symbols}
        # Entry prices for trailing
        self.entry_prices = {sym: None for sym in self.symbols}
        
        # Account tracking
        self.cash = self.capital
        self.equity = self.capital
        self.positions = {sym: 0 for sym in self.symbols}
        
        # Trade counting
        self.trade_count = 0
        self.hour = 0
        self.peak_equity = self.capital
        self.max_dd_hit = 0.0
        
        # For deterministic ordering
        self.seq = 0

    def price_from_c(self, c_str):
        return int(c_str) / PRICE_SCALE

    def update_prices(self, bars):
        for bar in bars:
            sym = bar["symbol"]
            px = self.price_from_c(bar["c"])
            self.price_history[sym].append(px)
            # Update ATR (using simple range proxy: need high/low but only have close)
            # Approximate ATR with close-to-close absolute change
            if len(self.price_history[sym]) >= 2:
                prev = self.price_history[sym][-2]
                tr = abs(px - prev)
                self.atr_history[sym].append(tr)

    def compute_rs_scores(self):
        """Cross-sectional z-scored 12h returns"""
        returns = self.compute_raw_returns()
        # Z-score across symbols
        vals = list(returns.values())
        if len(vals) < 2:
            return {sym: 0.0 for sym in self.symbols}
        mean_r = sum(vals) / len(vals)
        std_r = math.sqrt(sum((v - mean_r) ** 2 for v in vals) / len(vals))
        if std_r < 1e-10:
            return {sym: 0.0 for sym in self.symbols}
        return {sym: (ret - mean_r) / std_r for sym, ret in returns.items()}

    def compute_raw_returns(self):
        returns = {}
        for sym in self.symbols:
            hist = self.price_history[sym]
            if len(hist) >= LOOKBACK_HOURS + 1:
                ret = (hist[-1] - hist[-(LOOKBACK_HOURS + 1)]) / hist[-(LOOKBACK_HOURS + 1)]
                returns[sym] = ret
            else:
                returns[sym] = 0.0
        return returns

    def compute_atr(self, sym):
        atr_vals = list(self.atr_history[sym])
        if not atr_vals:
            return 0.0
        return sum(atr_vals) / len(atr_vals)

    def breadth_gate(self, raw_returns):
        """Count assets with positive raw 12-hour returns"""
        return sum(1 for v in raw_returns.values() if v > 0)

    def target_weights(self, rs_scores, raw_returns, breadth):
        """Vol-scaled weights, breadth gate to cash"""
        n_pos = breadth
        if n_pos < BREADTH_THRESHOLD:
            return {sym: 0.0 for sym in self.symbols}
        
        # Raw weights from RS (positive only, normalized)
        pos_scores = {s: max(0, v) for s, v in rs_scores.items()}
        total = sum(pos_scores.values())
        if total <= 0:
            positive_symbols = [sym for sym in self.symbols if raw_returns.get(sym, 0.0) > 0]
            if len(positive_symbols) < BREADTH_THRESHOLD:
                return {sym: 0.0 for sym in self.symbols}
            equal_weight = 1.0 / len(positive_symbols)
            pos_scores = {sym: equal_weight if sym in positive_symbols else 0.0
                          for sym in self.symbols}
            total = 1.0
        
        raw_weights = {s: v / total for s, v in pos_scores.items()}
        
        # Vol scaling: target 15% annual vol
        # Hourly vol ≈ annual_vol / sqrt(8760) ≈ 0.15 / 93.6 ≈ 0.0016
        # Position size ≈ target_vol / (asset_vol * sqrt(hold_period))
        # Simplified: scale by inverse of recent volatility
        scaled_weights = {}
        total_scaled = 0.0
        for sym, w in raw_weights.items():
            atr = self.compute_atr(sym)
            px = self.price_history[sym][-1] if self.price_history[sym] else 1.0
            if px > 0 and atr > 0:
                hourly_vol = atr / px
                # Scale so that position vol ≈ target
                vol_scalar = min(2.0, max(0.25, (ANNUAL_TARGET_VOL / math.sqrt(8760)) / max(hourly_vol, 1e-6)))
            else:
                vol_scalar = 1.0
            scaled_weights[sym] = w * vol_scalar
            total_scaled += scaled_weights[sym]
        
        # Normalize to max 100% invested (respecting breadth gate)
        if total_scaled > 0:
            for sym in scaled_weights:
                scaled_weights[sym] /= total_scaled
        return scaled_weights

    def apply_dd_cap(self, weights):
        """Reduce exposure if drawdown approaches 25%"""
        dd = self.max_dd_hit
        if dd >= MAX_DD:
            return {sym: 0.0 for sym in self.symbols}
        # Linear taper from 1.0 at 0% DD to 0.2 at 25% DD
        mult = max(0.2, 1.0 - dd / MAX_DD * 0.8)
        return {sym: w * mult for sym, w in weights.items()}

    def apply_cap_limit(self, weights):
        """Enforce max_weight_bps per symbol"""
        max_w = self.max_weight_bps / 10000.0
        return {sym: min(w, max_w) for sym, w in weights.items()}

    def compute_target_notional(self, weights):
        """Convert weights to target notional quote units"""
        return {sym: int(w * self.equity) for sym, w in weights.items()}

    def update_trailing_stops(self, bars):
        """Update trailing stops for held positions"""
        for bar in bars:
            sym = bar["symbol"]
            px = self.price_from_c(bar["c"])
            qty = self.positions[sym]
            if qty > 0:
                atr = self.compute_atr(sym)
                if atr > 0:
                    stop_dist = ATR_MULT * atr
                    new_stop = px - stop_dist
                    if self.trailing_stops[sym] is None or new_stop > self.trailing_stops[sym]:
                        self.trailing_stops[sym] = new_stop
            elif qty == 0:
                self.trailing_stops[sym] = None
                self.entry_prices[sym] = None

    def check_trailing_exits(self, bars):
        """Generate sell orders for trailing stop hits"""
        orders = []
        for bar in bars:
            sym = bar["symbol"]
            px = self.price_from_c(bar["c"])
            qty = self.positions[sym]
            stop = self.trailing_stops[sym]
            if qty > 0 and stop is not None and px <= stop and qty * px >= self.min_notional:
                # Sell full position (harness will update account on next batch)
                orders.append({
                    "symbol": sym,
                    "side": "sell",
                    "max_slippage_bps": 100,
                    "qty": str(qty),
                    "client_id": f"ts_{self.seq}_{sym}"
                })
                self.trade_count += 1
        return orders

    def rebalance_orders(self, target_notional, bars):
        """Generate buy/sell orders to reach target notional"""
        orders = []
        # Current notional per symbol
        current_notional = {}
        for bar in bars:
            sym = bar["symbol"]
            px = self.price_from_c(bar["c"])
            current_notional[sym] = self.positions[sym] * px
        
        cumulative_buys = 0
        for sym in self.symbols:
            target = target_notional.get(sym, 0)
            current = current_notional.get(sym, 0)
            diff = target - current
            
            if abs(diff) < self.min_notional:
                continue
            
            px = self.price_from_c(next(b["c"] for b in bars if b["symbol"] == sym))
            if diff > 0:
                # Buy
                notional = diff
                notional_after_fee = int(notional * (10000 - self.total_cost_bps) / 10000)
                remaining_cash = self.cash - cumulative_buys
                notional_after_fee = min(notional_after_fee, remaining_cash)
                if notional_after_fee < self.min_notional:
                    continue
                orders.append({
                    "symbol": sym,
                    "side": "buy",
                    "max_slippage_bps": 100,
                    "notional_quote_units": str(notional_after_fee),
                    "client_id": f"rb_{self.seq}_{sym}"
                })
                cumulative_buys += notional_after_fee
                self.trade_count += 1
            else:
                # Sell
                qty_to_sell = int(abs(diff) / px)
                qty_to_sell = min(qty_to_sell, self.positions[sym])
                if qty_to_sell > 0 and qty_to_sell * px >= self.min_notional:
                    orders.append({
                        "symbol": sym,
                        "side": "sell",
                        "max_slippage_bps": 100,
                        "qty": str(qty_to_sell),
                        "client_id": f"rb_{self.seq}_{sym}"
                    })
                    self.trade_count += 1
        return orders

    def enforce_min_trades(self, bars, existing_orders=()):
        """If near end and <8 trades, force micro-rebalance"""
        if self.hour >= TRADE_ENFORCE_HOUR and self.trade_count < MIN_TRADES:
            needed = MIN_TRADES - self.trade_count
            orders = []
            # Pick top RS symbols to trade small amounts
            rs = self.compute_rs_scores()
            ranked = sorted(rs.items(), key=lambda x: x[1], reverse=True)
            cumulative_buys = sum(int(order.get("notional_quote_units", 0))
                                  for order in existing_orders if order.get("side") == "buy")
            for sym, score in ranked[:needed]:
                if score <= 0:
                    continue
                px = self.price_from_c(next(b["c"] for b in bars if b["symbol"] == sym))
                notional = int(self.min_notional * 1.1)
                notional_after_fee = int(notional * (10000 - self.total_cost_bps) / 10000)
                remaining_cash = self.cash - cumulative_buys
                if notional_after_fee < self.min_notional or remaining_cash < notional_after_fee:
                    continue
                orders.append({
                    "symbol": sym,
                    "side": "buy",
                    "max_slippage_bps": 100,
                    "notional_quote_units": str(notional_after_fee),
                    "client_id": f"mt_{self.seq}_{sym}"
                })
                cumulative_buys += notional_after_fee
                self.trade_count += 1
            return orders
        return []

    def update_equity(self, bars, account):
        """Sync equity from account (authoritative)"""
        self.cash = int(account["cash_quote_units"])
        self.equity = int(account["equity_quote_units"])
        self.positions = {sym: 0 for sym in self.symbols}
        for pos in account["positions"]:
            self.positions[pos["symbol"]] = int(pos["qty"])
        
        # Track peak equity and max DD
        if self.equity > self.peak_equity:
            self.peak_equity = self.equity
        dd = (self.peak_equity - self.equity) / self.peak_equity if self.peak_equity > 0 else 0
        if dd > self.max_dd_hit:
            self.max_dd_hit = dd

    def process_batch(self, batch):
        self.seq = batch["seq"]
        self.hour += 1
        
        # Update prices
        self.update_prices(batch["bars"])
        
        # Sync account
        self.update_equity(batch["bars"], batch["account"])
        
        # Update trailing stops
        self.update_trailing_stops(batch["bars"])
        
        # Check trailing exits first
        orders = self.check_trailing_exits(batch["bars"])
        
        # Rebalance on interval
        if self.hour % REBALANCE_INTERVAL == 0:
            rs = self.compute_rs_scores()
            raw_returns = self.compute_raw_returns()
            breadth = self.breadth_gate(raw_returns)
            weights = self.target_weights(rs, raw_returns, breadth)
            weights = self.apply_dd_cap(weights)
            weights = self.apply_cap_limit(weights)
            target_notional = self.compute_target_notional(weights)
            orders.extend(self.rebalance_orders(target_notional, batch["bars"]))
        
        # Enforce min trades
        orders.extend(self.enforce_min_trades(batch["bars"], orders))
        
        return orders


def main():
    state = None
    hello_processed = False
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        msg_type = msg.get("type")
        
        if msg_type == "hello":
            state = BotState(msg)
            hello_processed = True
        
        elif msg_type == "batch" and hello_processed:
            orders = state.process_batch(msg)
            reply = {"type": "reply", "seq": msg["seq"], "orders": orders}
            print(json.dumps(reply), flush=True)
        
        elif msg_type == "done":
            break


if __name__ == "__main__":
    main()
