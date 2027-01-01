from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from collections import deque
from datetime import date
from pathlib import Path


def read_prices(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["date"])
    dates, opens, closes = [], [], []
    for row in rows:
        d = date.fromisoformat(row["date"])
        o, c = float(row["open"]), float(row["close"])
        if d >= date.today() or not all(math.isfinite(x) and x > 0 for x in (o, c)):
            continue
        if dates and d <= dates[-1]:
            raise ValueError("Duplicate or unordered dates")
        dates.append(d)
        opens.append(o)
        closes.append(c)
    if len(dates) < 1000:
        raise ValueError("At least 1000 completed daily observations are required")
    return dates, opens, closes


def rolling(close, n):
    means, deviations, highs = [], [], []
    q = deque()
    total = square = 0.0
    for i, x in enumerate(close):
        while q and q[0] < i - n:
            q.popleft()
        highs.append(close[q[0]] if q else x)
        while q and close[q[-1]] <= x:
            q.pop()
        q.append(i)
        total += x
        square += x*x
        if i >= n:
            total -= close[i-n]
            square -= close[i-n]**2
        if i < n-1:
            means.append(float("nan"))
            deviations.append(float("nan"))
        else:
            mean = total/n
            means.append(mean)
            deviations.append(math.sqrt(max(0.0, square/n-mean*mean)))
    return means, deviations, highs


def configurations():
    rng = random.Random(42)
    pools = {
        "ma": [(a, b) for a in range(3, 51) for b in range(55, 251, 5)],
        "momentum": [(n, t/1000) for n in range(5, 251) for t in range(0, 51, 5)],
        "reversion": [(n, z/10) for n in range(10, 151) for z in range(5, 31)],
        "breakout": [(n, t/1000) for n in range(10, 251) for t in range(0, 31, 3)],
    }
    return [(family, a, b) for family, pool in pools.items()
            for a, b in rng.sample(pool, 250)]


def signals(config, close, cache):
    family, a, b = config
    def get(n):
        if n not in cache:
            cache[n] = rolling(close, n)
        return cache[n]
    result = [0] * len(close)
    if family == "ma":
        fast, slow = get(a)[0], get(b)[0]
        for i in range(len(close)):
            result[i] = int(fast[i] > slow[i])
    elif family == "momentum":
        for i in range(a, len(close)):
            result[i] = int(close[i] / close[i-a] - 1 > b)
    elif family == "reversion":
        mean, sd, _ = get(a)
        held = False
        for i, x in enumerate(close):
            if not math.isfinite(mean[i]) or sd[i] == 0:
                held = False
            elif held:
                held = x < mean[i]
            else:
                held = x < mean[i] - b*sd[i]
            result[i] = int(held)
    else:
        high = get(a)[2]
        held = False
        for i in range(a, len(close)):
            if close[i] > high[i] * (1+b):
                held = True
            elif close[i] < sum(close[i-max(2, a//2)+1:i+1])/max(2, a//2):
                held = False
            result[i] = int(held)
    return result


def simulate(signal, opens, start, end, cost):
    # Signal at the previous close, executed at the next open.
    equity = peak = 1.0
    position = trades = 0
    drawdown = 0.0
    returns = []
    for i in range(max(1, start), end-1):
        target = signal[i-1]
        turnover = abs(target-position)
        if target and not position:
            trades += 1
        factor = (1-cost*turnover) * (1 + target*(opens[i+1]/opens[i]-1))
        equity *= factor
        returns.append(factor-1)
        peak = max(peak, equity)
        drawdown = max(drawdown, 1-equity/peak)
        position = target
    if position:
        equity *= 1-cost
        if returns:
            returns[-1] = (1+returns[-1])*(1-cost)-1
        drawdown = max(drawdown, 1-equity/peak)
    sd = statistics.stdev(returns) if len(returns) > 1 else 0
    sharpe = math.sqrt(365)*statistics.mean(returns)/sd if sd else 0.0
    return {"return": equity-1, "max_drawdown": drawdown,
            "sharpe": sharpe, "entries": trades}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--output", default="results")
    parser.add_argument("--cost-bps", type=float, default=10)
    args = parser.parse_args()
    if not 0 <= args.cost_bps < 1000:
        parser.error("cost-bps must be between 0 and 1000")
    dates, opens, close = read_prices(args.csv)
    n = len(close)
    train_end, val_end = int(n*.6), int(n*.8)
    cost = args.cost_bps/10000
    cache, records = {}, []
    configs = configurations()
    for config in configs:
        s = signals(config, close, cache)
        train = simulate(s, opens, 1, train_end, cost)
        val = simulate(s, opens, train_end, val_end, cost)
        records.append((config, train, val))
    # Require sufficient activity in both development periods.
    eligible = [r for r in records if r[1]["entries"] >= 10 and r[2]["entries"] >= 5]
    if not eligible:
        raise ValueError("No configuration meets minimum entry counts")
    def score(record):
        v = record[2]
        return v["sharpe"] - 2*v["max_drawdown"]
    winner = max(eligible, key=score)
    config, train, validation = winner
    test = simulate(signals(config, close, cache), opens, val_end, n, cost)
    benchmark = simulate([1]*n, opens, val_end, n, cost)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    with (output/"development.csv").open("w", newline="", encoding="utf-8") as f:
        fields = ["family", "a", "b"] + [f"{p}_{k}" for p in ("train", "validation")
                                               for k in train]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for cfg, tr, va in records:
            writer.writerow(dict(zip(fields, [*cfg, *tr.values(), *va.values()])))
    summary = {
        "observations": n, "configurations": len(configs), "eligible": len(eligible),
        "date_ranges": {"train": [str(dates[0]), str(dates[train_end-1])],
                        "validation": [str(dates[train_end]), str(dates[val_end-1])],
                        "test": [str(dates[val_end]), str(dates[-1])]},
        "cost_bps_per_side": args.cost_bps, "selected": config,
        "selection": "validation Sharpe minus twice drawdown, minimum 10 train and 5 validation entries",
        "train": train, "validation": validation, "test": test,
        "test_buy_and_hold": benchmark,
    }
    (output/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

