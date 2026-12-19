"""Statistical quality evaluation for analyst-in-the-loop verification."""
from typing import Dict, Tuple

import pandas as pd


def compute_classification_metrics(df: pd.DataFrame) -> Tuple[Dict, pd.DataFrame, pd.DataFrame]:
    """Evaluate predicted `kbli_code` against analyst ground truth.

    Rows with `analyst_status == 'approved'` treat `kbli_code` as true;
    rows with `analyst_status == 'corrected'` and non-empty `analyst_code`
    use `analyst_code` as true.

    Returns (summary_dict, per_class_df, confusion_matrix_df).
    """
    empty_summary = {
        "n_reviewed": 0, "n_approved": 0, "n_corrected": 0,
        "n_irrelevant": 0, "accuracy": 0.0, "macro_f1": 0.0,
    }
    if df is None or df.empty or "analyst_status" not in df.columns:
        return empty_summary, pd.DataFrame(), pd.DataFrame()

    reviewed = df[df["analyst_status"].isin(["approved", "corrected", "irrelevant"])].copy()
    if reviewed.empty:
        return empty_summary, pd.DataFrame(), pd.DataFrame()

    n_irrel = int((reviewed["analyst_status"] == "irrelevant").sum())
    eval_df = reviewed[reviewed["analyst_status"].isin(["approved", "corrected"])].copy()
    if eval_df.empty:
        empty_summary["n_reviewed"] = len(reviewed)
        empty_summary["n_irrelevant"] = n_irrel
        return empty_summary, pd.DataFrame(), pd.DataFrame()

    y_pred = eval_df["kbli_code"].fillna("?").astype(str)
    y_true = eval_df.apply(
        lambda r: str(r["analyst_code"]).strip()
        if r["analyst_status"] == "corrected" and str(r.get("analyst_code", "")).strip()
        else str(r["kbli_code"]).strip(),
        axis=1,
    )

    correct = (y_pred == y_true)
    accuracy = float(correct.mean())

    labels = sorted(set(y_true) | set(y_pred))
    rows = []
    for lbl in labels:
        tp = int(((y_pred == lbl) & (y_true == lbl)).sum())
        fp = int(((y_pred == lbl) & (y_true != lbl)).sum())
        fn = int(((y_pred != lbl) & (y_true == lbl)).sum())
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        support = int((y_true == lbl).sum())
        if support > 0 or fp > 0:
            rows.append({
                "Kode": lbl,
                "Precision": round(prec, 3),
                "Recall": round(rec, 3),
                "F1": round(f1, 3),
                "Support": support,
            })

    per_class = pd.DataFrame(rows)
    macro_f1 = float(per_class[per_class["Support"] > 0]["F1"].mean()) if not per_class.empty else 0.0
    cm = pd.crosstab(y_true, y_pred, rownames=["Aktual (Analis)"], colnames=["Prediksi (Model)"])

    summary = {
        "n_reviewed": len(reviewed),
        "n_approved": int((eval_df["analyst_status"] == "approved").sum()),
        "n_corrected": int((eval_df["analyst_status"] == "corrected").sum()),
        "n_irrelevant": n_irrel,
        "accuracy": round(accuracy, 3),
        "macro_f1": round(macro_f1, 3),
    }
    return summary, per_class, cm
