"""
FarmWise - ML Model Training Script
Trains a profit prediction model based on animal farming data.
Run this once before starting the app: python train_model.py
"""

import numpy as np
import pandas as pd
from pathlib import Path
import joblib
import json
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, accuracy_score

print("🌾 FarmWise ML Model Training")
print("=" * 50)

# ── Generate synthetic training data ─────────────────────────────────────────
np.random.seed(42)
N = 5000

# Animal types and their base profitability multipliers
ANIMALS = {
    "cow": {"base_profit": 60000, "profit_std": 20000, "min_land": 0.5, "animals_per_acre": 2},
    "sheep": {"base_profit": 15000, "profit_std": 5000, "min_land": 0.2, "animals_per_acre": 10},
    "goat": {"base_profit": 20000, "profit_std": 8000, "min_land": 0.2, "animals_per_acre": 12},
    "chicken": {"base_profit": 90000, "profit_std": 30000, "min_land": 0.1, "animals_per_acre": 500},
    "pig": {"base_profit": 45000, "profit_std": 15000, "min_land": 0.2, "animals_per_acre": 15},
    "silkworm": {"base_profit": 100000, "profit_std": 25000, "min_land": 0.25, "animals_per_acre": 200},
    "fish": {"base_profit": 120000, "profit_std": 40000, "min_land": 0.5, "animals_per_acre": 4000},
}

BREEDS_MULTIPLIER = {
    "hf_cross": 1.4, "jersey": 1.2, "sahiwal": 0.9, "gir": 1.0, "murrah": 1.3,
    "deccani": 0.85, "nellore": 1.2, "mandya": 0.95, "bellary": 1.0, "marwari": 0.9,
    "black_bengal": 1.1, "boer": 1.6, "sirohi": 1.2, "barbari": 1.1, "jamunapari": 1.3,
    "broiler": 1.4, "layer": 1.2, "kadaknath": 2.5, "aseel": 2.0, "vanaraja": 1.0,
    "large_white_yorkshire": 1.3, "landrace": 1.35, "duroc": 1.5, "hampshire": 1.2, "desi_pig": 0.8, "ghungroo": 1.4,
    "bivoltine": 1.5, "multivoltine": 1.0, "csr2_hybrid": 1.6, "eri": 0.9, "mulberry_cross": 1.2,
    "rohu": 1.1, "catla": 1.25, "mrigal": 1.0, "tilapia": 1.5, "pangasius": 1.6, "common_carp": 1.05
}

rows = []
for _ in range(N):
    animal = np.random.choice(list(ANIMALS.keys()))
    info = ANIMALS[animal]
    
    land = np.random.uniform(0.5, 20)
    investment = np.random.uniform(20000, 500000)
    
    # Number of animals based on land and investment
    breed_mult = np.random.choice(list(BREEDS_MULTIPLIER.values()))
    animal_cost = investment * 0.5 / max(1, info['animals_per_acre'] * land * 0.3)
    num_animals = max(1, int(investment * 0.5 / max(1000, animal_cost)))
    
    # Calculate profit
    base = info['base_profit'] * num_animals * breed_mult
    noise = np.random.normal(0, info['profit_std'])
    annual_profit = max(0, base + noise - investment * 0.3)
    
    # Binary: high profit (above threshold)?
    threshold = investment * 0.4
    is_profitable = int(annual_profit > threshold)
    
    rows.append({
        "animal_type": animal,
        "land_size": land,
        "investment": investment,
        "num_animals": num_animals,
        "breed_multiplier": breed_mult,
        "annual_profit": annual_profit,
        "roi_percent": (annual_profit / investment * 100) if investment > 0 else 0,
        "is_profitable": is_profitable,
    })

df = pd.DataFrame(rows)
print(f"✅ Generated {len(df)} training samples")
print(f"   Profitable: {df['is_profitable'].mean():.1%}")

# ── Feature Engineering ───────────────────────────────────────────────────────
le = LabelEncoder()
df['animal_encoded'] = le.fit_transform(df['animal_type'])

feature_cols = ['animal_encoded', 'land_size', 'investment', 'num_animals', 'breed_multiplier']
X = df[feature_cols].values
y_profit = df['annual_profit'].values
y_class = df['is_profitable'].values

X_train, X_test, yp_train, yp_test, yc_train, yc_test = train_test_split(
    X, y_profit, y_class, test_size=0.2, random_state=42
)

# ── Scale ─────────────────────────────────────────────────────────────────────
scaler = StandardScaler()
X_train_s = scaler.fit_transform(X_train)
X_test_s = scaler.transform(X_test)

# ── Train Regressor (Profit Prediction) ──────────────────────────────────────
print("\n📊 Training Profit Regressor...")
regressor = GradientBoostingRegressor(
    n_estimators=200, max_depth=5, learning_rate=0.1, random_state=42
)
regressor.fit(X_train_s, yp_train)
pred_profit = regressor.predict(X_test_s)
mae = mean_absolute_error(yp_test, pred_profit)
print(f"   MAE: ₹{mae:,.0f}")

# ── Train Classifier (Profitability) ─────────────────────────────────────────
print("\n🤖 Training Profitability Classifier...")
classifier = RandomForestClassifier(
    n_estimators=150, max_depth=8, random_state=42
)
classifier.fit(X_train_s, yc_train)
pred_class = classifier.predict(X_test_s)
acc = accuracy_score(yc_test, pred_class)
print(f"   Accuracy: {acc:.1%}")

# ── Save Models ───────────────────────────────────────────────────────────────
Path("models").mkdir(exist_ok=True)

joblib.dump(classifier, "models/currency_model.pkl")  # reuse existing key name
joblib.dump(scaler, "models/scaler.pkl")
joblib.dump(regressor, "models/profit_regressor.pkl")
joblib.dump(le, "models/label_encoder.pkl")

metadata = {
    "accuracy": round(acc, 4),
    "mae": round(mae, 2),
    "feature_cols": feature_cols,
    "animals": list(ANIMALS.keys()),
    "training_samples": N,
    "trained_at": pd.Timestamp.now().isoformat(),
    "model_type": "GradientBoosting + RandomForest"
}
with open("models/metadata.json", "w") as f:
    json.dump(metadata, f, indent=2)

print("\n" + "="*50)
print(f"✅ Models saved to ./models/")
print(f"   Classifier accuracy: {acc:.1%}")
print(f"   Regressor MAE: ₹{mae:,.0f}")
print(f"   Training samples: {N}")
print("\n🚀 Now run: python app.py")
