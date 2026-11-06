# Week 6 router prototype

The prototype replays an encoder-to-judge cascade from saved **dev** scores. The encoder is
`encoder_norm`; the zero-shot Qwen judge scored the same `encoder_v1` top-5 shortlist, so these
files align. This is a historical baseline prototype, not yet the Gate 4 router for D-028's
hardened encoder.

Run from the repository root:

```sh
python scripts/router_prototype.py
```

It uses the corrected-high dev negative panel, fixes the encoder's 1%-FPR threshold, and sweeps
uncertainty-band widths. Scores above the band auto-alert, scores below it auto-clear, and names in
the band go to the judge. For each width, the judge threshold is set on the routed dev negatives so
the combined system stays at or below the target FPR. It reports attacked and clean recall, FPR,
judge share, judged top-5 pair counts, and precision/alerts under 0.1%, 1%, and 5% illustrative
prevalence scenarios. The output is `data/results/dev_router_prototype.json`.

## Initial dev sweep

| Class-balanced band | Attacked recall | Clean recall | FPR | Judge share at 0.1% / 1% / 5% prevalence | Judge pair evaluations per 1K at 1% prevalence |
|---:|---:|---:|---:|---:|---:|
| 0% (encoder threshold) | 54.7% | 85.6% | 0.99% | 0.03% / 0.03% / 0.03% | 2 |
| 10% | 60.8% | 87.7% | 0.99% | 2.64% / 2.77% / 3.36% | 139 |
| 20% | 63.7% | 87.6% | 0.99% | 5.35% / 5.61% / 6.79% | 281 |
| 30% | 60.1% | 81.3% | 0.99% | 9.96% / 10.32% / 11.93% | 516 |
| 40% | 52.5% | 72.5% | 0.99% | 15.70% / 16.14% / 18.09% | 807 |

At the 1% prevalence scenario, the 20% band adds 9.0 points of attacked recall over encoder-only
and sends about 56 of every 1,000 screened names to the judge (about 281 candidate-pair scores).
These are **development-set fit results**: the band and judge threshold were selected using the
same dev examples being reported, so gains are optimistic and have no confirmatory status. No
production band is selected here.

The Qwen scores are from the `encoder_v1` shortlist. Evaluating a router with the hardened D-028
encoder requires producing a matching top-5 shortlist and judge scores; this prototype does not
run a scorer or read test files. Latency and dollar cost are left unset until the serving benchmark
provides measured path timings and a cost basis. The current Modal serving smoke is only a judge-path
check; it is not the routed latency benchmark.
