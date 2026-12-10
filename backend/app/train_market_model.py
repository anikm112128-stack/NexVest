"""Train and evaluate the NexVest 20-session NSE/BSE return classifier.

Run from ``backend`` with ``python -m app.train_market_model``.
"""

import json

from .market_model import train_and_save_model


def main() -> None:
    model_card = train_and_save_model()
    metrics = model_card["chronological_evaluation"]["test_metrics"]
    print(json.dumps({
        "model": model_card["model"],
        "training_sample_count": model_card["training_sample_count"],
        "training_ticker_count": model_card["training_ticker_count"],
        "dataset_last_observation": model_card["dataset_last_observation"],
        "test_period": f"{model_card['chronological_evaluation']['test_issue_from']} to {model_card['chronological_evaluation']['test_issue_to']}",
        "test_metrics": metrics,
        "artifact": "app/data_sources/market_training/nse_return_model.json",
    }, indent=2))


if __name__ == "__main__":
    main()
