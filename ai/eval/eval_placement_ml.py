import json
import os
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.utils.class_weight import compute_sample_weight


FEATURE_COLS = [
    "cgpa", "tenth_pct", "twelfth_pct", "active_backlogs",
    "history_backlogs", "dsa_score", "skill_match", "soft_skills",
    "internships", "projects"
]


def ci95_mean(vals):
    arr = np.asarray(vals, dtype=float)
    m = float(np.mean(arr))
    se = float(np.std(arr, ddof=1) / np.sqrt(len(arr)))
    # 5-fold t_0.975,df=4 = 2.7764
    half = 2.7764 * se
    return round(m, 4), round(half, 4)


def bootstrap_auc_ci(y_true, y_prob, n_boot=1000, seed=42):
    rng = np.random.default_rng(seed)
    aucs, aps = [], []
    y_true = np.asarray(y_true)
    y_prob = np.asarray(y_prob)
    for _ in range(n_boot):
        idx = rng.integers(0, len(y_true), size=len(y_true))
        if len(np.unique(y_true[idx])) < 2:
            continue
        aucs.append(roc_auc_score(y_true[idx], y_prob[idx]))
        aps.append(average_precision_score(y_true[idx], y_prob[idx]))
    return (
        [round(float(np.percentile(aucs, 2.5)), 4), round(float(np.percentile(aucs, 97.5)), 4)],
        [round(float(np.percentile(aps, 2.5)), 4), round(float(np.percentile(aps, 97.5)), 4)],
    )


def tune_threshold_inner_cv(X_tr, y_tr, mode="f1"):
    """Select decision threshold via 3-fold inner stratified CV on training fold only."""
    inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    oof_probs = np.zeros(len(y_tr))
    for i_tr, i_va in inner_cv.split(X_tr, y_tr):
        clf = GradientBoostingClassifier(
            n_estimators=120, max_depth=4, learning_rate=0.08, random_state=42
        )
        clf.fit(X_tr[i_tr], y_tr[i_tr])
        oof_probs[i_va] = clf.predict_proba(X_tr[i_va])[:, 1]

    best_thr, best_score = 0.5, -1.0
    for thr in np.linspace(0.08, 0.70, 63):
        preds = (oof_probs >= thr).astype(int)
        if mode == "f1":
            sc = f1_score(y_tr, preds, zero_division=0)
        else:
            # Youden's J = TPR - FPR
            tp = np.sum((preds == 1) & (y_tr == 1))
            fn = np.sum((preds == 0) & (y_tr == 1))
            fp = np.sum((preds == 1) & (y_tr == 0))
            tn = np.sum((preds == 0) & (y_tr == 0))
            tpr = tp / max(1, tp + fn)
            fpr = fp / max(1, fp + tn)
            sc = tpr - fpr
        if sc > best_score:
            best_score = sc
            best_thr = float(thr)
    return best_thr


def main():
    csv_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "backend", "data", "nie_placement_synthetic_dataset.csv")
    )
    df = pd.read_csv(csv_path)
    X = df[FEATURE_COLS].to_numpy(dtype=float)
    y = df["is_placed"].to_numpy(dtype=int)

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    configs = [
        "logreg_default",
        "logreg_balanced",
        "rf_default",
        "gbdt_default_t050",
        "gbdt_weighted_loss",
        "gbdt_smote",
        "gbdt_tuned_youden",
        "gbdt_tuned_f1",
    ]

    fold_metrics = {c: {"acc": [], "auc": [], "ap": [], "prec": [], "rec": [], "f1": [], "thr": []} for c in configs}
    oof_probs = {c: np.zeros(len(y)) for c in configs}

    for fold, (tr_idx, te_idx) in enumerate(skf.split(X, y)):
        X_tr, y_tr = X[tr_idx], y[tr_idx]
        X_te, y_te = X[te_idx], y[te_idx]

        # 1. Logistic Regression (Default)
        lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42))
        lr.fit(X_tr, y_tr)
        p = lr.predict_proba(X_te)[:, 1]
        oof_probs["logreg_default"][te_idx] = p
        _record(fold_metrics["logreg_default"], y_te, p, 0.50)

        # 2. Logistic Regression (Balanced)
        lrb = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42))
        lrb.fit(X_tr, y_tr)
        p = lrb.predict_proba(X_te)[:, 1]
        oof_probs["logreg_balanced"][te_idx] = p
        _record(fold_metrics["logreg_balanced"], y_te, p, 0.50)

        # 3. Random Forest (Default)
        rf = RandomForestClassifier(n_estimators=120, max_depth=8, random_state=42)
        rf.fit(X_tr, y_tr)
        p = rf.predict_proba(X_te)[:, 1]
        oof_probs["rf_default"][te_idx] = p
        _record(fold_metrics["rf_default"], y_te, p, 0.50)

        # 4. GBDT Default (t=0.50)
        gb = GradientBoostingClassifier(n_estimators=120, max_depth=4, learning_rate=0.08, random_state=42)
        gb.fit(X_tr, y_tr)
        p_gb = gb.predict_proba(X_te)[:, 1]
        oof_probs["gbdt_default_t050"][te_idx] = p_gb
        _record(fold_metrics["gbdt_default_t050"], y_te, p_gb, 0.50)

        # 5. GBDT Sample-Weighted Balanced Loss
        sw = compute_sample_weight("balanced", y_tr)
        gb_w = GradientBoostingClassifier(n_estimators=120, max_depth=4, learning_rate=0.08, random_state=42)
        gb_w.fit(X_tr, y_tr, sample_weight=sw)
        p = gb_w.predict_proba(X_te)[:, 1]
        oof_probs["gbdt_weighted_loss"][te_idx] = p
        _record(fold_metrics["gbdt_weighted_loss"], y_te, p, 0.50)

        # 6. GBDT + SMOTE strictly inside training fold
        sm = SMOTE(random_state=42)
        X_sm, y_sm = sm.fit_resample(X_tr, y_tr)
        gb_sm = GradientBoostingClassifier(n_estimators=120, max_depth=4, learning_rate=0.08, random_state=42)
        gb_sm.fit(X_sm, y_sm)
        p = gb_sm.predict_proba(X_te)[:, 1]
        oof_probs["gbdt_smote"][te_idx] = p
        _record(fold_metrics["gbdt_smote"], y_te, p, 0.50)

        # 7 & 8. GBDT with Inner-CV Threshold Tuning (Youden's J & F1-optimal)
        thr_j = tune_threshold_inner_cv(X_tr, y_tr, mode="youden")
        oof_probs["gbdt_tuned_youden"][te_idx] = p_gb
        _record(fold_metrics["gbdt_tuned_youden"], y_te, p_gb, thr_j)

        thr_f1 = tune_threshold_inner_cv(X_tr, y_tr, mode="f1")
        oof_probs["gbdt_tuned_f1"][te_idx] = p_gb
        _record(fold_metrics["gbdt_tuned_f1"], y_te, p_gb, thr_f1)

    summary = {
        "dataset": {
            "n_samples": int(len(y)),
            "n_positive": int(np.sum(y == 1)),
            "n_negative": int(np.sum(y == 0)),
            "positive_pct": round(float(np.mean(y) * 100.0), 2),
            "cv_folds": 5,
        },
        "models": {},
    }

    for c in configs:
        m = fold_metrics[c]
        auc_ci, ap_ci = bootstrap_auc_ci(y, oof_probs[c])
        summary["models"][c] = {
            "accuracy_pct": [round(x * 100.0, 2) for x in ci95_mean(m["acc"])],
            "roc_auc": list(ci95_mean(m["auc"])),
            "roc_auc_oof_boot95": auc_ci,
            "pr_auc": list(ci95_mean(m["ap"])),
            "pr_auc_oof_boot95": ap_ci,
            "precision_pct": [round(x * 100.0, 2) for x in ci95_mean(m["prec"])],
            "recall_pct": [round(x * 100.0, 2) for x in ci95_mean(m["rec"])],
            "f1_pct": [round(x * 100.0, 2) for x in ci95_mean(m["f1"])],
            "mean_threshold": round(float(np.mean(m["thr"])), 3),
        }

    out_path = os.path.join(os.path.dirname(__file__), "results_placement_ml.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


def _record(store, y_true, y_prob, thr):
    y_pred = (y_prob >= thr).astype(int)
    store["acc"].append(accuracy_score(y_true, y_pred))
    store["auc"].append(roc_auc_score(y_true, y_prob))
    store["ap"].append(average_precision_score(y_true, y_prob))
    store["prec"].append(precision_score(y_true, y_pred, zero_division=0))
    store["rec"].append(recall_score(y_true, y_pred, zero_division=0))
    store["f1"].append(f1_score(y_true, y_pred, zero_division=0))
    store["thr"].append(thr)


if __name__ == "__main__":
    main()
