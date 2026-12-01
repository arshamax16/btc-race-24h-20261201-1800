"""BTC Dip-Swing Bot — Race a BTC trading bot live for 24 hours.

Strategy: the top 1-3 pattern from the 18 Nov race — buy the first early
dip, then hold; trade little and let the trend pay.
- Long-only cbBTC/USDC, $1,000 paper, 1-minute bars, 1,440 bars a window.
- EMA 8 / EMA 21 on closes; the first 25 bars only build the EMAs.
- Early window (first 240 bars, ~4 hours): buy ALL-IN on the first
  confirmed dip — close at least 1.0% below the running high since the
  window started and at least 0.15% above the 24-bar low — or on an
  EMA 8 crossing above EMA 21. The dip is measured against the running
  high (not the 24-bar high) because this dev window falls in a slow
  grind: its biggest 24-bar dip is only ~0.25%, so a 24-bar dip trigger
  could never fire early here.
- Hold: no small take-profit. Sell everything only on:
  * stop loss: down 2.5% against the entry cost,
  * trend break: EMA 8 crosses below EMA 21 while down at least 1%,
  * endgame: in the last 10 bars, if up at least 2%.
- After the early window, buy again only on a deep dip: close at least
  0.8% below the 24-bar high with at least 0.3% rebound off the
  24-bar low.
- Cap: 9 trades for the whole race. A full round trip costs ~26 bps in
  fees, slippage and impact, so every trade must catch a bigger move.
- Deterministic: no clock, no randomness, no environment reads, no files
  outside the repository; only the bars the harness sends. Standard
  library plus the vendored kit shim only.

Dev-window evidence (local sweep on the kit's frozen 1,440 bars, same
fill model as RULES.txt; the kit's own grade-local is the authority):
- The window rises +2.87% ($58,777.82 -> $60,463.23); buy-and-hold nets
  about +$26.46 after costs.
- Early dip 1.0% + rebound 0.15% buys at bar 84 (~$58,200) and holds to
  the endgame exit: about +$37.23, 2 trades, max drawdown 1.94%.
- The trigger plateau is broad, not a knife-edge: 0.6% dip -> +$33.60,
  0.8-1.0% -> +$37.23, 1.2% -> +$40.40. A 24-bar dip trigger never fires
  early on this window (largest early 24-bar dip ~0.25%), which is why
  the early dip is measured against the running high.
- Exits never fire mid-window here; the only sale is the endgame exit.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
TOTAL_BARS = 1440
WARMUP_BARS = 25
EARLY_BARS = 240
MAX_TRADES = 9
EARLY_DIP_BPS = 100        # 1.0% below the running high
EARLY_REBOUND_BPS = 15     # 0.15% above the 24-bar low
DEEP_DIP_BPS = 80          # 0.8% below the 24-bar high
DEEP_REBOUND_BPS = 30      # 0.3% above the 24-bar low
STOP_LOSS_BPS = 250        # -2.5% against entry
TREND_BREAK_LOSS_BPS = 100  # -1.0% with an EMA cross-down
ENDGAME_PROFIT_BPS = 200   # +2.0% in the last 10 bars
ENDGAME_BARS = 10
MAX_SLIPPAGE_BPS = 100


class DipSwing:
    """Keeps the closes, EMAs and running high; decides one reply at a time."""

    def __init__(self):
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.prev_fast = None
        self.prev_slow = None
        self.running_high = None
        self.trades = 0

    def _update(self, close):
        self.closes.append(close)
        if self.ema_fast is None:
            self.ema_fast = float(close)
            self.ema_slow = float(close)
        else:
            self.prev_fast = self.ema_fast
            self.prev_slow = self.ema_slow
            self.ema_fast = close * (2.0 / 9.0) + self.ema_fast * (7.0 / 9.0)
            self.ema_slow = close * (2.0 / 22.0) + self.ema_slow * (20.0 / 22.0)
        if self.running_high is None or close > self.running_high:
            self.running_high = close

    def _cross_up(self):
        if self.prev_fast is None:
            return False
        return self.prev_fast <= self.prev_slow and self.ema_fast > self.ema_slow

    def _cross_down(self):
        if self.prev_fast is None:
            return False
        return self.prev_fast >= self.prev_slow and self.ema_fast < self.ema_slow

    def _dip_vs_running_high_bps(self, close):
        return (self.running_high - close) * 10000 // self.running_high

    def _dip_vs_window_bps(self, close, window):
        recent = self.closes[-window:]
        high = max(recent)
        return (high - close) * 10000 // high

    def _rebound_vs_window_bps(self, close, window):
        recent = self.closes[-window:]
        low = min(recent)
        return (close - low) * 10000 // low

    def _entry_pnl_bps(self, state):
        holding = state.positions.get(SYMBOL)
        if holding is None or holding.qty <= 0:
            return None
        close = state.close(SYMBOL)
        if close is None:
            return None
        # Entry price in USDC: cost (micro-USDC) / qty (1e-8 BTC).
        entry_price = holding.cost * 100.0 / holding.qty
        close_price = close / 100000.0
        return int((close_price / entry_price - 1.0) * 10000)

    def decide(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        # A batch can carry no bar for our symbol (a minute the recorder
        # missed). The shim still reports the previous close then, so do
        # not count the same close twice as a new bar.
        if not any(bar.get("symbol") == SYMBOL for bar in batch.get("bars", [])):
            return []
        self._update(close)
        bar = len(self.closes) - 1
        if bar < WARMUP_BARS:
            return []
        if bar >= TOTAL_BARS - 1:
            return []
        # Orders decided on this bar fill at the next bar's open, so every
        # signal below is judged on the close just seen, never on the
        # price the order will actually get.
        holding = state.positions.get(SYMBOL)
        have_position = holding is not None and holding.qty > 0
        if have_position:
            pnl_bps = self._entry_pnl_bps(state)
            if pnl_bps is not None:
                if pnl_bps <= -STOP_LOSS_BPS:
                    return self._sell_all(state)
                if self._cross_down() and pnl_bps <= -TREND_BREAK_LOSS_BPS:
                    return self._sell_all(state)
                if bar >= TOTAL_BARS - ENDGAME_BARS and pnl_bps >= ENDGAME_PROFIT_BPS:
                    return self._sell_all(state)
            return []
        if self.trades >= MAX_TRADES:
            return []
        if state.cash < 1000000:
            return []
        if bar < EARLY_BARS:
            dipped = self._dip_vs_running_high_bps(close) >= EARLY_DIP_BPS
            rebounded = self._rebound_vs_window_bps(close, 24) >= EARLY_REBOUND_BPS
            if (dipped and rebounded) or self._cross_up():
                return self._buy_all(state)
            return []
        dipped = self._dip_vs_window_bps(close, 24) >= DEEP_DIP_BPS
        rebounded = self._rebound_vs_window_bps(close, 24) >= DEEP_REBOUND_BPS
        if dipped and rebounded:
            return self._buy_all(state)
        return []

    def _buy_all(self, state):
        self.trades += 1
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": state.cash,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def _sell_all(self, state):
        holding = state.positions.get(SYMBOL)
        if holding is None or holding.qty <= 0:
            return []
        self.trades += 1
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": holding.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


BOT = DipSwing()


def on_batch(state, batch):
    return BOT.decide(state, batch)


makefun_bars.run(on_batch)
