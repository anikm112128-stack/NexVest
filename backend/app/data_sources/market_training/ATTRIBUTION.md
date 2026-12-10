# Indian market training data

**Source:** [Finance-broski/pit-data-sample](https://github.com/Finance-broski/pit-data-sample)
**License:** [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
**Dataset revision:** `2bfc0364ebc0f1323bb3fff19174535aac3cc4c2`
**Retrieved:** 2026-12-10

The three CSV files in this directory are the repository's `/sample_data` files, retained with attribution. The price sample has 359,852 daily observations across 99 symbols from 2010-06-10 through 2026-06-10. It includes corporate-action-adjusted `tr_close` values. The point-in-time universe file lists 3,838 names, including active and inactive securities. The as-reported fundamentals sample contains 417 quarterly observations across 17 symbols and records both period end and announcement date.

The source describes its data as derived from public exchange filings. It documents that rights and capital-reduction events are excluded from the sample's total-return reconstruction and that delivery percentage is unavailable before 2021-06-07. The 99-symbol price panel is a sample, not the complete NSE/BSE universe. The sample's most recent price observation is stale for current-market forecasting as of this retrieval date.

NexVest's `nse_return_model.json` is a derived model artifact. It uses lagged returns, realized volatility, and drawdown features from `tr_close`; it predicts the next 20-session total-return bucket. Its chronological test is separate from model fitting and regularization selection. Forecast probabilities are not calibrated and are not a current-market feed.
