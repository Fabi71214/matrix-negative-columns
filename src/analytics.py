import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


def get_stats(items):
    if not items:
        return {
            "total": 0, "avg_negative_cols": 0.0, "with_negative_pct": 0.0,
            "mean_value": 0.0, "by_date": {}, "predicted_for_3x4": 0.0,
        }

    rows = []
    for item in items:
        arr = np.array(item["matrix"], dtype=float)
        rows.append({
            "calc_date": item["calc_date"],
            "rows_count": item["rows_count"],
            "cols_count": item["cols_count"],
            "negative_count": item["negative_count"],
            "has_neg": int(item["negative_count"] > 0),
            "mean_val": float(np.mean(arr)),
        })

    df = pd.DataFrame(rows)
    by_date = df.groupby("calc_date")["negative_count"].count().to_dict()
    model = LinearRegression()
    model.fit(df[["rows_count", "cols_count", "mean_val"]].values, df["negative_count"].values)
    pred = round(max(0.0, min(4.0, float(model.predict(np.array([[3, 4, -1.5]]))[0]))), 2)

    return {
        "total": int(len(df)),
        "avg_negative_cols": round(float(df["negative_count"].mean()), 2),
        "with_negative_pct": round(float(df["has_neg"].mean() * 100), 1),
        "mean_value": round(float(df["mean_val"].mean()), 2),
        "by_date": {str(k): int(v) for k, v in by_date.items()},
        "predicted_for_3x4": pred,
    }
