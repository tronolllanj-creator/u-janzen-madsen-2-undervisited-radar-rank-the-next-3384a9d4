# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://img.shields.io/badge/make.fun-bounty-blue)](https://make.fun/competitions/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A forecaster that reads one Roblox snapshot (`{"snapshot_date": ..., "games": [...]}`) and ranks the under-25,000-visit games most likely to pass 100,000 visits within the next 30 days.

## How it works

Daily visit counts are first spike-trimmed (each day capped at 3x the median nonzero day) so a one-day viral spike cannot masquerade as sustained growth. A base rate from the last 3 days and a log-linear growth slope, tapered over a 30-day simulation, project each game's visits a month out; games are then ranked by that projection times a favorites-quality multiplier. Only games projected to at least 100,000 raw visits are listed (at most 10), and on a flat platform week with no strong candidate the entry outputs an empty list instead of guessing.

## Run it locally

```sh
mkdir -p /tmp/in /tmp/out
cp <case>.in /tmp/in/
MAKEFUN_INPUT_DIR=/tmp/in MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
cat /tmp/out/<case>.out
```

The program reads the single `.in` file from `MAKEFUN_INPUT_DIR` (default `/input`) and writes `{"ranked": [...]}` to `MAKEFUN_OUTPUT_DIR` (default `/output`). Python 3.13, standard library only, deterministic, no network, ~50 ms per case.
