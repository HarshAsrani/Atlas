# One-minute Atlas demo — recording outline

**Status:** outline only; no video has been recorded. Use a real proxy-authenticated endpoint response and the saved report. Do not show `.env`, proxy headers, raw OFAC XML, gated OpenSanctions rows, or private review sheets on screen.

| Time | Screen | Voiceover |
|---|---|---|
| 0–10 s | README headline and a simple query/list diagram | “Atlas tests how a sanctions-list name screen handles changed spellings and scripts. The benchmark is generated from one OFAC snapshot and its negative panel was audited.” |
| 10–23 s | Formal Gate 3 and supplemental result callouts | “The frozen three-seed encoder reached 68.4% attacked recall at 1% benchmark FPR. In a later, separate test pass, mmBERT averaged 76.9%, while the Qwen shortlist pipelines reached about 86%.” |
| 23–40 s | Terminal running `make -f Phase3.mk endpoint-demo ENDPOINT_URL="$ATLAS_ENDPOINT_URL"` with a locked dev ID; show the returned active decision, shadow status, and stage times | “The deployed research endpoint keeps the encoder's decision active. Qwen runs as a clearly marked shadow comparison, because its proposed router failed the repeat decision gate.” |
| 40–52 s | [Warm table](../week10/DEPLOYED_MEASUREMENT.md), especially D-028 and routed-band rows at 16 clients | “We measured the same 300 dev names across five L4 paths and client loads. The routed shadow path used Qwen for 76 names, with separate latency and rate-based cost estimates.” |
| 52–60 s | Limits and repository link | “These are research measurements, not live compliance accuracy. Cold starts and independent identity validation remain open; the code, audit trail, and fixed reports document exactly what was measured.” |

Before recording, check the endpoint is available and run one demo request off-camera to avoid waiting through an L4 cold start during the one-minute take. Keep the screen recording truthful: if the cold request is delayed or fails, record later rather than substituting a saved result as live output. Edit the finished clip to at most 60 seconds and verify every spoken number against the [formal](../GATES.md), [supplemental](../week7/SUPPLEMENTAL_CHALLENGERS.md), and [warm endpoint](../week10/DEPLOYED_MEASUREMENT.md) reports.
