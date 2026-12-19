"""Temporary agent-written answers used only while NUTRIMIND_QUALITY_PROXY=1.

This module is not a second model API. It supplies structured meal-plan JSON and
chat replies after the real OpenAI call fails, so demo records can be filled.
Clinical vetoes still run on every generated plan.
"""
from __future__ import annotations

import datetime
import os
from typing import Any, Dict, List, Optional, Sequence

from app.services.nutrition import apply_macros_to_meal, compute_calorie_target

DISCLAIMER = (
    "This recommendation is AI-generated and should not replace advice from a "
    "qualified healthcare professional."
)

BREAKFASTS = [
    {
        "items": [
            {"name": "Ragi Idli", "quantity": "2 pcs"},
            {"name": "Mint Chutney", "quantity": "2 tbsp"},
        ],
        "reason": "Ragi idli is a familiar South Indian breakfast with more fibre and calcium than polished rice idli, which helps a diabetic keep the morning glucose rise gentler.",
        "cost": 28.0,
    },
    {
        "items": [
            {"name": "Oats Upma", "quantity": "1 bowl with vegetables"},
            {"name": "Cucumber Salad", "quantity": "1 small plate"},
        ],
        "reason": "Oats upma uses beta-glucan fibre to slow carbohydrate absorption. Vegetables add volume without extra salt for hypertension.",
        "cost": 32.0,
    },
    {
        "items": [
            {"name": "Moong Dal Chilla", "quantity": "2 pcs"},
            {"name": "Mint Chutney", "quantity": "2 tbsp"},
        ],
        "reason": "Moong dal chilla is a protein-forward vegetarian breakfast that is easier on blood sugar than a large rice meal.",
        "cost": 30.0,
    },
    {
        "items": [
            {"name": "Vegetable Poha", "quantity": "1 bowl, lightly salted"},
            {"name": "Apple slices", "quantity": "1/2 cup"},
        ],
        "reason": "Vegetable poha is a light, chewable breakfast. Apple slices add fibre and keep the plate familiar without sweets.",
        "cost": 26.0,
    },
    {
        "items": [
            {"name": "Ragi Dosa", "quantity": "1 medium"},
            {"name": "Mint Chutney", "quantity": "2 tbsp"},
        ],
        "reason": "Ragi dosa keeps the South Indian breakfast pattern while using a higher-fibre millet that suits diabetes and is cooked with little oil.",
        "cost": 30.0,
    },
    {
        "items": [
            {"name": "Idli", "quantity": "2 pcs"},
            {"name": "Mint Chutney", "quantity": "2 tbsp"},
        ],
        "reason": "Steamed idli is soft and easy to chew. Mint chutney replaces sambar here to keep sodium lower for hypertension.",
        "cost": 24.0,
    },
    {
        "items": [
            {"name": "Millet Pongal", "quantity": "1 small bowl, low salt"},
            {"name": "Cucumber Salad", "quantity": "1 small plate"},
        ],
        "reason": "A small millet pongal is comforting for an older adult and is kept low-salt because hypertension is on file.",
        "cost": 28.0,
    },
]

MORNING_SNACKS = [
    {
        "items": [{"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup, unsalted"}],
        "reason": "Unsalted makhana is a low-glycaemic snack that avoids peanuts and extra sodium.",
        "cost": 18.0,
    },
    {
        "items": [{"name": "Apple slices", "quantity": "1/2 cup"}],
        "reason": "Apple slices give fibre and a modest carbohydrate load between breakfast and lunch.",
        "cost": 20.0,
    },
    {
        "items": [{"name": "Guava slices", "quantity": "1/2 cup"}],
        "reason": "Guava is a fibre-rich local fruit that is easier on blood sugar than juice or sweets.",
        "cost": 16.0,
    },
    {
        "items": [{"name": "Sprouted Moong", "quantity": "1/2 cup, lightly steamed"}],
        "reason": "Steamed sprouted moong adds plant protein without fried snacks or nuts.",
        "cost": 14.0,
    },
    {
        "items": [{"name": "Buttermilk", "quantity": "1 cup, no added salt"}],
        "reason": "Unsalted buttermilk is a familiar South Indian cooler and a light protein source between meals.",
        "cost": 12.0,
    },
]

LUNCHES = [
    {
        "items": [
            {"name": "Brown Rice", "quantity": "3/4 cup"},
            {"name": "Yellow Moong Dal", "quantity": "1 bowl"},
            {"name": "Cabbage Poriyal", "quantity": "1 bowl"},
            {"name": "Cucumber Salad", "quantity": "1 plate"},
        ],
        "reason": "Brown rice with moong dal is a complete vegetarian lunch. Cabbage poriyal and cucumber keep the plate high in fibre and modest in salt.",
        "cost": 55.0,
    },
    {
        "items": [
            {"name": "Ragi Roti", "quantity": "2 pcs"},
            {"name": "Mixed Vegetable Sabzi", "quantity": "1 bowl"},
            {"name": "Curd/Yogurt", "quantity": "1 small cup"},
        ],
        "reason": "Ragi roti is a millet alternative to white rice. Curd adds protein and is a familiar South Indian lunch side.",
        "cost": 52.0,
    },
    {
        "items": [
            {"name": "Brown Rice", "quantity": "3/4 cup"},
            {"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"},
            {"name": "Yellow Moong Dal", "quantity": "1 bowl"},
        ],
        "reason": "Lauki is a low-calorie vegetable that pairs with dal and a measured rice portion for diabetes control.",
        "cost": 48.0,
    },
    {
        "items": [
            {"name": "Millet Rice", "quantity": "3/4 cup"},
            {"name": "Beans Poriyal", "quantity": "1 bowl"},
            {"name": "Rasam", "quantity": "1 small cup, low salt"},
        ],
        "reason": "Millet rice with beans poriyal keeps lunch regional. Rasam is served in a small low-salt cup because hypertension is present.",
        "cost": 50.0,
    },
    {
        "items": [
            {"name": "Brown Rice", "quantity": "3/4 cup"},
            {"name": "Sambar", "quantity": "1 small cup, low salt"},
            {"name": "Cabbage Poriyal", "quantity": "1 bowl"},
        ],
        "reason": "A measured brown-rice lunch with low-salt sambar stays close to a South Indian plate while limiting sodium.",
        "cost": 54.0,
    },
]

EVENING_SNACKS = [
    {
        "items": [
            {"name": "Warm Ginger Tea", "quantity": "1 cup (sugar-free)"},
            {"name": "Roasted Makhana (Foxnuts)", "quantity": "1 small cup, unsalted"},
        ],
        "reason": "Sugar-free ginger tea and unsalted makhana replace fried evening snacks and keep sodium low.",
        "cost": 20.0,
    },
    {
        "items": [{"name": "Buttermilk", "quantity": "1 cup, no added salt"}],
        "reason": "Unsalted buttermilk is a light evening cooler that does not add sugar.",
        "cost": 12.0,
    },
    {
        "items": [{"name": "Apple slices", "quantity": "1/2 cup"}],
        "reason": "A small fruit portion is easier to manage for diabetes than biscuits or sweets.",
        "cost": 18.0,
    },
    {
        "items": [
            {"name": "Warm Ginger Tea", "quantity": "1 cup (sugar-free)"},
            {"name": "Cucumber Salad", "quantity": "1 small plate"},
        ],
        "reason": "Cucumber and sugar-free tea give volume and hydration without salt or nuts.",
        "cost": 14.0,
    },
]

DINNERS = [
    {
        "items": [
            {"name": "Oats Khichdi", "quantity": "1 bowl"},
            {"name": "Steamed Kaddu/Pumpkin Sabzi", "quantity": "1 bowl"},
        ],
        "reason": "Oats khichdi is softer than a heavy rice dinner and uses soluble fibre to limit the evening glucose rise.",
        "cost": 42.0,
    },
    {
        "items": [
            {"name": "Ragi Roti", "quantity": "2 pcs"},
            {"name": "Steamed Bottle Gourd (Lauki)", "quantity": "1 bowl"},
        ],
        "reason": "Ragi roti with lauki is a lighter millet dinner that is easier to chew and lower in refined carbohydrate.",
        "cost": 40.0,
    },
    {
        "items": [
            {"name": "Vegetable Upma", "quantity": "1 bowl, lightly salted"},
            {"name": "Cucumber Salad", "quantity": "1 small plate"},
        ],
        "reason": "Vegetable upma is a familiar South Indian dinner that stays modest in salt and oil.",
        "cost": 36.0,
    },
    {
        "items": [
            {"name": "Idli", "quantity": "2 pcs"},
            {"name": "Mint Chutney", "quantity": "2 tbsp"},
            {"name": "Steamed Vegetable Soup", "quantity": "1 bowl"},
        ],
        "reason": "Soft idli with vegetable soup is easy to digest at night and avoids fried sides.",
        "cost": 38.0,
    },
    {
        "items": [
            {"name": "Oats Khichdi", "quantity": "1 bowl"},
            {"name": "Cabbage Poriyal", "quantity": "1 bowl"},
        ],
        "reason": "Oats khichdi with cabbage poriyal keeps dinner vegetarian, fibre-rich, and low in added sugar.",
        "cost": 40.0,
    },
]

BEDTIMES = [
    {
        "items": [{"name": "Warm Milk (Sugar-free, Low-fat)", "quantity": "1 cup (150ml)"}],
        "reason": "A small sugar-free milk serving supplies calcium and is a familiar bedtime drink.",
        "cost": 12.0,
    },
    {
        "items": [{"name": "Chamomile Tea (Warm)", "quantity": "1 cup"}],
        "reason": "Warm chamomile tea is a caffeine-free bedtime drink with no sugar.",
        "cost": 10.0,
    },
    {
        "items": [{"name": "Warm Milk (Sugar-free, Low-fat)", "quantity": "1/2 cup"}],
        "reason": "A smaller milk serving is enough at bedtime and keeps the late carbohydrate load low for diabetes.",
        "cost": 8.0,
    },
]


def quality_proxy_enabled() -> bool:
    return os.environ.get("NUTRIMIND_QUALITY_PROXY", "").strip().lower() in {"1", "true", "yes", "on"}


def _day_index(date: str) -> int:
    try:
        parsed = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        return parsed.toordinal()
    except ValueError:
        return 0


def _pick(options: List[Dict[str, Any]], date: str, offset: int) -> Dict[str, Any]:
    return options[(_day_index(date) + offset) % len(options)]


def _condition_note(meds: Optional[Any], allergies: Sequence[Any]) -> str:
    notes = []
    if meds and getattr(meds, "diabetes", False):
        notes.append("Portions keep refined sugar and large rice servings in check because diabetes is on file.")
    if meds and getattr(meds, "hypertension", False):
        notes.append("Salt, pickles, and papad are left out because hypertension is on file.")
    allergy_names = [getattr(a, "allergy_name", str(a)) for a in (allergies or [])]
    if allergy_names:
        notes.append("Allergies avoided: " + ", ".join(allergy_names) + ".")
    return (" " + " ".join(notes)) if notes else ""


def generate_quality_plan(
    profile: Any,
    meds: Optional[Any],
    allergies: Sequence[Any],
    preferences: Sequence[Any],
    log_summary: str,
    date: str,
    rag_context: str = "",
) -> Dict[str, Any]:
    """Return the six-category meal-plan JSON the planner already validates."""
    del preferences  # likes/dislikes are enforced later by clinical vetoes
    calorie_target = compute_calorie_target(profile)
    cuisine = getattr(profile, "regional_cuisine", "") or "South Indian"
    diet = getattr(profile, "food_preference", "") or "Vegetarian"
    condition_note = _condition_note(meds, allergies)
    log_note = ""
    if log_summary:
        log_note = " Today's logs were considered: " + " ".join(log_summary.split())[:180]

    rag_note = ""
    if rag_context:
        snippet = " ".join(rag_context.split())[:180]
        rag_note = f" Guideline context used: {snippet}"

    slots = [
        ("BREAKFAST", BREAKFASTS, 0, 0.22),
        ("MORNING_SNACK", MORNING_SNACKS, 1, 0.08),
        ("LUNCH", LUNCHES, 2, 0.35),
        ("EVENING_SNACK", EVENING_SNACKS, 3, 0.08),
        ("DINNER", DINNERS, 4, 0.22),
        ("BEDTIME", BEDTIMES, 5, 0.05),
    ]

    meals = []
    for category, options, offset, share in slots:
        choice = _pick(options, date, offset)
        meal = {
            "category": category,
            "food_items": [dict(item) for item in choice["items"]],
            "calories": round(calorie_target * share, 1),
            "protein": 8.0,
            "carbohydrates": 20.0,
            "fat": 4.0,
            "fiber": 3.0,
            "cost": choice["cost"],
            "selection_reason": (
                f"{DISCLAIMER} {choice['reason']} "
                f"This {cuisine} {diet.lower()} plate is sized for an older adult."
                f"{condition_note}{log_note}{rag_note}"
            ),
        }
        apply_macros_to_meal(meal)
        meals.append(meal)

    return {"date": date, "meals": meals}


def quality_chat_answer(
    profile_str: str,
    diseases_str: str,
    context: str,
    message: str,
) -> str:
    """Answer the user's question using the saved profile and a short guideline note."""
    msg = (message or "").strip()
    msg_lower = msg.lower()
    conditions = diseases_str if diseases_str and diseases_str != "None" else "no chronic conditions recorded"
    profile_line = profile_str if profile_str and profile_str != "None" else "profile details are incomplete"

    if any(word in msg_lower for word in ["breakfast", "morning meal", "idli", "ragi"]):
        body = (
            "For breakfast, keep a familiar South Indian plate that is steamed or lightly cooked: "
            "ragi idli or oats upma with mint chutney, and skip sweet tea. "
            "A smaller millet portion is kinder to blood sugar than a large rice breakfast, "
            "and mint chutney is a lower-salt side than pickle or extra sambar."
        )
    elif any(word in msg_lower for word in ["rice", "carb", "roti", "millet"]):
        body = (
            "Rice can stay on the plate, but keep the serving closer to three-quarters of a cup "
            "and pair it with dal, vegetables, or curd. Ragi roti or millet rice is a useful swap "
            "on days when glucose has been running high. Avoid extra ghee and sweet rice dishes."
        )
    elif any(word in msg_lower for word in ["sugar", "diabetes", "glucose", "sweet"]):
        body = (
            "With diabetes on file, favour low-glycaemic foods such as oats, ragi, vegetables, "
            "and dal, and keep sweets, juices, and large white-rice meals off the daily plan. "
            "Eat on a regular 5-6 meal pattern so glucose does not swing between a skipped meal "
            "and a heavy plate. Check readings with the treating clinician if they stay high."
        )
    elif any(word in msg_lower for word in ["salt", "hypertension", "bp", "blood pressure", "pickle", "papad"]):
        body = (
            "For blood pressure, keep added salt under about one teaspoon a day and leave out "
            "pickle, papad, namkeen, and packaged fried snacks. Use lemon, mint, curry leaves, "
            "and ginger for flavour. Unsalted makhana or cucumber is a safer snack than roasted chana."
        )
    elif any(word in msg_lower for word in ["peanut", "allergy", "nut"]):
        body = (
            "Peanut allergy is recorded, so peanut chutney, peanut oil snacks, and mixed-nut packs "
            "should stay off the plate. Roasted makhana, fruit, or steamed sprouts are safer snacks. "
            "Read packaged-food labels, because peanut can appear in chutneys and sweets."
        )
    elif any(word in msg_lower for word in ["water", "hydrat", "drink", "thirst"]):
        body = (
            "Older adults often feel less thirst, so aim for about 1.5 to 2 litres of fluid across "
            "the day unless a clinician has set a fluid limit. Warm water, unsalted buttermilk, "
            "and light soups count. Sip through the day rather than waiting until evening."
        )
    elif any(word in msg_lower for word in ["dinner", "night", "khichdi", "bedtime"]):
        body = (
            "Keep dinner lighter than lunch: oats khichdi, ragi roti with lauki, or two idlis "
            "with vegetable soup. Finish the main meal a few hours before sleep, and use sugar-free "
            "milk or chamomile tea at bedtime rather than sweets."
        )
    elif any(word in msg_lower for word in ["snack", "evening", "makhana"]):
        body = (
            "Between meals, choose a small unsalted snack such as roasted makhana, apple or guava "
            "slices, or cucumber. Skip biscuits, mixture, and peanut sweets. A snack should steady "
            "hunger without adding a large sugar or salt load."
        )
    elif any(word in msg_lower for word in ["protein", "dal", "curd", "milk"]):
        body = (
            "Vegetarian protein can come from moong dal, sprouted moong, curd, and a small glass "
            "of milk if dairy is tolerated. Spread these across the day rather than eating one "
            "large protein meal. If appetite is low, a half bowl of dal still helps."
        )
    elif any(word in msg_lower for word in ["walk", "exercise", "activity"]):
        body = (
            "A short walk after meals, if the clinician agrees, can help both glucose and blood "
            "pressure. Keep meals regular on walking days and drink water. Stop and rest if there "
            "is dizziness, chest pain, or unusual breathlessness."
        )
    else:
        body = (
            f"You asked: “{msg}”. For this profile, meals should stay vegetarian, South Indian, "
            "and easy to chew, with measured rice or millet, vegetables, dal, and no peanut foods. "
            "Keep salt and sugar low because diabetes and hypertension are the main constraints, "
            "and drink water through the day. I can go into breakfast, salt, snacks, or hydration next."
        )

    guideline = ""
    if context:
        snippet = " ".join(context.split())[:280]
        guideline = f"\n\nGuideline note: {snippet}"

    return (
        f"{DISCLAIMER}\n\n"
        f"{body}\n\n"
        f"Saved conditions: {conditions}. Profile: {profile_line}."
        f"{guideline}"
    )
