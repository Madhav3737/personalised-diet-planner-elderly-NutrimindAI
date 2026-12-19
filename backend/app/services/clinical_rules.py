"""Deterministic clinical vetoes applied to both LLM and rule-based meal plans."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence

from app.services.nutrition import apply_macros_to_meal, compute_calorie_target, compute_meal_macros

MEAL_CATEGORIES = [
    "BREAKFAST",
    "MORNING_SNACK",
    "LUNCH",
    "EVENING_SNACK",
    "DINNER",
    "BEDTIME",
]

ALLERGEN_MAP = {
    "milk": ["milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "butter", "ghee", "buttermilk", "lassi", "cream", "dairy"],
    "dairy": ["milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "butter", "ghee", "buttermilk", "lassi", "cream", "dairy"],
    "lactose": ["milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "butter", "ghee", "buttermilk", "lassi", "cream"],
    "nut": ["almond", "almonds", "walnut", "walnuts", "peanut", "peanuts", "cashew", "cashews", "pistachio", "hazelnut", "pecan", "nut", "nuts"],
    "nuts": ["almond", "almonds", "walnut", "walnuts", "peanut", "peanuts", "cashew", "cashews", "pistachio", "hazelnut", "pecan", "nut", "nuts"],
    "peanut": ["peanut"],
    "almond": ["almond"],
    "walnut": ["walnut"],
    "cashew": ["cashew"],
    "egg": ["egg", "eggs", "omelette", "omelet"],
    "soy": ["soy", "soya", "tofu"],
    "gluten": ["wheat", "roti", "phulka", "dalia", "bread", "gluten"],
    "wheat": ["wheat", "roti", "phulka", "dalia", "bread"],
}

HIGH_SODIUM_TERMS = [
    "papad", "pappad", "pickle", "achar", "namkeen", "salted chana",
    "salted", "chips", "processed", "canned",
]

KIDNEY_FORBIDDEN_TERMS = [
    "milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "dairy", "buttermilk",
    "dal", "lentil", "khichdi", "chana", "chickpea", "chick pea", "besan",
    "almond", "walnut", "peanut", "cashew", "pistachio", "nuts",
    "banana", "coconut water", "sambar", "rasam", "potato", "coconut chutney",
]

SODIUM_DAILY_CAP_MG = 2000.0
KIDNEY_MIN_CALORIE_RATIO = 0.75

EGG_TERMS = ["egg", "eggs", "omelette", "omelet"]
MEAT_FISH_TERMS = [
    "chicken", "mutton", "lamb", "beef", "pork", "meat", "fish", "salmon",
    "prawn", "shrimp", "rohu", "katla", "pomfret", "mach", "keema",
]
DAIRY_TERMS = ["milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "butter", "ghee", "buttermilk", "lassi", "cream", "dairy"]

SAFE_FALLBACKS = [
    {"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"},
    {"name": "Cucumber Salad", "quantity": "1 plate"},
    {"name": "Apple slices", "quantity": "1/2 cup"},
    {"name": "Steamed Vegetable Soup", "quantity": "1 bowl"},
    {"name": "Plain Rice Porridge", "quantity": "1 bowl"},
    {"name": "Chamomile Tea (Warm)", "quantity": "1 cup"},
    {"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup"},
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _contains_term(name: str, term: str) -> bool:
    name_n = _normalize(name)
    term_n = _normalize(term)
    if not term_n:
        return False
    if " " in term_n:
        return term_n in name_n
    # Match simple plurals such as almonds, walnuts, eggs, nuts.
    return re.search(rf"\b{re.escape(term_n)}s?\b", name_n) is not None


def _contains_any(name: str, terms: Iterable[str]) -> bool:
    return any(_contains_term(name, term) for term in terms)


def expand_avoid_terms(allergies: Sequence[Any], preferences: Sequence[Any]) -> List[str]:
    terms: List[str] = []
    for allergy in allergies or []:
        raw = getattr(allergy, "allergy_name", allergy)
        key = _normalize(str(raw))
        if not key:
            continue
        terms.append(key)
        mapped = ALLERGEN_MAP.get(key)
        if mapped:
            terms.extend(mapped)
        else:
            for map_key, values in ALLERGEN_MAP.items():
                if map_key in key or key in map_key:
                    terms.extend(values)
    for pref in preferences or []:
        like_dislike = getattr(pref, "like_dislike", None)
        food_item = getattr(pref, "food_item", pref)
        if like_dislike and str(like_dislike).upper() != "DISLIKE":
            continue
        key = _normalize(str(food_item))
        if key:
            terms.append(key)
            mapped = ALLERGEN_MAP.get(key)
            if mapped:
                terms.extend(mapped)
    # unique, preserve order
    seen = set()
    unique = []
    for term in terms:
        if term not in seen:
            seen.add(term)
            unique.append(term)
    return unique


def diet_kind(profile: Any) -> str:
    pref = _normalize(getattr(profile, "food_preference", "") or "")
    if "vegan" in pref:
        return "vegan"
    if "egg" in pref:
        return "eggetarian"
    if "non" in pref:
        return "nonveg"
    if getattr(profile, "is_vegetarian", True):
        return "vegetarian"
    return "nonveg"


def item_blob(item: Any) -> str:
    if isinstance(item, dict):
        return f"{item.get('name', '')} {item.get('quantity', '')}".strip()
    return str(item or "")


def item_is_forbidden(
    name: str,
    profile: Any,
    meds: Optional[Any],
    avoid_terms: Sequence[str],
    quantity: str = "",
) -> bool:
    text = f"{name or ''} {quantity or ''}".strip()
    if _contains_any(text, avoid_terms):
        return True

    kind = diet_kind(profile)
    if kind == "vegetarian" and (_contains_any(text, EGG_TERMS) or _contains_any(text, MEAT_FISH_TERMS)):
        return True
    if kind == "eggetarian" and _contains_any(text, MEAT_FISH_TERMS):
        return True
    if kind == "vegan" and (
        _contains_any(text, EGG_TERMS)
        or _contains_any(text, MEAT_FISH_TERMS)
        or _contains_any(text, DAIRY_TERMS)
    ):
        return True

    hypertension = bool(meds and getattr(meds, "hypertension", False))
    heart = bool(meds and getattr(meds, "heart_disease", False))
    kidney = bool(meds and getattr(meds, "kidney_disease", False))
    if (hypertension or heart or kidney) and (
        _contains_any(text, HIGH_SODIUM_TERMS) or "roasted chana" in _normalize(text)
    ):
        return True
    if kidney and _contains_any(text, KIDNEY_FORBIDDEN_TERMS):
        return True
    return False


def _strip_forbidden_sides(quantity: str, profile: Any, meds: Optional[Any], avoid_terms: Sequence[str]) -> str:
    qty = quantity or ""
    replacements = [
        "sambar", "rasam", "pickle", "papad", "pappad", "namkeen",
        "dal", "curd", "yogurt", "milk", "banana",
    ]
    cleaned = qty
    for term in replacements:
        if item_is_forbidden("", profile, meds, avoid_terms, term) or _contains_any(term, avoid_terms):
            cleaned = re.sub(rf"\b(with\s+)?{re.escape(term)}s?\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;-")
    cleaned = re.sub(r"\bwith\s*$", "", cleaned, flags=re.IGNORECASE).strip(" ,;-")
    return cleaned or "1 serving"


def _substitute_for(
    name: str,
    category: str,
    profile: Any,
    meds: Optional[Any],
    avoid_terms: Sequence[str],
) -> Optional[Dict[str, str]]:
    kind = diet_kind(profile)
    kidney = bool(meds and getattr(meds, "kidney_disease", False))
    hypertension = bool(meds and getattr(meds, "hypertension", False))
    candidates: List[Dict[str, str]] = []

    lowered = _normalize(name)
    if _contains_any(name, DAIRY_TERMS) or "milk" in lowered:
        candidates.append({"name": "Chamomile Tea (Warm)", "quantity": "1 cup"})
        candidates.append({"name": "Apple slices", "quantity": "1/2 cup"})
    if _contains_any(name, ["banana"]):
        candidates.append({"name": "Apple slices", "quantity": "1/2 cup"})
    if _contains_any(name, ["dal", "lentil", "khichdi", "chana", "chickpea", "besan"]):
        candidates.append({"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"})
        candidates.append({"name": "Brown Rice", "quantity": "1 small cup"})
    if _contains_any(name, ["almond", "walnut", "peanut", "cashew", "nuts"]):
        candidates.append({"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup"})
    if _contains_any(name, EGG_TERMS + MEAT_FISH_TERMS):
        if kind == "nonveg":
            candidates.append({"name": "Grilled Fish", "quantity": "80g"})
        elif kind == "eggetarian":
            candidates.append({"name": "Boiled Egg White Curry", "quantity": "2 egg whites"})
        elif not kidney:
            candidates.append({"name": "Yellow Moong Dal", "quantity": "1 bowl"})
        candidates.append({"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"})
    if hypertension and _contains_any(name, HIGH_SODIUM_TERMS + ["roasted chana"]):
        candidates.append({"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup"})
    if category == "BEDTIME":
        candidates.append({"name": "Chamomile Tea (Warm)", "quantity": "1 cup"})
    candidates.extend(SAFE_FALLBACKS)

    for candidate in candidates:
        if not item_is_forbidden(candidate["name"], profile, meds, avoid_terms, candidate.get("quantity", "")):
            return dict(candidate)
    return None


def safe_fallback_item(profile: Any, meds: Optional[Any], avoid_terms: Sequence[str], category: str = "") -> Dict[str, str]:
    substitute = _substitute_for("", category, profile, meds, avoid_terms)
    if substitute:
        return substitute
    # Last resort still rechecked; cucumber is widely tolerated.
    fallback = {"name": "Cucumber Salad", "quantity": "1 plate"}
    if item_is_forbidden(fallback["name"], profile, meds, avoid_terms, fallback["quantity"]):
        fallback = {"name": "Warm Water", "quantity": "1 cup"}
    return fallback


def apply_clinical_vetoes(
    meals: List[Dict[str, Any]],
    profile: Any,
    meds: Optional[Any] = None,
    allergies: Optional[Sequence[Any]] = None,
    preferences: Optional[Sequence[Any]] = None,
) -> List[Dict[str, Any]]:
    """Filter unsafe foods, substitute, recheck, then recompute macros. Never emit unfiltered items."""
    avoid_terms = expand_avoid_terms(allergies or [], preferences or [])
    cleaned_meals: List[Dict[str, Any]] = []

    for meal in meals:
        category = meal.get("category", "")
        kept: List[Dict[str, Any]] = []
        for item in meal.get("food_items") or []:
            name = item.get("name", "")
            quantity = item.get("quantity", "")
            name_forbidden = item_is_forbidden(name, profile, meds, avoid_terms)
            combined_forbidden = item_is_forbidden(name, profile, meds, avoid_terms, quantity)
            if name_forbidden:
                substitute = _substitute_for(name, category, profile, meds, avoid_terms)
                if substitute and not item_is_forbidden(
                    substitute["name"], profile, meds, avoid_terms, substitute.get("quantity", "")
                ):
                    # Recheck substitute against the full veto set before keeping it.
                    if not any(_normalize(existing.get("name", "")) == _normalize(substitute["name"]) for existing in kept):
                        kept.append(substitute)
                continue
            if combined_forbidden:
                rewritten = dict(item)
                rewritten["quantity"] = _strip_forbidden_sides(quantity, profile, meds, avoid_terms)
                if item_is_forbidden(rewritten.get("name", ""), profile, meds, avoid_terms, rewritten.get("quantity", "")):
                    substitute = _substitute_for(item_blob(item), category, profile, meds, avoid_terms)
                    if substitute and not item_is_forbidden(
                        substitute["name"], profile, meds, avoid_terms, substitute.get("quantity", "")
                    ):
                        if not any(_normalize(existing.get("name", "")) == _normalize(substitute["name"]) for existing in kept):
                            kept.append(substitute)
                    continue
                kept.append(rewritten)
                continue
            kept.append(item)

        # Recheck the assembled list in case a substitute collided with another restriction.
        rechecked = [
            item for item in kept
            if not item_is_forbidden(item.get("name", ""), profile, meds, avoid_terms, item.get("quantity", ""))
        ]
        if not rechecked:
            rechecked = [safe_fallback_item(profile, meds, avoid_terms, category)]
            rechecked = [
                item for item in rechecked
                if not item_is_forbidden(item.get("name", ""), profile, meds, avoid_terms, item.get("quantity", ""))
            ] or [{"name": "Warm Water", "quantity": "1 cup"}]

        meal["food_items"] = rechecked
        apply_macros_to_meal(meal)
        cleaned_meals.append(meal)

    cleaned_meals = _enforce_sodium_cap(cleaned_meals, profile, meds, avoid_terms)
    if meds and getattr(meds, "kidney_disease", False):
        cleaned_meals = _enrich_kidney_plan(cleaned_meals, profile, meds, allergies or [], preferences or [])
        cleaned_meals = _enforce_sodium_cap(cleaned_meals, profile, meds, avoid_terms)
    return cleaned_meals


def _enforce_sodium_cap(
    meals: List[Dict[str, Any]],
    profile: Any,
    meds: Optional[Any],
    avoid_terms: Sequence[str],
) -> List[Dict[str, Any]]:
    needs_cap = bool(meds and (
        getattr(meds, "hypertension", False)
        or getattr(meds, "heart_disease", False)
        or getattr(meds, "kidney_disease", False)
    ))
    if not needs_cap:
        return meals

    def total_sodium() -> float:
        return sum(float(m.get("sodium_mg") or 0.0) for m in meals)

    guard = 0
    while total_sodium() > SODIUM_DAILY_CAP_MG and guard < 12:
        guard += 1
        worst_meal = max(meals, key=lambda m: float(m.get("sodium_mg") or 0.0))
        items = list(worst_meal.get("food_items") or [])
        if not items:
            break
        # Drop the highest-sodium item and replace with a low-sodium veto-safe food.
        scored = []
        for item in items:
            macros = compute_meal_macros([item])
            scored.append((macros.get("sodium_mg", 0.0), item))
        scored.sort(key=lambda x: x[0], reverse=True)
        victim = scored[0][1]
        replacement = {"name": "Cucumber Salad", "quantity": "1 plate"}
        if item_is_forbidden(replacement["name"], profile, meds, avoid_terms, replacement["quantity"]):
            replacement = safe_fallback_item(profile, meds, avoid_terms, worst_meal.get("category", ""))
        worst_meal["food_items"] = [item for item in items if item is not victim] + [replacement]
        apply_macros_to_meal(worst_meal)
    return meals


def _kidney_safe_addons(profile: Any, meds: Optional[Any], allergies: Sequence[Any], preferences: Sequence[Any]) -> List[Dict[str, str]]:
    avoid_terms = expand_avoid_terms(allergies, preferences)
    kind = diet_kind(profile)
    candidates = [
        {"name": "Steamed Rice", "quantity": "1 cup"},
        {"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"},
        {"name": "Cucumber Salad", "quantity": "1 plate"},
        {"name": "Apple slices", "quantity": "1/2 cup"},
        {"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup"},
        {"name": "Cabbage Poriyal", "quantity": "1 bowl"},
    ]
    if kind in {"eggetarian", "nonveg"}:
        candidates.insert(0, {"name": "Boiled Egg White Curry", "quantity": "2 egg whites"})
    if kind == "nonveg":
        candidates.insert(0, {"name": "Grilled Fish", "quantity": "80g"})
    safe = []
    for item in candidates:
        if not item_is_forbidden(item["name"], profile, meds, avoid_terms, item["quantity"]):
            safe.append(item)
    return safe


def _enrich_kidney_plan(
    meals: List[Dict[str, Any]],
    profile: Any,
    meds: Optional[Any],
    allergies: Sequence[Any],
    preferences: Sequence[Any],
) -> List[Dict[str, Any]]:
    """Keep CKD days from collapsing into tea-only meals after vetoes."""
    target_cal = compute_calorie_target(profile)
    weight = float(getattr(profile, "weight", 60.0) or 60.0)
    protein_low = 0.6 * weight
    protein_high = 0.8 * weight
    addons = _kidney_safe_addons(profile, meds, allergies, preferences)
    if not addons:
        return meals

    def totals():
        calories = sum(float(m.get("calories") or 0.0) for m in meals)
        protein = sum(float(m.get("protein") or 0.0) for m in meals)
        return calories, protein

    calories, protein = totals()
    idx = 0
    meal_cycle = [m for m in meals if m.get("category") != "BEDTIME"] or meals
    guard = 0
    while (calories < target_cal * KIDNEY_MIN_CALORIE_RATIO or protein < protein_low) and guard < 18:
        guard += 1
        meal = meal_cycle[idx % len(meal_cycle)]
        addon = dict(addons[idx % len(addons)])
        meal.setdefault("food_items", []).append(addon)
        apply_macros_to_meal(meal)
        calories, protein = totals()
        idx += 1
        if protein > protein_high and calories >= target_cal * KIDNEY_MIN_CALORIE_RATIO:
            break
    return meals


def validate_meal_plan_schema(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    meals = data.get("meals")
    if not isinstance(meals, list) or len(meals) < 6:
        return False
    categories = []
    for meal in meals:
        if not isinstance(meal, dict):
            return False
        category = meal.get("category")
        food_items = meal.get("food_items")
        if category not in MEAL_CATEGORIES:
            return False
        if not isinstance(food_items, list) or not food_items:
            return False
        for item in food_items:
            if not isinstance(item, dict) or not item.get("name"):
                return False
        for field in ("calories", "protein", "carbohydrates", "fat", "fiber"):
            if field not in meal:
                return False
            try:
                float(meal[field])
            except (TypeError, ValueError):
                return False
        categories.append(category)
    return set(MEAL_CATEGORIES).issubset(set(categories))


def veto_safe_protein_item(profile: Any, meds: Optional[Any], allergies: Sequence[Any], preferences: Sequence[Any]) -> Optional[Dict[str, str]]:
    avoid_terms = expand_avoid_terms(allergies, preferences)
    kind = diet_kind(profile)
    kidney = bool(meds and getattr(meds, "kidney_disease", False))
    candidates = []
    if kind == "nonveg":
        candidates.append({"name": "Grilled Fish", "quantity": "80g"})
        candidates.append({"name": "Boiled Egg White Curry", "quantity": "2 egg whites"})
    if kind in {"nonveg", "eggetarian"}:
        candidates.append({"name": "Boiled Egg White Curry", "quantity": "2 egg whites"})
    if kind == "vegan" and not kidney:
        candidates.append({"name": "Tofu", "quantity": "80g"})
        candidates.append({"name": "Yellow Moong Dal", "quantity": "1 bowl"})
    if kind in {"vegetarian", "eggetarian"} and not kidney:
        candidates.append({"name": "Yellow Moong Dal", "quantity": "1 bowl"})
        candidates.append({"name": "Low-fat Curd/Yogurt", "quantity": "1 small cup"})
    if not kidney:
        candidates.append({"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup"})
    for candidate in candidates:
        if not item_is_forbidden(candidate["name"], profile, meds, avoid_terms, candidate.get("quantity", "")):
            return candidate
    return None
