"""Shared calorie targets, food macros, and extra-food estimates.

Macro values are derived from backend/documents/food_nutrition_tables.md,
with additional common Indian meal items used by the planner.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Per default serving unless noted. Values: kcal, protein, carbs, fat, fiber, sodium_mg
FOOD_NUTRITION: Dict[str, Dict[str, float]] = {
    "oats": {"calories": 389.0, "protein": 16.9, "carbohydrates": 66.0, "fat": 6.9, "fiber": 10.6, "sodium_mg": 2.0, "serving_g": 100.0},
    "oats porridge": {"calories": 150.0, "protein": 6.0, "carbohydrates": 27.0, "fat": 3.0, "fiber": 4.0, "sodium_mg": 80.0},
    "oats upma": {"calories": 180.0, "protein": 6.5, "carbohydrates": 30.0, "fat": 4.0, "fiber": 4.5, "sodium_mg": 180.0},
    "oats khichdi": {"calories": 220.0, "protein": 8.0, "carbohydrates": 36.0, "fat": 4.5, "fiber": 5.0, "sodium_mg": 220.0},
    "idli": {"calories": 120.0, "protein": 3.0, "carbohydrates": 25.0, "fat": 0.5, "fiber": 1.5, "sodium_mg": 180.0},
    "ragi idli": {"calories": 130.0, "protein": 3.5, "carbohydrates": 26.0, "fat": 1.0, "fiber": 3.0, "sodium_mg": 160.0},
    "sambar": {"calories": 90.0, "protein": 4.0, "carbohydrates": 12.0, "fat": 3.0, "fiber": 2.5, "sodium_mg": 280.0},
    "rasam": {"calories": 45.0, "protein": 1.5, "carbohydrates": 7.0, "fat": 1.0, "fiber": 1.0, "sodium_mg": 240.0},
    "mint chutney": {"calories": 25.0, "protein": 0.6, "carbohydrates": 3.0, "fat": 1.0, "fiber": 0.8, "sodium_mg": 40.0},
    "cabbage": {"calories": 35.0, "protein": 1.5, "carbohydrates": 6.0, "fat": 0.4, "fiber": 2.5, "sodium_mg": 20.0},
    "moong dal": {"calories": 105.0, "protein": 7.0, "carbohydrates": 18.0, "fat": 0.5, "fiber": 4.0, "sodium_mg": 200.0},
    "yellow moong dal": {"calories": 105.0, "protein": 7.0, "carbohydrates": 18.0, "fat": 0.5, "fiber": 4.0, "sodium_mg": 200.0},
    "dal": {"calories": 105.0, "protein": 7.0, "carbohydrates": 18.0, "fat": 0.5, "fiber": 4.0, "sodium_mg": 220.0},
    "paneer": {"calories": 265.0, "protein": 18.0, "carbohydrates": 1.2, "fat": 20.0, "fiber": 0.0, "sodium_mg": 20.0, "serving_g": 100.0},
    "egg": {"calories": 78.0, "protein": 6.3, "carbohydrates": 0.6, "fat": 5.3, "fiber": 0.0, "sodium_mg": 62.0},
    "egg white": {"calories": 34.0, "protein": 7.2, "carbohydrates": 0.5, "fat": 0.1, "fiber": 0.0, "sodium_mg": 110.0},
    "boiled egg white curry": {"calories": 90.0, "protein": 14.0, "carbohydrates": 3.0, "fat": 2.0, "fiber": 0.5, "sodium_mg": 220.0},
    "ragi roti": {"calories": 115.0, "protein": 2.5, "carbohydrates": 24.0, "fat": 1.0, "fiber": 3.5, "sodium_mg": 80.0},
    "wheat roti": {"calories": 85.0, "protein": 3.0, "carbohydrates": 18.0, "fat": 0.5, "fiber": 2.0, "sodium_mg": 70.0},
    "phulka": {"calories": 85.0, "protein": 3.0, "carbohydrates": 18.0, "fat": 0.5, "fiber": 2.0, "sodium_mg": 70.0},
    "banana": {"calories": 89.0, "protein": 1.1, "carbohydrates": 22.8, "fat": 0.3, "fiber": 2.6, "sodium_mg": 1.0},
    "walnut": {"calories": 185.0, "protein": 4.3, "carbohydrates": 3.9, "fat": 18.5, "fiber": 1.9, "sodium_mg": 1.0, "serving_g": 28.0},
    "almond": {"calories": 164.0, "protein": 6.0, "carbohydrates": 6.1, "fat": 14.2, "fiber": 3.5, "sodium_mg": 0.0, "serving_g": 28.0},
    "makhana": {"calories": 106.0, "protein": 2.8, "carbohydrates": 18.0, "fat": 0.1, "fiber": 2.2, "sodium_mg": 5.0},
    "apple": {"calories": 52.0, "protein": 0.3, "carbohydrates": 14.0, "fat": 0.2, "fiber": 2.4, "sodium_mg": 1.0},
    "brown rice": {"calories": 110.0, "protein": 2.5, "carbohydrates": 23.0, "fat": 0.9, "fiber": 1.8, "sodium_mg": 5.0},
    "rice": {"calories": 130.0, "protein": 2.7, "carbohydrates": 28.0, "fat": 0.3, "fiber": 0.4, "sodium_mg": 1.0},
    "curd": {"calories": 60.0, "protein": 3.5, "carbohydrates": 4.7, "fat": 3.3, "fiber": 0.0, "sodium_mg": 46.0},
    "yogurt": {"calories": 60.0, "protein": 3.5, "carbohydrates": 4.7, "fat": 3.3, "fiber": 0.0, "sodium_mg": 46.0},
    "milk": {"calories": 90.0, "protein": 4.5, "carbohydrates": 7.0, "fat": 4.5, "fiber": 0.0, "sodium_mg": 65.0},
    "mixed vegetable sabzi": {"calories": 90.0, "protein": 2.5, "carbohydrates": 10.0, "fat": 4.0, "fiber": 3.5, "sodium_mg": 180.0},
    "cucumber salad": {"calories": 20.0, "protein": 0.8, "carbohydrates": 4.0, "fat": 0.1, "fiber": 1.0, "sodium_mg": 10.0},
    "khichdi": {"calories": 240.0, "protein": 8.0, "carbohydrates": 40.0, "fat": 4.0, "fiber": 4.5, "sodium_mg": 250.0},
    "pumpkin": {"calories": 40.0, "protein": 1.0, "carbohydrates": 8.0, "fat": 0.2, "fiber": 1.5, "sodium_mg": 80.0},
    "lauki": {"calories": 35.0, "protein": 0.6, "carbohydrates": 6.0, "fat": 0.2, "fiber": 1.5, "sodium_mg": 70.0},
    "bottle gourd": {"calories": 35.0, "protein": 0.6, "carbohydrates": 6.0, "fat": 0.2, "fiber": 1.5, "sodium_mg": 70.0},
    "ginger tea": {"calories": 8.0, "protein": 0.1, "carbohydrates": 1.5, "fat": 0.0, "fiber": 0.0, "sodium_mg": 5.0},
    "chamomile tea": {"calories": 2.0, "protein": 0.0, "carbohydrates": 0.5, "fat": 0.0, "fiber": 0.0, "sodium_mg": 2.0},
    "roasted chana": {"calories": 120.0, "protein": 6.0, "carbohydrates": 18.0, "fat": 2.0, "fiber": 5.0, "sodium_mg": 180.0},
    "besan": {"calories": 180.0, "protein": 8.0, "carbohydrates": 22.0, "fat": 6.0, "fiber": 4.0, "sodium_mg": 160.0},
    "chilla": {"calories": 180.0, "protein": 8.0, "carbohydrates": 22.0, "fat": 6.0, "fiber": 4.0, "sodium_mg": 160.0},
    "dalia": {"calories": 160.0, "protein": 5.0, "carbohydrates": 32.0, "fat": 1.5, "fiber": 4.0, "sodium_mg": 90.0},
    "fish": {"calories": 140.0, "protein": 20.0, "carbohydrates": 0.0, "fat": 6.0, "fiber": 0.0, "sodium_mg": 70.0, "serving_g": 80.0},
    "salmon": {"calories": 165.0, "protein": 18.0, "carbohydrates": 0.0, "fat": 10.0, "fiber": 0.0, "sodium_mg": 50.0, "serving_g": 80.0},
    "vegetable soup": {"calories": 70.0, "protein": 2.0, "carbohydrates": 10.0, "fat": 1.5, "fiber": 2.5, "sodium_mg": 180.0},
    "rice porridge": {"calories": 140.0, "protein": 2.5, "carbohydrates": 30.0, "fat": 0.5, "fiber": 0.6, "sodium_mg": 80.0},
    "tofu": {"calories": 76.0, "protein": 8.0, "carbohydrates": 1.9, "fat": 4.8, "fiber": 0.3, "sodium_mg": 7.0, "serving_g": 100.0},
    "papad": {"calories": 50.0, "protein": 3.0, "carbohydrates": 8.0, "fat": 0.5, "fiber": 1.0, "sodium_mg": 450.0},
    "pickle": {"calories": 30.0, "protein": 0.5, "carbohydrates": 3.0, "fat": 2.0, "fiber": 0.5, "sodium_mg": 700.0},
    "namkeen": {"calories": 150.0, "protein": 3.0, "carbohydrates": 14.0, "fat": 9.0, "fiber": 1.0, "sodium_mg": 500.0},
}

DEFAULT_MACROS = {
    "calories": 120.0,
    "protein": 3.0,
    "carbohydrates": 18.0,
    "fat": 3.0,
    "fiber": 1.5,
    "sodium_mg": 120.0,
}

SUGARY_KEYWORDS = [
    "sweet", "sugar", "samosa", "chocolate", "cake", "ice cream",
    "jalebi", "gulab jamun", "halwa", "laddu", "ladoo",
]


def compute_calorie_target(profile: Any) -> float:
    """Shared elderly calorie target used by planner and dashboard."""
    gender = (getattr(profile, "gender", "") or "").lower()
    activity = (getattr(profile, "activity_level", "") or "").lower()
    target = 1900.0 if gender == "male" else 1650.0
    if activity == "sedentary":
        target -= 150
    elif "active" in activity:
        target += 150
    return float(target)


def compute_macro_targets(profile: Any, meds: Any = None) -> Dict[str, float]:
    calories = compute_calorie_target(profile)
    kidney = bool(meds and getattr(meds, "kidney_disease", False))
    diabetes = bool(meds and getattr(meds, "diabetes", False))
    heart = bool(meds and getattr(meds, "heart_disease", False))
    return {
        "calories": calories,
        "protein": 45.0 if kidney else 60.0,
        "carbohydrates": 180.0 if diabetes else 240.0,
        "fat": 45.0 if heart else 60.0,
        "fiber": 28.0,
    }


def _matched_food_keys(text: str) -> List[str]:
    lowered = (text or "").lower()
    matches = [key for key in FOOD_NUTRITION if key in lowered]
    kept: List[str] = []
    for key in sorted(matches, key=len, reverse=True):
        if any(key != other and key in other for other in kept):
            continue
        kept.append(key)
    # Idli is a rice-lentil cake; do not also count a separate rice serving unless rice is a side.
    if any("idli" in key for key in kept) and "rice" in kept and "with rice" not in lowered:
        kept = [key for key in kept if key != "rice"]
    return kept


def _lookup_food(name: str) -> Dict[str, float]:
    keys = _matched_food_keys(name)
    if not keys:
        return dict(DEFAULT_MACROS)
    totals = {"calories": 0.0, "protein": 0.0, "carbohydrates": 0.0, "fat": 0.0, "fiber": 0.0, "sodium_mg": 0.0}
    serving_g = None
    for key in keys:
        food = FOOD_NUTRITION[key]
        for field in totals:
            totals[field] += float(food.get(field, 0.0))
        if food.get("serving_g") and serving_g is None:
            serving_g = food["serving_g"]
    if serving_g:
        totals["serving_g"] = serving_g
    return totals


def _quantity_multiplier(quantity: str, food: Dict[str, float], name: str = "") -> float:
    qty = (quantity or "1").lower()
    name_l = (name or "").lower()
    grams = re.search(r"(\d+(?:\.\d+)?)\s*g", qty)
    if grams and food.get("serving_g"):
        return max(float(grams.group(1)) / float(food["serving_g"]), 0.25)

    # Table rows already describe a typical serving (Idli 2 pcs, banana 1 medium).
    if "idli" in name_l and "2" in qty:
        return 1.0
    if any(token in name_l for token in ["banana", "roti", "phulka", "ragi roti"]) and re.search(r"\b1\b", qty):
        return 1.0

    pcs = re.search(r"(\d+(?:\.\d+)?)\s*(pcs|pc|pieces|piece)", qty)
    if pcs:
        count = float(pcs.group(1))
        if "idli" in name_l:
            return max(count / 2.0, 0.25)
        return max(count, 0.25)

    if "1/2" in qty or "half" in qty or "smaller portion" in qty:
        return 0.5
    return 1.0


def macros_for_item(name: str, quantity: str = "1 serving") -> Dict[str, float]:
    combined = f"{name or ''} {quantity or ''}".strip()
    food = _lookup_food(combined)
    factor = _quantity_multiplier(quantity, food, combined)
    return {
        "calories": round(food["calories"] * factor, 1),
        "protein": round(food["protein"] * factor, 1),
        "carbohydrates": round(food["carbohydrates"] * factor, 1),
        "fat": round(food["fat"] * factor, 1),
        "fiber": round(food["fiber"] * factor, 1),
        "sodium_mg": round(food.get("sodium_mg", 120.0) * factor, 1),
    }


def compute_meal_macros(food_items: Iterable[Dict[str, Any]]) -> Dict[str, float]:
    totals = {"calories": 0.0, "protein": 0.0, "carbohydrates": 0.0, "fat": 0.0, "fiber": 0.0, "sodium_mg": 0.0}
    items = list(food_items or [])
    if not items:
        return {k: round(v, 1) for k, v in DEFAULT_MACROS.items()}
    for item in items:
        macros = macros_for_item(item.get("name", ""), item.get("quantity", "1 serving"))
        for key in totals:
            totals[key] += macros[key]
    return {k: round(v, 1) for k, v in totals.items()}


def apply_macros_to_meal(meal: Dict[str, Any]) -> Dict[str, Any]:
    macros = compute_meal_macros(meal.get("food_items") or [])
    meal["calories"] = macros["calories"]
    meal["protein"] = macros["protein"]
    meal["carbohydrates"] = macros["carbohydrates"]
    meal["fat"] = macros["fat"]
    meal["fiber"] = macros["fiber"]
    meal["sodium_mg"] = macros["sodium_mg"]
    return meal


def estimate_extra_food(name: str, quantity: str = "1 portion") -> Dict[str, float]:
    lowered = (name or "").lower()
    if any(w in lowered for w in ["sweet", "sugar", "jalebi", "gulab", "chocolate", "cake", "ice cream"]):
        return {"calories": 200.0, "protein": 1.0, "carbohydrates": 35.0, "fat": 8.0, "fiber": 0.5}
    if any(w in lowered for w in ["samosa", "pakora", "fried", "papad", "pickle", "namkeen"]):
        return {"calories": 250.0, "protein": 3.0, "carbohydrates": 25.0, "fat": 15.0, "fiber": 1.5}
    looked_up = macros_for_item(name, quantity)
    if looked_up["calories"] != DEFAULT_MACROS["calories"] or any(k in lowered for k in FOOD_NUTRITION):
        return {
            "calories": looked_up["calories"],
            "protein": looked_up["protein"],
            "carbohydrates": looked_up["carbohydrates"],
            "fat": looked_up["fat"],
            "fiber": looked_up["fiber"],
        }
    return {"calories": 120.0, "protein": 2.0, "carbohydrates": 15.0, "fat": 4.0, "fiber": 1.0}


def is_sugary_food(name: str) -> bool:
    lowered = (name or "").lower()
    return any(w in lowered for w in SUGARY_KEYWORDS)
