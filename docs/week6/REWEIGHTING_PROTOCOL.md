# Week 6 base-rate and reweighting protocol

The dev recall set and negative panel are sampled for evaluation power, not at deployment
prevalence. Their ratio must not be described as a real-world match rate. Report the router at
0.1%, 1%, and 5% positive prevalence as illustrative scenarios unless a deployment estimate is
available.

## Operating metrics

For an operating point with true-positive rate `TPR`, false-positive rate `FPR`, and deployment
prevalence `pi`:

```text
precision = TPR * pi / (TPR * pi + FPR * (1 - pi))
alerts per 10,000 = 10,000 * (TPR * pi + FPR * (1 - pi))
judge share = pi * routed-positive-rate + (1 - pi) * routed-negative-rate
```

These formulas change precision, alerts, and router load as prevalence changes; they do not change
the measured class-conditional TPR/FPR. Keep the recall-at-1%-FPR comparison on the corrected-high
dev panel as the fixed operating point. Select thresholds on dev only.

For the current 20% band prototype, at 1% prevalence, dev estimates are 63.7% attacked recall,
0.99% FPR, 39.4% precision, 162 alerts per 10,000, and a 5.61% judge share (281 judge-pair
evaluations per 1,000 names). At 0.1% prevalence, precision is 6.1% and the alert volume is 105 per
10,000; at 5%, precision is 77.2% and the alert volume is 412 per 10,000. These use a dev-tuned
router and are illustrative, not deployment forecasts.

## Cost and latency accounting

The encoder runs on every query. If `C_E` is the encoder cost per 1,000 queries and `C_J` is the
measured cost of one routed judge query (five candidate-pair scores), then:

```text
blended cost per 1,000 = C_E + 1,000 * judge_share * C_J
```

Report judge queries and candidate-pair evaluations even when a trustworthy dollar estimate is not
available. Fill `C_E` and `C_J` from measured path throughput and the current Modal rate; do not
infer them from parameter count or training duration.

Keep the encoder warm p99, warm judge p50/p99, and cold start as separate measurements per D-001.
For routed requests, report the encoder and judge path timings separately; do not call their summed
p99s the measured end-to-end p99.

## Prior correction limits

Do not apply a logit prior shift directly to raw cosine similarity or uncalibrated judge log-odds.
If a calibrated posterior is later needed under prior-probability shift, first fit a monotone
calibrator per layer using out-of-fold training-entity scores (D-015), then adjust calibrated log
odds:

```text
logit(p_deploy) = logit(p_calibrated) + logit(pi_deploy) - logit(pi_calibration)
```

That adjustment assumes class-conditional score distributions are stable. Check that assumption on
dev and report it; it does not replace threshold selection at the chosen FPR. Importance weighting
of training examples is a separate training change and requires its own frozen configuration and
decision entry. The current prototype performs no model-score calibration or training reweighting.
