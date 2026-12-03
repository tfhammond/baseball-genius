The synthetic batting CSV contains a traded player with a 4 TB / 4 AB pooled result and a walk-only player. The game, inning and pitch ledgers in test_samples.py are also synthetic.

The Lahman fixture contains the two 2025 Harrison Bader rows from the full Rdatasets Batting CSV, including original row names. Its source receipt has SHA-256 `a4083e2d4bacf411c352686fd7c0696eaa4bc8719b718db5e9c45ac90fd95b35` in documentation/ingestion/manifests/inputs.json. The independent full-source verifier selects the same two records.
