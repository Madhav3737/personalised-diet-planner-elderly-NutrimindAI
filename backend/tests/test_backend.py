import asyncio
import os
import tempfile
from types import SimpleNamespace

import numpy as np
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from sqlalchemy import text

from app.core.database import Base
from app.core.schema_migrate import migrate_existing_schema
from app.core.security import get_password_hash, verify_password
from app.core.validators import resolve_date_param, validate_meal_status
from app.models.models import Allergy, MedicalHistory, Meal, MealLog, MealPlan, Preference, Profile, User
from app.rag.rag_pipeline import SimpleVectorStore, RAGPipeline
from app.repositories.repositories import MealPlanRepository
from app.schemas.schemas import MealLogCreate, MealPlanResponse, ProfileCreate, MedicalHistoryCreate
from app.services.clinical_rules import apply_clinical_vetoes, validate_meal_plan_schema
from app.services.nutrition import compute_calorie_target, compute_meal_macros, macros_for_item
from app.services.profile_service import ProfileService
from app.services.recommendation_service import RecommendationService
from app.services.tracker_service import TrackerService
from fastapi import HTTPException


def _profile(**overrides):
    data = dict(
        name="Test User",
        age=70,
        gender="Female",
        height=160.0,
        weight=60.0,
        bmi=23.4,
        food_preference="Vegetarian",
        is_vegetarian=True,
        activity_level="Sedentary",
        economic_condition="Low",
        regional_cuisine="South Indian",
        sleep_schedule="22:00-06:00",
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _meds(**overrides):
    data = dict(
        diabetes=False,
        hypertension=False,
        heart_disease=False,
        kidney_disease=False,
        liver_disease=False,
        thyroid=False,
        cholesterol=False,
        arthritis=False,
        osteoporosis=False,
        digestive_disorders=False,
        others=None,
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _meal(category, items):
    return {
        "category": category,
        "food_items": [{"name": n, "quantity": q} for n, q in items],
        "calories": 200.0,
        "protein": 8.0,
        "carbohydrates": 20.0,
        "fat": 5.0,
        "fiber": 3.0,
        "cost": 20.0,
        "selection_reason": "test",
    }


def _six_meals(items_by_category):
    meals = []
    for category in ["BREAKFAST", "MORNING_SNACK", "LUNCH", "EVENING_SNACK", "DINNER", "BEDTIME"]:
        meals.append(_meal(category, items_by_category.get(category, [("Cucumber Salad", "1 plate")])))
    return meals


def _item_names(meals):
    names = []
    for meal in meals:
        for item in meal["food_items"]:
            names.append(item["name"].lower())
    return names


def test_password_hashing():
    password = "secretpassword"
    hashed = get_password_hash(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrongpassword", hashed) is False

def test_bmi_calculation_logic():
    # Height: 165cm, Weight: 65kg
    # BMI = 65 / (1.65 * 1.65) = 23.875
    height_m = 165 / 100.0
    bmi = round(65 / (height_m * height_m), 1)
    assert bmi == 23.9

def test_numpy_vector_store():
    store = SimpleVectorStore(dimension=4)
    v1 = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    v2 = np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32)
    v3 = np.array([0.9, 0.1, 0.0, 0.0], dtype=np.float32)
    
    store.add(np.array([v1, v2, v3]), [
        {"text": "Chunk 1"},
        {"text": "Chunk 2"},
        {"text": "Chunk 3"}
    ])
    
    # Query close to v1
    query = np.array([1.0, 0.05, 0.0, 0.0], dtype=np.float32)
    results = store.search(query, k=2)
    
    assert len(results) == 2
    assert results[0]["metadata"]["text"] == "Chunk 1"
    assert results[1]["metadata"]["text"] == "Chunk 3"

def test_text_chunking():
    pipeline = RAGPipeline()
    text = "This is a paragraph.\n\nThis is another paragraph that we want to chunk."
    chunks = pipeline.chunk_text(text, chunk_size=50, chunk_overlap=10)
    assert len(chunks) == 2
    assert chunks[0] == "This is a paragraph."
    assert "another paragraph" in chunks[1]


def test_chunk_overlap():
    pipeline = RAGPipeline()
    text = (
        "Hypertension guidance paragraph one with sodium limits.\n\n"
        "Kidney guidance paragraph two with protein limits.\n\n"
        "Diabetes guidance paragraph three with fiber advice."
    )
    chunks = pipeline.chunk_text(text, chunk_size=60, chunk_overlap=18)
    assert len(chunks) >= 2
    overlap = chunks[0][-18:]
    assert overlap.strip()[:8] in chunks[1]


def test_hypertension_veto():
    meals = _six_meals({
        "EVENING_SNACK": [("Papad", "1 pc"), ("Mango Pickle", "1 tsp"), ("Namkeen", "1 handful"), ("Salted Chana", "1 handful")],
        "LUNCH": [("Yellow Moong Dal", "1 bowl"), ("Cucumber Salad", "1 plate")],
    })
    cleaned = apply_clinical_vetoes(meals, _profile(), _meds(hypertension=True), [], [])
    names = " ".join(_item_names(cleaned))
    assert "papad" not in names
    assert "pickle" not in names
    assert "namkeen" not in names
    assert "salted chana" not in names
    assert "chana" not in names
    evening = next(m for m in cleaned if m["category"] == "EVENING_SNACK")
    assert evening["food_items"]
    assert evening.get("sodium_mg") is not None


def test_ckd_veto():
    meals = _six_meals({
        "MORNING_SNACK": [("Fresh Seasonal Banana", "1 medium")],
        "LUNCH": [("Yellow Moong Dal", "1 bowl"), ("Curd/Yogurt", "1 cup"), ("Roasted Chana", "1 handful")],
        "EVENING_SNACK": [("Almonds & Walnuts", "5 pcs")],
        "DINNER": [("Khichdi (Rice & Lentil Porridge)", "1 bowl")],
        "BEDTIME": [("Warm Milk (Sugar-free, Low-fat)", "1 cup")],
    })
    cleaned = apply_clinical_vetoes(meals, _profile(), _meds(kidney_disease=True), [], [])
    names = " ".join(_item_names(cleaned))
    for banned in ["banana", "dal", "curd", "yogurt", "chana", "almond", "walnut", "khichdi", "milk", "lentil"]:
        assert banned not in names
    for meal in cleaned:
        assert meal["food_items"]


def test_vegan_egg_vegetarian_vetoes():
    meals = _six_meals({
        "LUNCH": [("Boiled Egg White Curry", "2 egg whites"), ("Grilled Fish", "80g"), ("Curd/Yogurt", "1 cup")],
        "BEDTIME": [("Warm Milk (Sugar-free, Low-fat)", "1 cup")],
    })
    veg = apply_clinical_vetoes(meals, _profile(food_preference="Vegetarian", is_vegetarian=True), _meds(), [], [])
    veg_names = " ".join(_item_names(veg))
    assert "egg" not in veg_names
    assert "fish" not in veg_names

    egg = apply_clinical_vetoes(
        _six_meals({"LUNCH": [("Boiled Egg White Curry", "2 egg whites"), ("Grilled Fish", "80g")]}),
        _profile(food_preference="Veg (with Egg)", is_vegetarian=True),
        _meds(), [], []
    )
    egg_names = " ".join(_item_names(egg))
    assert "egg" in egg_names
    assert "fish" not in egg_names

    vegan = apply_clinical_vetoes(meals, _profile(food_preference="Vegan", is_vegetarian=True), _meds(), [], [])
    vegan_names = " ".join(_item_names(vegan))
    assert "egg" not in vegan_names
    assert "fish" not in vegan_names
    assert "curd" not in vegan_names
    assert "yogurt" not in vegan_names
    assert "milk" not in vegan_names


def test_allergy_milk_and_nut():
    meals = _six_meals({
        "LUNCH": [("Curd/Yogurt", "1 cup"), ("Paneer Bhurji", "1 bowl")],
        "EVENING_SNACK": [("Almonds & Walnuts", "5 pcs"), ("Peanut Chikki", "1 pc")],
        "BEDTIME": [("Warm Milk", "1 cup")],
    })
    milk_allergy = [SimpleNamespace(allergy_name="milk")]
    nut_allergy = [SimpleNamespace(allergy_name="nut")]
    milk_cleaned = apply_clinical_vetoes(meals, _profile(), _meds(), milk_allergy, [])
    milk_names = " ".join(_item_names(milk_cleaned))
    for banned in ["milk", "curd", "yogurt", "paneer"]:
        assert banned not in milk_names

    nut_cleaned = apply_clinical_vetoes(meals, _profile(), _meds(), nut_allergy, [])
    nut_names = " ".join(_item_names(nut_cleaned))
    for banned in ["almond", "walnut", "peanut", "cashew"]:
        assert banned not in nut_names


def test_invalid_llm_json_schema_fallback():
    assert validate_meal_plan_schema({"meals": [{"category": "BREAKFAST"}]}) is False
    assert validate_meal_plan_schema("not-json") is False
    valid = {
        "date": "2026-12-19",
        "meals": _six_meals({}),
    }
    assert validate_meal_plan_schema(valid) is True


def test_invalid_date_and_status():
    with pytest.raises(HTTPException) as date_err:
        resolve_date_param("19-12-2026")
    assert date_err.value.status_code == 400
    with pytest.raises(HTTPException) as status_err:
        validate_meal_status("DONE")
    assert status_err.value.status_code == 400
    assert resolve_date_param("2026-12-19") == "2026-12-19"
    assert validate_meal_status("HALF") == "HALF"


def test_shared_calorie_target():
    male = _profile(gender="Male", activity_level="Sedentary")
    female = _profile(gender="Female", activity_level="Sedentary")
    assert compute_calorie_target(male) == 1750.0
    assert compute_calorie_target(female) == 1500.0


async def _memory_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    return engine, Session


async def _seed_user(session: AsyncSession, **profile_overrides):
    user = User(email="elder@example.com", hashed_password="x")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    profile = Profile(
        user_id=user.id,
        name="Test User",
        age=70,
        gender="Female",
        height=160.0,
        weight=60.0,
        bmi=23.4,
        food_preference=profile_overrides.get("food_preference", "Vegetarian"),
        is_vegetarian=True,
        activity_level="Sedentary",
        economic_condition="Low",
        regional_cuisine="South Indian",
    )
    session.add(profile)
    session.add(MedicalHistory(
        user_id=user.id,
        hypertension=profile_overrides.get("hypertension", False),
        kidney_disease=profile_overrides.get("kidney_disease", False),
    ))
    await session.commit()
    return user


def test_invalid_llm_json_uses_rule_based_fallback():
    async def _run():
        engine, Session = await _memory_session()
        async with Session() as session:
            user = await _seed_user(session)
            service = RecommendationService(session)
            service.client = object()
            service._generate_with_llm = lambda *args, **kwargs: {"meals": [{"category": "BREAKFAST"}]}
            plan = await service.generate_daily_plan(user.id, "2026-12-19")
            categories = {m.category for m in plan.meals}
            assert categories == {"BREAKFAST", "MORNING_SNACK", "LUNCH", "EVENING_SNACK", "DINNER", "BEDTIME"}
            for meal in plan.meals:
                assert meal.food_items
        await engine.dispose()
    asyncio.run(_run())


def test_skip_then_regenerate_remaining_meals():
    async def _run():
        engine, Session = await _memory_session()
        async with Session() as session:
            user = await _seed_user(session)
            service = RecommendationService(session)
            service.client = None
            plan = await service.generate_daily_plan(user.id, "2026-12-19")
            breakfast = next(m for m in plan.meals if m.category == "BREAKFAST")
            lunch_before = next(m for m in plan.meals if m.category == "LUNCH")
            original_breakfast_items = list(breakfast.food_items)
            original_breakfast_cals = breakfast.calories
            original_lunch_cals = lunch_before.calories
            original_remaining_cals = sum(m.calories for m in plan.meals if m.category != "BREAKFAST")
            remaining_foods_before = [
                (item.get("name"), item.get("quantity"))
                for m in plan.meals if m.category != "BREAKFAST"
                for item in (m.food_items or [])
            ]

            tracker = TrackerService(session)
            await tracker.log_meal_status(
                user.id, "2026-12-19", "BREAKFAST",
                MealLogCreate(meal_category="BREAKFAST", status="SKIPPED")
            )
            regenerated = await service.regenerate_daily_plan(user.id, "2026-12-19")
            new_breakfast = next(m for m in regenerated.meals if m.category == "BREAKFAST")
            new_lunch = next(m for m in regenerated.meals if m.category == "LUNCH")
            assert new_breakfast.food_items == original_breakfast_items
            assert new_breakfast.calories == original_breakfast_cals
            remaining_cals = sum(m.calories for m in regenerated.meals if m.category != "BREAKFAST")
            remaining_foods_after = [
                (item.get("name"), item.get("quantity"))
                for m in regenerated.meals if m.category != "BREAKFAST"
                for item in (m.food_items or [])
            ]
            assert remaining_foods_after != remaining_foods_before
            assert remaining_cals > original_remaining_cals
            lunch_macros = compute_meal_macros(new_lunch.food_items)
            assert abs(new_lunch.calories - lunch_macros["calories"]) < 1.0
        await engine.dispose()
    asyncio.run(_run())


def test_water_clamp_and_history_excludes_water_tracker():
    async def _run():
        engine, Session = await _memory_session()
        async with Session() as session:
            user = await _seed_user(session)
            tracker = TrackerService(session)
            await tracker.log_water(user.id, "2026-12-19", 250)
            await tracker.log_water(user.id, "2026-12-19", -1000)
            total = await tracker.get_daily_water_total(user.id, "2026-12-19")
            assert total == 0

            await tracker.log_meal_status(
                user.id, "2026-12-19", "LUNCH",
                MealLogCreate(meal_category="LUNCH", status="FULL")
            )
            history = await tracker.get_daily_logs(user.id, "2026-12-19")
            assert all(log.meal_category != "WATER_TRACKER" for log in history)
            assert any(log.meal_category == "LUNCH" for log in history)
        await engine.dispose()
    asyncio.run(_run())


def _plan_food_blobs(plan):
    blobs = []
    for meal in plan.meals:
        for item in meal.food_items or []:
            blobs.append(f"{item.get('name', '')} {item.get('quantity', '')}".lower())
    return blobs


def test_generated_hypertension_ckd_vegan_plans():
    async def _run():
        engine, Session = await _memory_session()
        async with Session() as session:
            hyper_user = await _seed_user(session, hypertension=True)
            service = RecommendationService(session)
            service.client = None
            hyper_plan = await service.generate_daily_plan(hyper_user.id, "2026-12-19")
            hyper_text = " ".join(_plan_food_blobs(hyper_plan))
            for banned in ["papad", "pickle", "namkeen", "salted chana", "roasted chana"]:
                assert banned not in hyper_text
            sodium = sum(float(m.sodium_mg or 0.0) for m in hyper_plan.meals)
            assert sodium <= 2000.0

        async with Session() as session:
            user = User(email="ckd@example.com", hashed_password="x")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            session.add(Profile(
                user_id=user.id, name="CKD User", age=70, gender="Female", height=160.0,
                weight=60.0, bmi=23.4, food_preference="Vegetarian", is_vegetarian=True,
                activity_level="Sedentary", economic_condition="Low", regional_cuisine="South Indian",
            ))
            session.add(MedicalHistory(user_id=user.id, kidney_disease=True))
            await session.commit()
            service = RecommendationService(session)
            service.client = None
            plan = await service.generate_daily_plan(user.id, "2026-12-20")
            blobs = " ".join(_plan_food_blobs(plan))
            assert "sambar" not in blobs
            for banned in ["banana", "dal", "curd", "yogurt", "milk", "khichdi", "chana"]:
                assert banned not in blobs
            total_cal = sum(m.calories for m in plan.meals)
            assert total_cal >= 1100.0
            tea_only = all(
                all("tea" in (item.get("name") or "").lower() for item in (m.food_items or []))
                for m in plan.meals
            )
            assert tea_only is False

        async with Session() as session:
            user = User(email="vegan@example.com", hashed_password="x")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            session.add(Profile(
                user_id=user.id, name="Vegan User", age=70, gender="Female", height=160.0,
                weight=60.0, bmi=23.4, food_preference="Vegan", is_vegetarian=True,
                activity_level="Sedentary", economic_condition="Low", regional_cuisine="South Indian",
            ))
            session.add(MedicalHistory(user_id=user.id))
            await session.commit()
            service = RecommendationService(session)
            service.client = None
            plan = await service.generate_daily_plan(user.id, "2026-12-21")
            blobs = " ".join(_plan_food_blobs(plan))
            for banned in ["milk", "curd", "yogurt", "paneer", "egg", "fish"]:
                assert banned not in blobs
        await engine.dispose()
    asyncio.run(_run())


def test_rice_with_lauki_counts_both_foods():
    rice_only = macros_for_item("Steamed Rice", "1 bowl")
    lauki_only = macros_for_item("Lauki", "1 bowl")
    combo = macros_for_item("Steamed Rice with Lauki", "1 bowl")
    assert combo["calories"] >= rice_only["calories"] + lauki_only["calories"] - 1.0


def test_quantity_sambar_blocked_for_ckd():
    meals = _six_meals({
        "BREAKFAST": [("Steamed Rice Idli", "2 pcs with Sambar")],
    })
    cleaned = apply_clinical_vetoes(meals, _profile(), _meds(kidney_disease=True), [], [])
    blobs = " ".join(
        f"{item.get('name', '')} {item.get('quantity', '')}".lower()
        for meal in cleaned for item in meal["food_items"]
    )
    assert "sambar" not in blobs
    breakfast = next(m for m in cleaned if m["category"] == "BREAKFAST")
    assert breakfast["food_items"]
    assert breakfast["calories"] > 50


def test_existing_schema_sodium_and_unique_indexes():
    async def _run():
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
        async with engine.begin() as conn:
            await conn.execute(text(
                "CREATE TABLE meals (id INTEGER PRIMARY KEY, meal_plan_id INTEGER, category VARCHAR, "
                "food_items JSON, calories FLOAT, protein FLOAT, carbohydrates FLOAT, fat FLOAT, fiber FLOAT, cost FLOAT, selection_reason TEXT)"
            ))
            await conn.execute(text(
                "CREATE TABLE meal_plans (id INTEGER PRIMARY KEY, user_id INTEGER, date VARCHAR, created_at DATETIME)"
            ))
            await conn.execute(text(
                "CREATE TABLE meal_logs (id INTEGER PRIMARY KEY, user_id INTEGER, date VARCHAR, meal_category VARCHAR, status VARCHAR, extra_foods_consumed JSON, water_intake_ml INTEGER, logged_at DATETIME)"
            ))
            await conn.execute(text(
                "INSERT INTO meal_plans (id, user_id, date) VALUES (1, 1, '2026-12-19')"
            ))
            await conn.execute(text(
                "INSERT INTO meals (id, meal_plan_id, category, food_items, calories, protein, carbohydrates, fat, fiber) "
                "VALUES (1, 1, 'BREAKFAST', '[]', 100, 1, 1, 1, 1)"
            ))
            await migrate_existing_schema(conn, f"sqlite+aiosqlite:///{path}")
            cols = [row[1] for row in (await conn.execute(text("PRAGMA table_info(meals)"))).fetchall()]
            assert "sodium_mg" in cols
            indexes = [row[1] for row in (await conn.execute(text("PRAGMA index_list(meal_plans)"))).fetchall()]
            assert "uq_meal_plans_user_date" in indexes

        # Duplicate rows must not crash unique-index migration or delete data.
        async with engine.begin() as conn:
            await conn.execute(text("DROP INDEX IF EXISTS uq_meal_plans_user_date"))
            await conn.execute(text("INSERT INTO meal_plans (id, user_id, date) VALUES (2, 1, '2026-12-19')"))
            await migrate_existing_schema(conn, f"sqlite+aiosqlite:///{path}")
            count = (await conn.execute(text("SELECT COUNT(*) FROM meal_plans"))).scalar()
            assert count == 2
        await engine.dispose()
        os.remove(path)
    asyncio.run(_run())


def test_existing_nutrimind_db_plan_load_after_migration():
    db_path = os.path.join(os.path.dirname(__file__), "..", "nutrimind.db")
    db_path = os.path.abspath(db_path)
    if not os.path.exists(db_path):
        return

    async def _run():
        engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
        async with engine.begin() as conn:
            await migrate_existing_schema(conn, f"sqlite+aiosqlite:///{db_path}")
            cols = [row[1] for row in (await conn.execute(text("PRAGMA table_info(meals)"))).fetchall()]
            assert "sodium_mg" in cols
        Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with Session() as session:
            repo = MealPlanRepository(session)
            plan = await repo.get_by_date(1, "2026-06-27")
            assert plan is not None
            payload = MealPlanResponse.model_validate(plan, from_attributes=True)
            assert payload.meals
            assert payload.date == "2026-06-27"
            assert all(hasattr(meal, "calories") for meal in plan.meals)
        await engine.dispose()
    asyncio.run(_run())
