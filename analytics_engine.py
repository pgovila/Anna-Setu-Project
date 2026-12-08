"""
Data Analytics & Machine Learning Engine for Anna-Setu.
Generates a reproducible 90-day synthetic campus dining & IoT telemetry dataset,
trains a Scikit-Learn GradientBoostingRegressor on held-out train/test splits,
performs Z-score plate-waste anomaly detection, and computes telemetry correlations.

NOTE: All analytics data in this module is synthetic/illustrative (dummy data)
designed to demonstrate production analytical workflows until live campus POS
and Track B ESP32 hardware feeds are connected.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


DINING_HALL_CONFIG = {
    "Central Campus Mess": {"enrolled": 420, "base_waste_g": 175.0},
    "Block A (Boys)": {"enrolled": 320, "base_waste_g": 185.0},
    "Block B (Girls)": {"enrolled": 280, "base_waste_g": 135.0},
    "Block C (International)": {"enrolled": 180, "base_waste_g": 160.0},
}

MEAL_CONFIG = {
    "Breakfast": {"rate": 0.70, "prep_buffer": 0.16, "base_elapsed": 85},
    "Lunch": {"rate": 0.88, "prep_buffer": 0.22, "base_elapsed": 135},
    "Dinner": {"rate": 0.82, "prep_buffer": 0.20, "base_elapsed": 120},
}

DOW_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DOW_MULT = {
    "Monday": 0.98,
    "Tuesday": 0.99,
    "Wednesday": 1.00,
    "Thursday": 0.98,
    "Friday": 0.90,
    "Saturday": 0.68,
    "Sunday": 0.60,
}


def generate_synthetic_campus_dataset(days: int = 90, seed: int = 42) -> pd.DataFrame:
    """
    Generate a reproducible multi-hall synthetic campus dining & IoT telemetry dataset
    spanning `days` days across 4 dining halls and 3 daily meal services.
    """
    rng = np.random.default_rng(seed)
    end_date = datetime(2026, 11, 25)
    start_date = end_date - timedelta(days=days - 1)

    # Scheduled realistic academic & anomaly events across the 90-day window
    anomaly_spikes = {
        22: 92.0,   # Menu mismatch spike
        50: 78.0,   # Pre-vacation rush
        67: 84.0,   # Campus fest day leftovers
        80: 74.0,   # Delayed serving batch
    }

    records: List[Dict[str, Any]] = []

    for day_idx in range(days):
        curr_date = start_date + timedelta(days=day_idx)
        date_str = curr_date.strftime("%Y-%m-%d")
        dow = DOW_NAMES[curr_date.weekday()]
        dow_factor = DOW_MULT[dow]

        # Assign realistic academic period blocks
        if 32 <= day_idx <= 38 or 72 <= day_idx <= 78:
            academic_period = "Exam Week"
            acad_factor = 1.12
        elif 39 <= day_idx <= 42 or 79 <= day_idx <= 81:
            academic_period = "Post-Exam"
            acad_factor = 0.85
        elif curr_date.weekday() >= 5:
            academic_period = "Weekend"
            acad_factor = 0.95
        else:
            academic_period = "Regular Term"
            acad_factor = 1.00

        # Smooth seasonal temperature wave + daily weather state
        seasonal_temp = 29.0 - 7.0 * (day_idx / max(1, days - 1)) + float(rng.normal(0, 2.2))
        if day_idx in (10, 11, 27, 45, 46, 61):
            weather = "Monsoon Rain"
            weather_factor = 1.07
            temp_c = round(max(16.0, seasonal_temp - 3.5), 1)
        elif seasonal_temp >= 31.5:
            weather = "Hot"
            weather_factor = 0.95
            temp_c = round(seasonal_temp, 1)
        elif seasonal_temp <= 20.5:
            weather = "Cool"
            weather_factor = 1.02
            temp_c = round(seasonal_temp, 1)
        else:
            weather = "Clear"
            weather_factor = 1.00
            temp_c = round(seasonal_temp, 1)

        spike_bonus = anomaly_spikes.get(day_idx, 0.0)

        for hall_name, hall_meta in DINING_HALL_CONFIG.items():
            enrolled = hall_meta["enrolled"]
            base_waste = hall_meta["base_waste_g"]

            for meal_name, meal_meta in MEAL_CONFIG.items():
                # Turnout calculation with realistic stochastic variance
                eff_rate = min(
                    0.99,
                    max(0.25, meal_meta["rate"] * dow_factor * acad_factor * weather_factor + float(rng.normal(0, 0.025))),
                )
                actual_turnout = int(round(enrolled * eff_rate))

                # Kitchen preparation (historical baseline over-cooks by 16-26%)
                trad_buffer = meal_meta["prep_buffer"] + float(rng.uniform(-0.03, 0.06))
                expected_naive = enrolled * meal_meta["rate"] * (0.95 if dow_factor >= 0.9 else 0.72)
                prepared_portions = max(actual_turnout, int(round(expected_naive * (1.0 + trad_buffer))))
                surplus_portions = max(0, prepared_portions - actual_turnout)

                # Simulated FSSAI holding time & temperature check for surplus batches
                if surplus_portions > 0:
                    elapsed_mins = int(
                        np.clip(
                            meal_meta["base_elapsed"] + float(rng.normal(20, 58)),
                            30,
                            310,
                        )
                    )
                    storage_mode = rng.choice(["ambient", "hot_holding", "refrigerated"], p=[0.68, 0.24, 0.08])
                    if storage_mode == "hot_holding":
                        holding_temp = round(float(rng.normal(66.5, 4.5)), 1)
                        max_limit = 330 if holding_temp >= 65.0 else 240
                    elif storage_mode == "refrigerated":
                        holding_temp = round(float(rng.normal(4.2, 1.3)), 1)
                        max_limit = 1440 if holding_temp <= 5.0 else 240
                    else:
                        holding_temp = round(float(rng.normal(temp_c + 4.0, 3.0)), 1)
                        max_limit = 240

                    if elapsed_mins > max_limit:
                        fssai_status = "Rejected"
                    elif elapsed_mins > 150:
                        fssai_status = "Urgent"
                    else:
                        fssai_status = "Safe"
                else:
                    elapsed_mins = 0
                    holding_temp = round(temp_c, 1)
                    fssai_status = "No Surplus"

                donated_portions = surplus_portions if fssai_status in ("Safe", "Urgent") else 0
                rejected_portions = surplus_portions if fssai_status == "Rejected" else 0
                rescued_food_kg = round(donated_portions * 0.35, 2)
                rejected_food_kg = round(rejected_portions * 0.35, 2)

                # Plate waste telemetry (grams per diner)
                plate_waste_g = round(
                    max(
                        40.0,
                        base_waste
                        + (12.0 if meal_name == "Lunch" else (-15.0 if meal_name == "Breakfast" else 4.0))
                        + spike_bonus
                        + float(rng.normal(0, 14.0)),
                    ),
                    1,
                )
                plate_waste_kg = round((actual_turnout * plate_waste_g) / 1000.0, 2)
                composted_input_kg = round(plate_waste_kg + rejected_food_kg, 2)
                dry_biomass_kg = round(composted_input_kg * 0.15, 2)
                co2e_avoided_kg = round((rescued_food_kg + composted_input_kg) * 1.9, 2)
                water_saved_l = round(rescued_food_kg * 760.0, 1)
                cost_saved_inr = round(donated_portions * 42.5, 2)

                records.append({
                    "date": curr_date,
                    "date_str": date_str,
                    "day_of_week": dow,
                    "dining_hall": hall_name,
                    "meal_type": meal_name,
                    "academic_period": academic_period,
                    "weather": weather,
                    "temp_c": temp_c,
                    "enrolled_diners": enrolled,
                    "actual_turnout": actual_turnout,
                    "prepared_portions": prepared_portions,
                    "surplus_portions": surplus_portions,
                    "donated_portions": donated_portions,
                    "rejected_portions": rejected_portions,
                    "elapsed_mins": elapsed_mins,
                    "holding_temp_c": holding_temp,
                    "fssai_status": fssai_status,
                    "plate_waste_g_per_diner": plate_waste_g,
                    "plate_waste_kg": plate_waste_kg,
                    "rescued_food_kg": rescued_food_kg,
                    "composted_input_kg": composted_input_kg,
                    "dry_biomass_kg": dry_biomass_kg,
                    "co2e_avoided_kg": co2e_avoided_kg,
                    "water_saved_l": water_saved_l,
                    "cost_saved_inr": cost_saved_inr,
                })

    return pd.DataFrame(records)


def train_turnout_ml_model(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Train a real Scikit-Learn GradientBoostingRegressor on the synthetic dataset
    to forecast actual dining hall turnout. Returns metrics, test-set predictions,
    and aggregated feature importances.
    """
    if len(df) < 25:
        return {"ok": False, "error": "Insufficient rows for 80/20 ML train/test split (minimum 25 records required)."}

    cat_cols = ["dining_hall", "meal_type", "day_of_week", "academic_period", "weather"]
    num_cols = ["temp_c", "enrolled_diners"]
    feature_cols = cat_cols + num_cols

    X = df[feature_cols]
    y = df["actual_turnout"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, random_state=42)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", StandardScaler(), num_cols),
        ]
    )

    model = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("reg", GradientBoostingRegressor(n_estimators=120, learning_rate=0.08, max_depth=3, random_state=42)),
        ]
    )
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    r2 = float(r2_score(y_test, y_pred))
    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    non_zero = y_test > 0
    mape = float(np.mean(np.abs((y_test[non_zero] - y_pred[non_zero]) / y_test[non_zero])) * 100.0) if non_zero.any() else 0.0

    # Aggregate OneHot feature importances back to human-readable feature groups
    ohe = model.named_steps["prep"].named_transformers_["cat"]
    raw_names = list(ohe.get_feature_names_out(cat_cols)) + num_cols
    raw_imp = model.named_steps["reg"].feature_importances_

    group_labels = {
        "dining_hall": "Dining Hall / Capacity",
        "meal_type": "Meal Service Type",
        "day_of_week": "Day of Week",
        "academic_period": "Academic Period",
        "weather": "Weather Condition",
        "temp_c": "Ambient Temp (C)",
        "enrolled_diners": "Enrolled Diners",
    }
    grouped_imp: Dict[str, float] = {lbl: 0.0 for lbl in group_labels.values()}
    for name, imp_val in zip(raw_names, raw_imp):
        assigned = False
        for prefix, lbl in group_labels.items():
            if name == prefix or name.startswith(prefix + "_"):
                grouped_imp[lbl] += float(imp_val)
                assigned = True
                break
        if not assigned:
            grouped_imp[name] = float(imp_val)

    imp_df = pd.DataFrame(
        [{"Feature": k, "Importance": round(v * 100.0, 2)} for k, v in grouped_imp.items()]
    ).sort_values("Importance", ascending=False)

    eval_df = pd.DataFrame({
        "Actual Turnout": y_test.values,
        "Predicted Turnout": np.round(y_pred, 1),
        "Meal": X_test["meal_type"].values,
        "Dining Hall": X_test["dining_hall"].values,
        "Residual": np.round(y_test.values - y_pred, 1),
    })

    return {
        "ok": True,
        "model": model,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "r2": round(r2, 4),
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": round(mape, 2),
        "eval_df": eval_df,
        "importance_df": imp_df,
    }


def detect_plate_waste_anomalies(df: pd.DataFrame, z_threshold: float = 2.0) -> pd.DataFrame:
    """
    Aggregate daily plate waste per diner and detect statistical spike days
    using standard Z-score thresholding.
    """
    daily = (
        df.groupby("date", as_index=False)
        .agg(
            avg_waste_g=("plate_waste_g_per_diner", "mean"),
            total_waste_kg=("plate_waste_kg", "sum"),
            total_turnout=("actual_turnout", "sum"),
        )
        .sort_values("date")
    )
    mean_val = float(daily["avg_waste_g"].mean())
    std_val = float(daily["avg_waste_g"].std(ddof=0)) or 1.0
    daily["z_score"] = (daily["avg_waste_g"] - mean_val) / std_val
    daily["upper_control_g"] = round(mean_val + z_threshold * std_val, 1)
    daily["mean_g"] = round(mean_val, 1)
    daily["status"] = np.where(daily["z_score"] >= z_threshold, "Anomaly Spike", "Normal")
    daily["avg_waste_g"] = daily["avg_waste_g"].round(1)
    daily["z_score"] = daily["z_score"].round(2)
    return daily


def compute_correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute Pearson correlation matrix across key operational and environmental telemetry columns
    and return in long-form (Var1, Var2, Correlation) for heatmap plotting.
    """
    cols = {
        "temp_c": "Ambient Temp",
        "actual_turnout": "Turnout",
        "prepared_portions": "Prepared",
        "surplus_portions": "Surplus",
        "plate_waste_g_per_diner": "Plate Waste (g)",
        "donated_portions": "Donated",
        "co2e_avoided_kg": "CO2e Avoided",
    }
    sub = df[list(cols.keys())].rename(columns=cols)
    corr = sub.corr().round(2)
    corr_long = corr.reset_index().melt(id_vars="index", var_name="Variable Y", value_name="Correlation")
    corr_long = corr_long.rename(columns={"index": "Variable X"})
    return corr_long
