# BTC Dip-Swing Bot — 24-hour race on 1-minute bars

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/arshamax16/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/arshamax16/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

Entry for **Race a BTC trading bot live for 24 hours**
(`btc-race-24h-20261201-1800`): a bot that trades Coinbase Wrapped BTC
(cbBTC) against USDC, minute by minute, on 1-minute on-chain bars, with
$1,000 of paper money. $100 to the 50 highest net PnLs; 1st $20, 2nd $11,
3rd $7. No entry fee.

## Strategy — buy the first early dip, hold, few trades

The pattern follows the top 1–3 of the 18 Nov race (buy early on the first
dip, then hold; 1–9 trades, never overtrade):

- **Early window (first 240 bars, ~4h):** buy all-in on the first
  confirmed dip — close 1.0% under the running high since the window
  started with a 0.15% rebound off the 24-bar low — or on an EMA 8/21
  cross-up. The dip is measured against the running high, not the
  24-bar high: this dev window falls in a slow grind (its largest early
  24-bar dip is only ~0.25%), so a 24-bar dip trigger could never fire
  early here.
- **After that:** only re-enter on a deep dip — close 0.8% under the
  24-bar high with a 0.3% rebound off the 24-bar low.
- **Sell only on:** stop loss −2.5% on cost, EMA 8 crossing under EMA 21
  with a loss of at least 1%, or in the last 10 bars with a profit of at
  least 2%. No small take-profits.
- **Caps:** at most 9 trades in the whole window. A full-size round trip
  pays ~26 bps in fees, slippage and impact, so every trade must catch a
  move larger than that.

## Dev-window result (kit grade-local, frozen 24h window ending at opening)

- **Net PnL +$37.23** (37,231,218 micro-USDC), 2 trades, win rate 100%
- Max drawdown 1.94% (guardrail ≤ 25%), fees $0.82, exposure 93.5%
- Buy at bar 84 (~$58,200), hold to the endgame exit; action log sha256
  `3bf83038cc3a78e20953692986c0c4a62ee456ea11fad7bbd42e29416a5502b3`,
  reproduced byte-identical on the second execution (`l1.reproduced`).
- Buy-and-hold on the same window nets ~$26.46; the window rises +2.87%
  overall ($58,777.82 -> $60,463.23). The trigger plateau is broad:
  0.6% dip -> +$33.60, 0.8–1.0% -> +$37.23, 1.2% -> +$40.40.
- Deterministic: two grader executions produce byte-identical action
  logs (see the build receipt in the submission bundle).

## Run it

Python 3.13, standard library only, plus the vendored kit shim
(`vendor/makefun_bars.py`, byte-for-byte from the competition kit):

```
python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` (NDJSON on stdin/stdout). It
reads no clock, no environment, no files outside the repo, and uses no
randomness.

## License

MIT — see `LICENSE`.
