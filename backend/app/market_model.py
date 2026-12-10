"""Point-in-time NSE/BSE return classifier trained from the attributed sample."""

import csv
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from functools import lru_cache
from math import isfinite, log
from pathlib import Path
from uuid import uuid4

import numpy as np

DATA_DIR = Path(__file__).resolve().parent / "data_sources" / "market_training"
PRICE_PATH = DATA_DIR / "prices_sample.csv"
MODEL_PATH = DATA_DIR / "nse_return_model.json"
DATASET_URL = "https://github.com/Finance-broski/pit-data-sample"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
SOURCE_NAME = "Finance-broski point-in-time NSE/BSE sample · CC BY 4.0"
MODEL_VERSION = "nse_pit_multinomial_logit_v1"
FEATURE_NAMES = ("return_1d", "return_5d", "return_20d", "return_60d", "volatility_20d", "volatility_60d", "drawdown_60d")
CLASSES = ("down_5", "range_5", "up_5")
HORIZON_DAYS = 20
RETURN_BAND = 0.05
MAX_DATA_AGE_DAYS = 10
SAMPLE_STRIDE_SESSIONS = 5


@lru_cache(maxsize=1)
def _read_price_panel(path: Path = PRICE_PATH) -> dict[str, tuple[list[str], np.ndarray]]:
    if not path.exists():
        return {}
    grouped: dict[str, list[tuple[str, float]]] = defaultdict(list)
    with path.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            try:
                close = float(row["tr_close"])
                day = row["date"]
                date.fromisoformat(day)
            except (ValueError, KeyError):
                continue
            if close > 0 and isfinite(close):
                grouped[row["symbol"].strip().upper()].append((day, close))
    panel = {}
    for symbol, observations in grouped.items():
        observations.sort(key=lambda row: row[0])
        deduplicated = {day: close for day, close in observations}
        ordered = sorted(deduplicated.items())
        panel[symbol] = ([row[0] for row in ordered], np.asarray([row[1] for row in ordered], dtype=float))
    return panel


def _examples(panel: dict[str, tuple[list[str], np.ndarray]]):
    features, labels, issue_dates, outcome_dates, symbols = [], [], [], [], []
    for symbol, (dates, prices) in panel.items():
        if len(prices) <= 60 + HORIZON_DAYS:
            continue
        log_returns = np.diff(np.log(prices))
        indices = np.arange(60, len(prices) - HORIZON_DAYS, SAMPLE_STRIDE_SESSIONS)
        return_sum = np.concatenate(([0.0], np.cumsum(log_returns)))
        return_square_sum = np.concatenate(([0.0], np.cumsum(log_returns ** 2)))

        def rolling_volatility(window: int, idx=indices, total_returns=return_sum, total_squares=return_square_sum) -> np.ndarray:
            total = total_returns[idx] - total_returns[idx - window]
            squared = total_squares[idx] - total_squares[idx - window]
            variance = (squared - total ** 2 / window) / (window - 1)
            return np.sqrt(np.maximum(variance, 0.0))

        rolling_high = np.lib.stride_tricks.sliding_window_view(prices, 61)[indices - 60].max(axis=1)
        forward_returns = prices[indices + HORIZON_DAYS] / prices[indices] - 1.0
        symbol_features = np.column_stack((
            np.log(prices[indices] / prices[indices - 1]),
            np.log(prices[indices] / prices[indices - 5]),
            np.log(prices[indices] / prices[indices - 20]),
            np.log(prices[indices] / prices[indices - 60]),
            rolling_volatility(20),
            rolling_volatility(60),
            prices[indices] / rolling_high - 1.0,
        ))
        features.append(symbol_features)
        labels.append(np.where(forward_returns < -RETURN_BAND, 0, np.where(forward_returns > RETURN_BAND, 2, 1)))
        issue_dates.append(np.asarray(dates, dtype="U10")[indices])
        outcome_dates.append(np.asarray(dates, dtype="U10")[indices + HORIZON_DAYS])
        symbols.append(np.full(len(indices), symbol, dtype="U32"))
    return (np.concatenate(features), np.concatenate(labels), np.concatenate(issue_dates),
            np.concatenate(outcome_dates), np.concatenate(symbols))


def _softmax(scores: np.ndarray) -> np.ndarray:
    shifted = scores - np.max(scores, axis=1, keepdims=True)
    values = np.exp(np.clip(shifted, -40, 40))
    return values / values.sum(axis=1, keepdims=True)


def _fit(features: np.ndarray, labels: np.ndarray, regularization: float, max_iter: int = 140):
    mean = features.mean(axis=0)
    scale = features.std(axis=0)
    scale[scale < 1e-9] = 1.0
    standardized = np.clip((features - mean) / scale, -8, 8)
    design = np.column_stack((np.ones(len(standardized)), standardized))
    targets = np.eye(len(CLASSES), dtype=float)[labels]
    weights = np.zeros((design.shape[1], len(CLASSES)), dtype=float)
    penalty = np.ones(design.shape[1], dtype=float)
    penalty[0] = 0.0
    learning_rate = 0.18
    for _ in range(max_iter):
        probabilities = _softmax(design @ weights)
        gradient = (design.T @ (probabilities - targets)) / len(design)
        gradient += regularization * penalty[:, None] * weights
        weights -= learning_rate * gradient
    return {"mean": mean, "scale": scale, "weights": weights}


def _predict(features: np.ndarray, model: dict) -> np.ndarray:
    standardized = np.clip((features - model["mean"]) / model["scale"], -8, 8)
    design = np.column_stack((np.ones(len(standardized)), standardized))
    return _softmax(design @ model["weights"])


def _metrics(labels: np.ndarray, probabilities: np.ndarray, training_prior: np.ndarray) -> dict:
    if len(labels) == 0:
        return {"samples": 0, "accuracy": None, "baseline_accuracy": None, "brier": None, "baseline_brier": None, "log_loss": None}
    targets = np.eye(len(CLASSES), dtype=float)[labels]
    baseline = np.tile(training_prior, (len(labels), 1))
    chosen = np.clip(probabilities[np.arange(len(labels)), labels], 1e-12, 1.0)
    return {
        "samples": int(len(labels)),
        "accuracy": round(float(np.mean(np.argmax(probabilities, axis=1) == labels)), 6),
        "baseline_accuracy": round(float(np.mean(np.argmax(baseline, axis=1) == labels)), 6),
        "brier": round(float(np.mean(np.sum((probabilities - targets) ** 2, axis=1))), 6),
        "baseline_brier": round(float(np.mean(np.sum((baseline - targets) ** 2, axis=1))), 6),
        "log_loss": round(float(-np.mean(np.log(chosen))), 6),
    }


def train_and_save_model() -> dict:
    panel = _read_price_panel()
    if not panel:
        raise FileNotFoundError(f"Point-in-time price sample is missing: {PRICE_PATH}")
    features, labels, issue_dates, outcome_dates, symbols = _examples(panel)
    train_mask = outcome_dates <= "2020-12-31"
    validation_mask = (issue_dates >= "2021-01-01") & (outcome_dates <= "2022-12-31")
    test_mask = (issue_dates >= "2023-01-01") & (outcome_dates <= max(day for dates, _ in panel.values() for day in dates))
    if min(int(train_mask.sum()), int(validation_mask.sum()), int(test_mask.sum())) == 0:
        raise ValueError("The point-in-time sample does not provide examples for each chronological split.")

    # Select regularization using 2021–2022 only; keep 2023 onward untouched for evaluation.
    train_x, train_y = features[train_mask], labels[train_mask]
    train_prior = np.bincount(train_y, minlength=len(CLASSES)).astype(float) / len(train_y)
    candidates = []
    for regularization in (0.01, 0.1, 1.0):
        candidate = _fit(train_x, train_y, regularization)
        validation_probabilities = _predict(features[validation_mask], candidate)
        candidates.append((_metrics(labels[validation_mask], validation_probabilities, train_prior)["brier"], regularization))
    selected_regularization = min(candidates)[1]

    development_mask = train_mask | validation_mask
    development_prior = np.bincount(labels[development_mask], minlength=len(CLASSES)).astype(float) / int(development_mask.sum())
    evaluation_model = _fit(features[development_mask], labels[development_mask], selected_regularization)
    test_probabilities = _predict(features[test_mask], evaluation_model)
    test_metrics = _metrics(labels[test_mask], test_probabilities, development_prior)

    # Refit deployment coefficients using every label whose 20-session outcome is observed.
    deployment = _fit(features, labels, selected_regularization)
    last_observation = max(day for dates, _ in panel.values() for day in dates)
    card = {
        "model": MODEL_VERSION,
        "target": "20-session total-return outcome: below -5%, within ±5%, or above +5%",
        "classes": list(CLASSES),
        "features": list(FEATURE_NAMES),
        "horizon_sessions": HORIZON_DAYS,
        "return_band_pct": RETURN_BAND * 100,
        "regularization": selected_regularization,
        "fit_method": "multinomial logistic regression · NumPy full-batch gradient descent",
        "training_sample_count": int(len(labels)),
        "training_ticker_count": int(len(set(symbols.tolist()))),
        "sampling_stride_sessions": SAMPLE_STRIDE_SESSIONS,
        "training_first_issue_date": str(min(issue_dates)),
        "training_last_issue_date": str(max(issue_dates)),
        "training_last_outcome_date": str(max(outcome_dates)),
        "dataset_last_observation": last_observation,
        "data_stale_after_days": MAX_DATA_AGE_DAYS,
        "training_class_frequencies": {name: round(float(np.mean(labels == idx)), 6) for idx, name in enumerate(CLASSES)},
        "chronological_evaluation": {
            "development_outcome_through": "2022-12-31",
            "test_issue_from": "2023-01-01",
            "test_issue_to": str(max(issue_dates[test_mask])),
            "test_metrics": test_metrics,
            "validation_regularization_brier": {str(reg): score for score, reg in candidates},
            "leakage_controls": [
                "All features use prices dated at or before the forecast issue date.",
                "Labels use the next 20 observed sessions and must finish inside their chronological split.",
                "2023 onward outcomes were excluded from regularization selection and evaluation-model fitting.",
                "Means, scales, and model coefficients for the test score were fitted on development data only.",
                "Samples are spaced five sessions apart, but 20-session outcomes still overlap and are not independent.",
            ],
        },
        "probabilities_calibrated": False,
        "source": SOURCE_NAME,
        "source_url": DATASET_URL,
        "license": "CC BY 4.0",
        "license_url": LICENSE_URL,
        "artifact_note": "Deployment coefficients are refit on all sample labels after the out-of-sample score is measured. Forecast use is gated on data freshness.",
        "feature_mean": deployment["mean"].tolist(),
        "feature_scale": deployment["scale"].tolist(),
        "weights": deployment["weights"].tolist(),
    }
    MODEL_PATH.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    return card


def load_model_card() -> dict | None:
    try:
        return json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def public_model_summary(card: dict | None = None) -> dict | None:
    card = card if card is not None else load_model_card()
    if not card:
        return None
    evaluation = card.get("chronological_evaluation", {})
    return {
        "model": card.get("model"),
        "target": card.get("target"),
        "training_sample_count": card.get("training_sample_count"),
        "training_ticker_count": card.get("training_ticker_count"),
        "dataset_last_observation": card.get("dataset_last_observation"),
        "training_last_outcome_date": card.get("training_last_outcome_date"),
        "test_issue_from": evaluation.get("test_issue_from"),
        "test_issue_to": evaluation.get("test_issue_to"),
        "test_metrics": evaluation.get("test_metrics", {}),
        "probabilities_calibrated": card.get("probabilities_calibrated"),
        "source": card.get("source"),
        "source_url": card.get("source_url"),
        "license": card.get("license"),
    }


def model_overview() -> dict | None:
    """Weight-free public view of the trained model for the API and UI."""
    card = load_model_card()
    if not card:
        return None
    summary = public_model_summary(card)
    evaluation = card.get("chronological_evaluation", {})
    return {
        **summary,
        "features": card.get("features", []),
        "classes": card.get("classes", []),
        "horizon_sessions": card.get("horizon_sessions"),
        "return_band_pct": card.get("return_band_pct"),
        "fit_method": card.get("fit_method"),
        "training_first_issue_date": card.get("training_first_issue_date"),
        "training_last_issue_date": card.get("training_last_issue_date"),
        "training_class_frequencies": card.get("training_class_frequencies"),
        "data_stale_after_days": card.get("data_stale_after_days"),
        "development_outcome_through": evaluation.get("development_outcome_through"),
        "leakage_controls": evaluation.get("leakage_controls", []),
        "artifact_note": card.get("artifact_note"),
        "license": card.get("license"),
        "license_url": card.get("license_url"),
    }


def prediction_status(symbol: str, today: date | None = None) -> dict:
    """Use the trained model only when this symbol has a sufficiently fresh history."""
    card = load_model_card()
    if card is None:
        return {"status": "model_unavailable", "reason": "The point-in-time forecaster has not been trained."}
    normalized = symbol.upper().replace("NSE:", "").replace("BSE:", "").removesuffix(".NS").removesuffix(".BO").strip()
    panel = _read_price_panel()
    if normalized not in panel:
        return {"status": "symbol_not_in_sample", "symbol": normalized, "model": card["model"]}
    dates, prices = panel[normalized]
    latest = date.fromisoformat(dates[-1])
    age = ((today or datetime.now(timezone.utc).date()) - latest).days
    if age > int(card.get("data_stale_after_days", MAX_DATA_AGE_DAYS)):
        return {"status": "stale_data", "symbol": normalized, "latest_observation": dates[-1], "age_days": age, "model": card["model"]}
    if len(prices) <= 60:
        return {"status": "insufficient_history", "symbol": normalized, "latest_observation": dates[-1], "model": card["model"]}
    returns = np.diff(np.log(prices))
    features = np.asarray([[
        log(prices[-1] / prices[-2]),
        log(prices[-1] / prices[-6]),
        log(prices[-1] / prices[-21]),
        log(prices[-1] / prices[-61]),
        float(np.std(returns[-20:], ddof=1)),
        float(np.std(returns[-60:], ddof=1)),
        float(prices[-1] / np.max(prices[-61:]) - 1.0),
    ]], dtype=float)
    model = {"mean": np.asarray(card["feature_mean"]), "scale": np.asarray(card["feature_scale"]), "weights": np.asarray(card["weights"])}
    probabilities = _predict(features, model)[0]
    return {
        "status": "forecast_ready",
        "id": str(uuid4()),
        "symbol": normalized,
        "as_of": dates[-1],
        "horizon_days": HORIZON_DAYS,
        "model": card["model"],
        "probabilities": {name: round(float(probabilities[idx]), 6) for idx, name in enumerate(CLASSES)},
        "training_sample_count": card["training_sample_count"],
        "out_of_sample_metrics": card["chronological_evaluation"]["test_metrics"],
        "probabilities_calibrated": card["probabilities_calibrated"],
        "data_mode": "historical_snapshot",
    }
