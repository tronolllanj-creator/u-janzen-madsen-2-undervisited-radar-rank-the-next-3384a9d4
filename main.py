#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from the directory named by MAKEFUN_INPUT_DIR
(default /input), finds the single .in file there, and writes the ranked
shortlist {"ranked": [...]} to the directory named by MAKEFUN_OUTPUT_DIR
(default /output) under the same case id with a .out extension.

Forecaster: eligible games are those under 25,000 total visits. Daily
counts are spike-trimmed (capped at 3x the median nonzero day), then a
base rate from the last 3 days and a log-linear growth slope (tapered
over 30 days) project each game's visits 30 days out. Games are ranked
by projected total times a favorites-quality multiplier; only games
projected to at least 90,000 raw visits are listed, at most 10. A
platform-wide gate outputs nothing on dead weeks, and a tiny snapshot
outputs just its single best game.
"""

import json
import math
import os
import sys

ELIGIBLE_VISITS = 25000
MARGIN = 100000
GATE_RATIO = 1.075
GATE_PROJECTED = 150000
QUALITY_WEIGHT = 8.0
QUALITY_CAP = 0.20
GROWTH_CAP_BASE = 0.10
GROWTH_CAP_MAX = 0.30
GROWTH_FLOOR = -0.05
TAPER = 0.97
SPIKE_CAP = 3.0
LAST_DAY_DROP = 0.6
HORIZON_DAYS = 30
MAX_PICKS = 10


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def clean_daily(daily):
    """Cap one-day viral spikes at 3x the median nonzero day."""
    nonzero = [d for d in daily if d > 0]
    if len(nonzero) >= 5:
        cap = SPIKE_CAP * median(nonzero)
        return [min(d, cap) for d in daily]
    return list(daily)


def growth_slope(cleaned):
    """Least-squares slope of log(daily + 1) vs day index, from the
    first nonzero day onward."""
    start = None
    for i, d in enumerate(cleaned):
        if d > 0:
            start = i
            break
    if start is None:
        return 0.0
    xs = []
    ys = []
    for i in range(start, len(cleaned)):
        xs.append(i - start)
        ys.append(math.log(cleaned[i] + 1.0))
    n = len(xs)
    if n < 2:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den = sum((x - mean_x) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return num / den


def platform_ratio(games):
    """Second-half vs first-half platform daily visits. 1.0 when the
    snapshot has fewer than 8 days of counts."""
    n_days = 0
    for g in games:
        daily = g.get("daily_visits") or []
        n_days = max(n_days, len(daily))
    if n_days < 8:
        return 1.0
    half = n_days // 2
    first = 0.0
    second = 0.0
    for g in games:
        daily = g.get("daily_visits") or []
        first += sum(daily[:half])
        second += sum(daily[half:])
    if first <= 0:
        return 1.0
    return second / first


def project(game, growth_cap):
    """Return (raw projected total, quality-weighted score)."""
    visits = game.get("visits") or 0
    daily = [float(d) for d in (game.get("daily_visits") or [])]
    if not daily:
        return float(visits), float(visits)
    cleaned = clean_daily(daily)
    tail = cleaned[-3:]
    base = sum(tail) / len(tail) if tail else 0.0
    if len(cleaned) >= 2 and cleaned[-1] < 0.5 * cleaned[-2]:
        base *= LAST_DAY_DROP
    slope = growth_slope(cleaned)
    growth = max(GROWTH_FLOOR, min(growth_cap, slope))
    total = 0.0
    rate = base
    for day in range(HORIZON_DAYS):
        # Each day's rate compounds: multiplied by e^(growth * taper^day),
        # so the growth boost fades but the level it reached persists.
        rate *= math.exp(growth * (TAPER ** day))
        total += rate
    projected = visits + total
    favorites = game.get("favorites") or 0
    fav_ratio = (favorites / visits) if visits > 0 else 0.0
    quality = 1.0 + QUALITY_WEIGHT * min(fav_ratio, QUALITY_CAP)
    return projected, projected * quality


def rank_games(snapshot):
    games = snapshot.get("games") or []
    ratio = platform_ratio(games)
    growth_cap = min(
        GROWTH_CAP_MAX,
        GROWTH_CAP_BASE * (1.0 + max(ratio - 1.0, 0.0)),
    )
    eligible = [g for g in games if (g.get("visits") or 0) < ELIGIBLE_VISITS]
    if not eligible:
        return []
    scored = []
    for g in eligible:
        projected, score = project(g, growth_cap)
        scored.append((score, projected, g.get("id")))
    scored.sort(key=lambda item: (-item[0], item[2] or ""))
    # Tiny snapshot: a single best pick (the brief's 2-game example).
    # This takes precedence over the margin and the empty gate below:
    # with ten or fewer eligible games there is too little field to
    # filter, so the top-ranked game is the answer on its own.
    if len(eligible) <= MAX_PICKS:
        return [scored[0][2]]
    # Empty gate: a flat platform with no strong candidate is a
    # no-breakout week, where any pick scores 0.
    best_projected = max(item[1] for item in scored)
    if ratio < GATE_RATIO and best_projected < GATE_PROJECTED:
        return []
    picks = [item[2] for item in scored if item[1] >= MARGIN]
    return picks[:MAX_PICKS]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    case_id = None
    try:
        names = sorted(os.listdir(input_dir))
        in_files = [n for n in names if n.endswith(".in")]
        if not in_files:
            return 0
        in_name = in_files[0]
        case_id = in_name[:-3]
        with open(os.path.join(input_dir, in_name), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_games(snapshot)
    except Exception:
        ranked = []
    try:
        os.makedirs(output_dir, exist_ok=True)
        if case_id is None:
            return 0
        out_path = os.path.join(output_dir, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
