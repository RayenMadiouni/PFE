from xgboost import XGBClassifier
import json
import pandas as pd
import numpy as np
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "xgboost_model.json"
LGBM_PATH = BASE_DIR / "models" / "lightgbm_model.pkl"
ENCODERS_PATH = BASE_DIR / "models" / "label_encoderss.pkl"
TARGET_PATH = BASE_DIR / "models" / "target_encoderr.pkl"
FEATURE_ORDER_PATH = BASE_DIR / "models" / "feature_order.json"

# Charger les modèles et les encodeurs (une seule fois, au démarrage)
model_xgb = XGBClassifier()
model_xgb.load_model(str(MODEL_PATH))
model_lgbm = joblib.load(str(LGBM_PATH))
label_encoders = joblib.load(str(ENCODERS_PATH))
target_encoder = joblib.load(str(TARGET_PATH))

# Mapping exact des classes
# 0 → HIGH_SALES_GROWTH
# 1 → INCREASE_STOCK
# 2 → PUT_ON_PROMOTION

# Phrases de repli si les chiffres du produit sont indisponibles
RECOMMANDATIONS = {
    "HIGH_SALES_GROWTH": "Produit en forte croissance — chercher des produits similaires à ajouter au catalogue",
    "INCREASE_STOCK": "Réapprovisionner le stock — les ventes vont augmenter",
    "PUT_ON_PROMOTION": "Mettre en promotion — stock élevé avec ventes faibles"
}


def _build_recommendation(label: str, data: dict) -> str:
    """
    Phrase de recommandation construite avec les VRAIS chiffres du produit,
    au lieu d'un libellé générique par classe qui pouvait contredire les
    données (ex. « stock élevé » pour un produit à 12 unités).
    """
    try:
        s30 = float(data.get("sales_30d") or 0)
        stock = float(data.get("stock_qty") or 0)
        growth = float(data.get("sales_growth_rate") or 0) * 100
        days = float(data.get("days_of_stock_remaining") or 0)
    except (TypeError, ValueError):
        return RECOMMANDATIONS.get(label, "Consulter l'équipe produit")

    if label == "HIGH_SALES_GROWTH":
        return (f"Produit en forte croissance ({growth:+.0f}%, {s30:.0f} ventes/30j) — "
                f"chercher des produits similaires à ajouter au catalogue")
    if label == "INCREASE_STOCK":
        return (f"Réapprovisionner le stock — {s30:.0f} ventes/30j pour "
                f"{stock:.0f} unités restantes (≈{days:.0f} j de couverture)")
    if label == "PUT_ON_PROMOTION":
        return (f"Mettre en promotion — ventes faibles ou en baisse "
                f"({s30:.0f} ventes/30j, croissance {growth:+.0f}%) "
                f"pour {stock:.0f} unités en stock")
    return RECOMMANDATIONS.get(label, "Consulter l'équipe produit")

# Ordre exact des 25 features du modèle v3 (sauvegardé par models/train_v3.py)
FEATURE_ORDER = json.loads(FEATURE_ORDER_PATH.read_text())

CAT_FEATURES = ['category_enc', 'season_enc']

# Les données ERP (MongoDB) utilisent parfois des saisons en anglais et des
# catégories absentes du dataset d'entraînement. Sans mapping, l'encodeur
# retombait SILENCIEUSEMENT sur la première classe connue ('automne' /
# 'Accessoire') — ces deux features devenaient du bruit.
SEASON_ALIASES = {
    "fall": "automne", "autumn": "automne",
    "winter": "hiver",
    "spring": "printemps",
    "summer": "été", "ete": "été",
}
CATEGORY_ALIASES = {
    "épicerie": "Alimentation", "epicerie": "Alimentation",
    "boissons": "Alimentation", "boisson": "Alimentation",
    "artisanat": "Accessoire",
    "cosmétique": "Accessoire", "cosmetique": "Accessoire",
    "smartphone": "Téléphone",
    "informatique": "Ordinateur",
    "électroménager": "Électronique", "electromenager": "Électronique",
}
_ALIASES = {"season_enc": SEASON_ALIASES, "category_enc": CATEGORY_ALIASES}


def _normalize_categorical(col: str, val: str, known: list[str]) -> str:
    """Ramène une valeur ERP vers un label connu de l'encodeur."""
    if val in known:
        return val
    # Alias explicite (anglais → français, catégorie ERP → catégorie modèle)
    alias = _ALIASES.get(col, {}).get(val.strip().lower())
    if alias in known:
        return alias
    # Même label avec une casse différente ("Automne" → "automne")
    lowered = {k.lower(): k for k in known}
    if val.strip().lower() in lowered:
        return lowered[val.strip().lower()]
    # Dernier recours : première classe connue — mais on le signale
    print(f"⚠️  Valeur inconnue pour {col}: '{val}' → fallback '{known[0]}'")
    return known[0]

_EPS = 1e-6


def _engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    # Doit rester strictement identique à engineer() dans models/train_v3.py
    v7 = df["sales_7d"] / 7.0
    v30 = df["sales_30d"] / 30.0
    v90 = df["sales_90d"] / 90.0
    df["velocity_7d"] = v7
    df["accel_7v30"] = v7 / (v30 + _EPS)
    df["accel_30v90"] = v30 / (v90 + _EPS)
    df["stock_cover_30d"] = df["stock_qty"] / (v30 + _EPS)
    df["sell_through"] = df["sales_30d"] / (df["stock_qty"] + df["sales_30d"] + _EPS)
    df["markup_ratio"] = df["unit_price"] / (df["cost_price"] + _EPS)
    df["revenue_30d"] = df["sales_30d"] * df["unit_price"]
    df["review_per_sale"] = df["review_count"] / (df["sales_90d"] + 1.0)
    df["is_stockout"] = (df["stock_qty"] == 0).astype(int)
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12.0)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12.0)
    return df


def predict(data: dict) -> dict:
    data.pop("name", None)
    df = pd.DataFrame([data])

    # Encoder les cat features AVANT astype(float)
    for col in CAT_FEATURES:
        if col in df.columns and col in label_encoders:
            le = label_encoders[col]
            known = list(le.classes_)
            val = _normalize_categorical(col, str(df[col].iloc[0]), known)
            df[col] = le.transform([val])[0]  # ← [0] pour extraire la valeur

    # Convertir tous les champs de base en numérique
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # Calculer les 11 features dérivées (mêmes formules qu'à l'entraînement)
    df = _engineer_features(df)

    # Reordonner selon l'ordre exact d'entraînement
    df = df[FEATURE_ORDER]

    # Ensemble soft-voting : moyenne des probabilités XGBoost + LightGBM
    proba = (model_xgb.predict_proba(df)[0] + model_lgbm.predict_proba(df)[0]) / 2
    pred_value = int(np.argmax(proba))
    prob_value = float(proba[pred_value])

    label = target_encoder.classes_[pred_value]

    return {
        "decision": label,
        "confiance": round(prob_value, 2),
        "recommandation": _build_recommendation(label, data)
    }
