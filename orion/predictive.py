"""Predictive churn modelling and model evaluation."""

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

FEATURES = [
    "age",
    "tenure_months",
    "monthly_spend",
    "support_tickets",
    "engagement_score",
    "discount_exposure",
    "campaign_treatment",
]


def evaluate_churn_model(
    data: pd.DataFrame,
    seed: int = 42,
    test_size: float = 0.25,
) -> dict:
    """Fit a random-forest classifier and return holdout metrics and explanations."""
    missing = set(FEATURES + ["churn"]) - set(data.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")
    if data["churn"].nunique() != 2:
        raise ValueError("The churn target must contain both classes.")

    x_train, x_test, y_train, y_test = train_test_split(
        data[FEATURES],
        data["churn"].astype(int),
        test_size=test_size,
        random_state=seed,
        stratify=data["churn"],
    )
    model = RandomForestClassifier(
        n_estimators=180,
        max_depth=10,
        min_samples_leaf=8,
        max_features="sqrt",
        class_weight="balanced",
        random_state=seed,
        n_jobs=-1,
    )
    model.fit(x_train, y_train)
    probabilities = model.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    metrics = {
        "roc_auc": float(roc_auc_score(y_test, probabilities)),
        "average_precision": float(average_precision_score(y_test, probabilities)),
        "brier_score": float(brier_score_loss(y_test, probabilities)),
        "f1": float(f1_score(y_test, predictions, zero_division=0)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "test_rows": int(len(y_test)),
        "churn_rate_test": float(y_test.mean()),
    }

    permutation = permutation_importance(
        model,
        x_test,
        y_test,
        n_repeats=4,
        random_state=seed,
        scoring="roc_auc",
        n_jobs=-1,
    )
    importance = pd.DataFrame(
        {
            "feature": FEATURES,
            "importance_mean": permutation.importances_mean,
            "importance_std": permutation.importances_std,
        }
    ).sort_values("importance_mean", ascending=False, ignore_index=True)

    predictions_frame = pd.DataFrame(
        {
            "actual_churn": y_test.to_numpy(),
            "predicted_churn": predictions,
            "churn_probability": probabilities,
        },
        index=y_test.index,
    ).sort_index()
    matrix = confusion_matrix(y_test, predictions, labels=[0, 1]).tolist()

    return {
        "model": model,
        "metrics": metrics,
        "feature_importance": importance,
        "predictions": predictions_frame,
        "confusion_matrix": matrix,
        "feature_names": FEATURES,
    }
