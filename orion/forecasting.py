"""Recursive lag-based revenue forecasting with chronological holdout evaluation."""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


def _feature_vector(history: list[float], date: pd.Timestamp, index: int) -> list[float]:
    values = np.asarray(history, dtype=float)
    month_angle = 2 * np.pi * (date.month - 1) / 12
    return [
        values[-1],
        values[-2],
        values[-3],
        values[-6],
        values[-12],
        float(np.mean(values[-3:])),
        float(np.mean(values[-6:])),
        float(index),
        float(np.sin(month_angle)),
        float(np.cos(month_angle)),
    ]


def _supervised_matrix(values: np.ndarray, dates: pd.Series) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    features = []
    targets = []
    target_indices = []
    for index in range(12, len(values)):
        features.append(_feature_vector(values[:index].tolist(), pd.Timestamp(dates.iloc[index]), index))
        targets.append(values[index])
        target_indices.append(index)
    return np.asarray(features), np.asarray(targets), np.asarray(target_indices)


def _recursive_forecast(
    model: Ridge,
    initial_history: list[float],
    dates: pd.DatetimeIndex | pd.Series,
    start_index: int,
) -> np.ndarray:
    history = list(initial_history)
    predictions = []
    for offset, date in enumerate(dates):
        current_index = start_index + offset
        vector = np.asarray(
            _feature_vector(history, pd.Timestamp(date), current_index),
            dtype=float,
        ).reshape(1, -1)
        prediction = max(0.0, float(model.predict(vector)[0]))
        predictions.append(prediction)
        history.append(prediction)
    return np.asarray(predictions)


def forecast_revenue(data: pd.DataFrame, horizon: int = 12) -> dict:
    """Forecast revenue and evaluate the method on the final 12 observed months."""
    if not {"date", "revenue"}.issubset(data.columns):
        raise ValueError("Revenue data must contain date and revenue columns.")
    if not 1 <= horizon <= 24:
        raise ValueError("horizon must be between 1 and 24 months.")

    frame = data[["date", "revenue"]].dropna().sort_values("date").reset_index(drop=True)
    values = frame["revenue"].to_numpy(dtype=float)
    dates = pd.to_datetime(frame["date"])
    if len(values) < 36:
        raise ValueError("At least 36 monthly observations are required.")

    x_all, y_all, target_indices = _supervised_matrix(values, dates)
    split_index = len(values) - 12
    train_mask = target_indices < split_index
    x_train, y_train = x_all[train_mask], y_all[train_mask]
    if len(y_train) < 12:
        raise ValueError("Not enough training observations for chronological validation.")

    validation_model = Ridge(alpha=12.0)
    validation_model.fit(x_train, y_train)
    validation_dates = dates.iloc[split_index:].reset_index(drop=True)
    validation_predictions = _recursive_forecast(
        validation_model,
        values[:split_index].tolist(),
        validation_dates,
        split_index,
    )
    actual = values[split_index:]
    absolute_errors = np.abs(actual - validation_predictions)
    mae = float(np.mean(absolute_errors))
    rmse = float(np.sqrt(np.mean((actual - validation_predictions) ** 2)))
    mape = float(np.mean(absolute_errors / np.maximum(np.abs(actual), 1.0)) * 100)

    baseline_history = values[:split_index].tolist()
    baseline_predictions = []
    for _index in range(len(actual)):
        prediction = baseline_history[-12]
        baseline_predictions.append(prediction)
        baseline_history.append(prediction)
    baseline_mae = float(np.mean(np.abs(actual - np.asarray(baseline_predictions))))

    final_model = Ridge(alpha=12.0)
    final_model.fit(x_all, y_all)
    residual_std = float(np.std(y_all - final_model.predict(x_all), ddof=1))
    future_dates = pd.date_range(
        dates.iloc[-1] + pd.offsets.MonthBegin(1),
        periods=horizon,
        freq="MS",
    )
    future_values = _recursive_forecast(
        final_model,
        values.tolist(),
        future_dates,
        len(values),
    )
    widening = 1.64 * residual_std * np.sqrt(np.arange(1, horizon + 1) / 12)
    forecast_frame = pd.DataFrame(
        {
            "date": future_dates,
            "forecast": future_values.round(2),
            "lower": np.maximum(0, future_values - widening).round(2),
            "upper": (future_values + widening).round(2),
        }
    )
    return {
        "forecast": forecast_frame,
        "metrics": {
            "holdout_mae": mae,
            "holdout_rmse": rmse,
            "holdout_mape_percent": mape,
            "seasonal_naive_mae": baseline_mae,
            "holdout_months": int(len(actual)),
        },
        "history": frame,
        "validation": pd.DataFrame(
            {
                "date": dates.iloc[split_index:].to_numpy(),
                "actual": actual,
                "predicted": validation_predictions,
            }
        ),
        "residual_std": residual_std,
    }
