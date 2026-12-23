# Data

The benchmark uses the 2026-10-15 US Treasury OFAC enhanced SDN snapshot, stored in Git LFS at `raw/treasury/sdn_enhanced.xml`. Its SHA-256 is `50eab89b83c0c9dc2e8344792562f77bfe69c88a212b571d7ce43443de456fe1`. The legacy OFAC CSVs are retained as source cross-checks; the XML is the benchmark seed source.

`split/` information is in `splits/`; generated query pairs and attacks are in `pairs/`, training triplets in `train/`, owner-reviewed panel material in `audit/`, and frozen scores and aggregate reports in `results/`. Gated external data, private reviews, and release staging live under ignored `private/` and are not part of the release.

See the [white paper](../WHITE_PAPER.md) for construction, audit limitations, and attribution; see [reproduction](../REPRODUCE.md) for verification. The license for Atlas-generated material is in [LICENSE.md](LICENSE.md). Neither the snapshot nor generated examples are suitable for real compliance decisions.
