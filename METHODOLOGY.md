# Methodology

Every number NexVest shows is either computed, disclosed or labelled as
unavailable. This document explains how each one is produced.

## Scenario forecast

Probabilities answer: *within the disclosed return sample, how often did a
20-session window end up ≥ 5% up, within ±5%, or ≥ 5% down?*

- Returns are daily close-to-close changes from the case sample: the fixed
  synthetic array for the demo issuer, or the observed daily closes for a live
  issuer.
- Overlapping 20-observation windows are compounded, and the three buckets are
  counted. The middle bucket is the complement, so probabilities always sum to
  exactly 1.
- A forecast is time-stamped and stored before any outcome. `data_mode` and
  `sample_description` state which series was used.
- The Brier score for a recorded outcome is the sum of squared differences
  between the three probabilities and the observed one-hot outcome; lower is
  better.

This is a frequency description, **not** a prediction of future returns.
Overlapping windows are not independent observations.

## Market Shock round

A shock applies an explicit per-session shift to the same return sample (the
named scenarios have fixed shifts; severity scales them ×0.5 / ×1 / ×1.75) and
recomputes the forecast. The previous forecast is never overwritten: a new record
is appended. The brief reports the probability change, a one-day historical
value-at-risk for the current paper exposure, and a no-automatic-trade
recommendation. The "surprise" round draws a scenario at random, the way a judge
would.

## Historical value-at-risk

VaR is the empirical lower tail of the return sample: the nearest-rank
`1 - confidence` percentile (95% by default), converted to rupees for the
invested amount. It makes no normal-distribution assumption and uses no future
data. It is a historical estimate, not a guarantee - fat tails are real.

## Price-derived evidence (live issuers)

For a live symbol NexVest retrieves daily closes and computes: last price, day
change, 1- and 6-month momentum, 50-session average, annualised volatility
(standard deviation of daily returns × √252), maximum peak-to-trough drawdown and
window range. No fundamental, filing or news claim is made. The packet includes
an explicit "missing fundamentals" record instead.

## Claims ledger

Each specialist finding is one claim. A claim is *cited* only when at least one
of its referenced evidence IDs exists in the case record. Dangling references are
counted per claim, so coverage cannot be inflated by citing IDs that do not
exist.

## Manipulation firewall

A transparent set of weighted regex rules (listed in
`backend/app/verification/manipulation.py`) scores prompt-injection attempts,
role hijacking, guaranteed returns, unverifiable insider authority, pump
language, urgency, absolute price certainty and hidden/direction-flipping
Unicode. Scores are capped at 100: ≥ 60 REJECT, ≥ 30 QUARANTINE, otherwise
ACCEPT. ACCEPT only means no known pattern matched - it is not a truth check.

## Paper portfolio

Starting capital, cash, holdings and append-only marks are stored in the
database. Risk limits are enforced before every paper buy: maximum single
position, cash-reserve floor, and the max-drawdown trigger (drawdown measured
from recorded marks). One shared assessment powers both the dry-run
`/api/portfolio/risk-check` and execution, so a preview cannot disagree with the
trade. No order is ever routed to a broker.

## Rumour DNA

A fictional repeated-claim scenario is scored on observable indicators:
near-identical wording, publication burst, missing origin, missing independent
corroboration, and absence of an official disclosure. The score is a prompt for
verification, not evidence of coordination or falsity.
