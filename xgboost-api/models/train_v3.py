# -*- coding: utf-8 -*-
"""
Entrainement v3 — pipeline ameliore pour la classification target_action.

Techniques utilisees :
  1. Feature engineering metier (velocites, acceleration des ventes, couverture
     de stock, sell-through, encodage cyclique du mois) — toutes derivables des
     champs de ProductInput, donc calculables a l'inference.
  2. Optimisation bayesienne des hyperparametres avec Optuna (TPE sampler).
  3. Comparaison de modeles : XGBoost tune, LightGBM tune, ensemble soft-voting.
  4. Ponderation des classes (INCREASE_STOCK ~10% du dataset).
  5. Selection sur macro-F1 (plus honnete que l'accuracy en desequilibre).

Sortie : artefacts compatibles app/model.py
  - xgboost_model.json  (si XGBoost gagne — format natif charge par l'API)
  - label_encoderss.pkl, target_encoderr.pkl
  - feature_order.json  (ordre exact des features du modele final)
  - training_report_v3.json (toutes les metriques)
"""
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import optuna
from lightgbm import LGBMClassifier
from sklearn.ensemble import VotingClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

optuna.logging.set_verbosity(optuna.logging.WARNING)
RNG = 42
BASE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- chargement
df = pd.read_csv(BASE / "dataset_commerce_v2_120k.csv")
print(f"Dataset: {df.shape[0]} lignes", flush=True)
print(df["target_action"].value_counts(normalize=True).round(4).to_dict(), flush=True)

# ------------------------------------------------------- encodage categoriel
# Meme format d'artefact que l'existant : dict {colonne: LabelEncoder}
le_category = LabelEncoder()
le_season = LabelEncoder()
df["category_enc"] = le_category.fit_transform(df["category"].astype(str))
df["season_enc"] = le_season.fit_transform(df["season"].astype(str))
label_encoders = {"category_enc": le_category, "season_enc": le_season}

target_encoder = LabelEncoder()
y = target_encoder.fit_transform(df["target_action"])
print("Classes:", list(target_encoder.classes_), flush=True)

BASE_FEATURES = [
    "unit_price", "cost_price", "stock_qty", "days_of_stock_remaining",
    "sales_7d", "sales_30d", "sales_90d", "rating", "review_count",
    "month", "margin_pct", "sales_growth_rate", "category_enc", "season_enc",
]

# --------------------------------------------------------- feature engineering
EPS = 1e-6

def engineer(frame: pd.DataFrame) -> pd.DataFrame:
    """Features derivees — doivent rester calculables depuis ProductInput."""
    f = frame.copy()
    v7 = f["sales_7d"] / 7.0
    v30 = f["sales_30d"] / 30.0
    v90 = f["sales_90d"] / 90.0
    f["velocity_7d"] = v7
    f["accel_7v30"] = v7 / (v30 + EPS)          # momentum court terme
    f["accel_30v90"] = v30 / (v90 + EPS)        # momentum moyen terme
    f["stock_cover_30d"] = f["stock_qty"] / (v30 + EPS)   # jours de stock au rythme 30j
    f["sell_through"] = f["sales_30d"] / (f["stock_qty"] + f["sales_30d"] + EPS)
    f["markup_ratio"] = f["unit_price"] / (f["cost_price"] + EPS)
    f["revenue_30d"] = f["sales_30d"] * f["unit_price"]
    f["review_per_sale"] = f["review_count"] / (f["sales_90d"] + 1.0)
    f["is_stockout"] = (f["stock_qty"] == 0).astype(int)
    f["month_sin"] = np.sin(2 * np.pi * f["month"] / 12.0)
    f["month_cos"] = np.cos(2 * np.pi * f["month"] / 12.0)
    return f

ENGINEERED = [
    "velocity_7d", "accel_7v30", "accel_30v90", "stock_cover_30d",
    "sell_through", "markup_ratio", "revenue_30d", "review_per_sale",
    "is_stockout", "month_sin", "month_cos",
]
ALL_FEATURES = BASE_FEATURES + ENGINEERED

X = engineer(df)[ALL_FEATURES]

# ------------------------------------------------------------------- splits
# 60/20/20 stratifie : train / val (tuning) / test (jamais vu avant la fin)
X_train, X_tmp, y_train, y_tmp = train_test_split(
    X, y, test_size=0.40, random_state=RNG, stratify=y)
X_val, X_test, y_val, y_test = train_test_split(
    X_tmp, y_tmp, test_size=0.50, random_state=RNG, stratify=y_tmp)
print(f"train={len(X_train)} val={len(X_val)} test={len(X_test)}", flush=True)

w_train = compute_sample_weight("balanced", y_train)
w_trainval = None  # rempli plus bas

def evaluate(model, Xs, ys):
    pred = model.predict(Xs)
    return {
        "accuracy": float(accuracy_score(ys, pred)),
        "macro_f1": float(f1_score(ys, pred, average="macro")),
    }

report = {"features": ALL_FEATURES, "results": {}}

# ------------------------------------------------- baseline (params actuels)
t0 = time.time()
baseline = XGBClassifier(
    n_estimators=200, max_depth=5, learning_rate=0.1, subsample=0.8,
    colsample_bytree=0.8, eval_metric="mlogloss", random_state=RNG, n_jobs=-1,
    tree_method="hist",
)
baseline.fit(X_train[BASE_FEATURES], y_train)
res = evaluate(baseline, X_val[BASE_FEATURES], y_val)
report["results"]["baseline_xgb_14feat"] = res
print(f"[baseline 14 feat] val: {res} ({time.time()-t0:.0f}s)", flush=True)

# ------------------------------------------------------- Optuna : XGBoost
def xgb_objective(trial):
    params = dict(
        n_estimators=2000,
        learning_rate=trial.suggest_float("learning_rate", 0.02, 0.3, log=True),
        max_depth=trial.suggest_int("max_depth", 4, 10),
        min_child_weight=trial.suggest_int("min_child_weight", 1, 10),
        subsample=trial.suggest_float("subsample", 0.6, 1.0),
        colsample_bytree=trial.suggest_float("colsample_bytree", 0.6, 1.0),
        gamma=trial.suggest_float("gamma", 0.0, 5.0),
        reg_alpha=trial.suggest_float("reg_alpha", 1e-4, 10.0, log=True),
        reg_lambda=trial.suggest_float("reg_lambda", 1e-4, 10.0, log=True),
        tree_method="hist", eval_metric="mlogloss", random_state=RNG,
        n_jobs=-1, early_stopping_rounds=50,
    )
    use_weights = trial.suggest_categorical("balanced_weights", [True, False])
    m = XGBClassifier(**params)
    m.fit(X_train, y_train,
          sample_weight=w_train if use_weights else None,
          eval_set=[(X_val, y_val)], verbose=False)
    trial.set_user_attr("best_iteration", int(m.best_iteration))
    return f1_score(y_val, m.predict(X_val), average="macro")

t0 = time.time()
study_xgb = optuna.create_study(direction="maximize",
                                sampler=optuna.samplers.TPESampler(seed=RNG))
study_xgb.optimize(xgb_objective, n_trials=25, show_progress_bar=False)
print(f"[optuna xgb] best macro-F1 val = {study_xgb.best_value:.5f} "
      f"({time.time()-t0:.0f}s)", flush=True)
print("  params:", study_xgb.best_params, flush=True)

bp = dict(study_xgb.best_params)
xgb_balanced = bp.pop("balanced_weights")
xgb_best_iter = study_xgb.best_trial.user_attrs["best_iteration"]

# ------------------------------------------------------- Optuna : LightGBM
def lgbm_objective(trial):
    params = dict(
        n_estimators=2000,
        learning_rate=trial.suggest_float("learning_rate", 0.02, 0.3, log=True),
        num_leaves=trial.suggest_int("num_leaves", 20, 200),
        max_depth=trial.suggest_int("max_depth", 4, 12),
        min_child_samples=trial.suggest_int("min_child_samples", 5, 100),
        subsample=trial.suggest_float("subsample", 0.6, 1.0),
        subsample_freq=1,
        colsample_bytree=trial.suggest_float("colsample_bytree", 0.6, 1.0),
        reg_alpha=trial.suggest_float("reg_alpha", 1e-4, 10.0, log=True),
        reg_lambda=trial.suggest_float("reg_lambda", 1e-4, 10.0, log=True),
        class_weight=trial.suggest_categorical("class_weight", ["balanced", None]),
        random_state=RNG, n_jobs=-1, verbosity=-1,
    )
    import lightgbm as lgb
    m = LGBMClassifier(**params)
    m.fit(X_train, y_train, eval_set=[(X_val, y_val)],
          callbacks=[lgb.early_stopping(50, verbose=False)])
    trial.set_user_attr("best_iteration", int(m.best_iteration_))
    return f1_score(y_val, m.predict(X_val), average="macro")

t0 = time.time()
study_lgbm = optuna.create_study(direction="maximize",
                                 sampler=optuna.samplers.TPESampler(seed=RNG))
study_lgbm.optimize(lgbm_objective, n_trials=25, show_progress_bar=False)
print(f"[optuna lgbm] best macro-F1 val = {study_lgbm.best_value:.5f} "
      f"({time.time()-t0:.0f}s)", flush=True)
print("  params:", study_lgbm.best_params, flush=True)

lp = dict(study_lgbm.best_params)
lgbm_best_iter = study_lgbm.best_trial.user_attrs["best_iteration"]

# --------------------------------------- refit final sur train+val, eval test
X_trainval = pd.concat([X_train, X_val])
y_trainval = np.concatenate([y_train, y_val])
w_trainval = compute_sample_weight("balanced", y_trainval)

final_xgb = XGBClassifier(
    **bp, n_estimators=max(50, int(xgb_best_iter * 1.1)),
    tree_method="hist", eval_metric="mlogloss", random_state=RNG, n_jobs=-1)
final_xgb.fit(X_trainval, y_trainval,
              sample_weight=w_trainval if xgb_balanced else None)
res_xgb = evaluate(final_xgb, X_test, y_test)
report["results"]["xgb_tuned"] = res_xgb
print(f"[final xgb] test: {res_xgb}", flush=True)

final_lgbm = LGBMClassifier(
    **lp, n_estimators=max(50, int(lgbm_best_iter * 1.1)),
    subsample_freq=1, random_state=RNG, n_jobs=-1, verbosity=-1)
final_lgbm.fit(X_trainval, y_trainval)
res_lgbm = evaluate(final_lgbm, X_test, y_test)
report["results"]["lgbm_tuned"] = res_lgbm
print(f"[final lgbm] test: {res_lgbm}", flush=True)

# Ensemble soft-voting (moyenne des probabilites)
proba_ens = (final_xgb.predict_proba(X_test) + final_lgbm.predict_proba(X_test)) / 2
pred_ens = proba_ens.argmax(axis=1)
res_ens = {
    "accuracy": float(accuracy_score(y_test, pred_ens)),
    "macro_f1": float(f1_score(y_test, pred_ens, average="macro")),
}
report["results"]["ensemble_soft_voting"] = res_ens
print(f"[ensemble] test: {res_ens}", flush=True)

# Baseline sur le test aussi (pour comparaison finale honnete)
res_base_test = evaluate(baseline, X_test[BASE_FEATURES], y_test)
report["results"]["baseline_xgb_14feat_test"] = res_base_test
print(f"[baseline] test: {res_base_test}", flush=True)

# ----------------------------------------------------------- choix du gagnant
# L'API charge un XGBoost natif ; on ne bascule sur LightGBM/ensemble que si le
# gain macro-F1 depasse 0.0005 (sinon complexite injustifiee).
candidates = {"xgb_tuned": res_xgb["macro_f1"],
              "lgbm_tuned": res_lgbm["macro_f1"],
              "ensemble_soft_voting": res_ens["macro_f1"]}
best_name = max(candidates, key=candidates.get)
if candidates[best_name] - res_xgb["macro_f1"] <= 0.0005:
    best_name = "xgb_tuned"
report["winner"] = best_name
print(f"WINNER: {best_name}", flush=True)

winner_model = {"xgb_tuned": final_xgb, "lgbm_tuned": final_lgbm}.get(best_name)

# Rapport détaille du gagnant sur le test
if best_name == "ensemble_soft_voting":
    y_pred_final = pred_ens
else:
    y_pred_final = winner_model.predict(X_test)
cls_report = classification_report(
    y_test, y_pred_final, target_names=list(target_encoder.classes_),
    digits=4, output_dict=True)
report["winner_classification_report"] = cls_report
report["winner_confusion_matrix"] = confusion_matrix(y_test, y_pred_final).tolist()
print(classification_report(y_test, y_pred_final,
                            target_names=list(target_encoder.classes_), digits=4),
      flush=True)

# ------------------------------------------------------------------ sauvegarde
if best_name == "xgb_tuned":
    winner_model.save_model(str(BASE / "xgboost_model.json"))
    print("Sauvegarde: xgboost_model.json", flush=True)
elif best_name == "lgbm_tuned":
    joblib.dump(winner_model, BASE / "lightgbm_model.pkl")
    print("Sauvegarde: lightgbm_model.pkl (adapter app/model.py)", flush=True)
else:
    final_xgb.save_model(str(BASE / "xgboost_model.json"))
    joblib.dump(final_lgbm, BASE / "lightgbm_model.pkl")
    print("Sauvegarde: les deux modeles (ensemble)", flush=True)

joblib.dump(label_encoders, BASE / "label_encoderss.pkl")
joblib.dump(target_encoder, BASE / "target_encoderr.pkl")
with open(BASE / "feature_order.json", "w") as fh:
    json.dump(ALL_FEATURES, fh, indent=2)
with open(BASE / "training_report_v3.json", "w") as fh:
    json.dump(report, fh, indent=2)
print("Artefacts sauvegardes. Termine.", flush=True)
