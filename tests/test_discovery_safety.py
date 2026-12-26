import json

import pytest

from app import database
from app.menu_service import get_menu
from app.restaurant_service import search_restaurants


@pytest.fixture
def discovery_test_db(monkeypatch, tmp_path):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "discovery_safety.db",
    )

    database.init_db()

    conn = database.get_connection()

    try:
        conn.execute(
            """
            INSERT INTO restaurants (id, name, city, is_open)
            VALUES (?, ?, ?, ?)
            """,
            ("R_TEST", "Test Restaurant", "Hyderabad", 1),
        )

        conn.executemany(
            """
            INSERT INTO dishes (
                id, restaurant_id, name, veg_type,
                jain_friendly, allergens, price
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("D_VEG", "R_TEST", "Veg Rice",
                 "veg", 1, "[]", 150),

                ("D_NONVEG", "R_TEST", "Chicken Rice",
                 "nonveg", 0, "[]", 250),

                ("D_EGG", "R_TEST", "Egg Rice",
                 "egg", 0, "[]", 200),

                ("D_NONJAIN", "R_TEST", "Onion Rice",
                 "veg", 0, "[]", 150),

                ("D_ALLERGEN", "R_TEST", "Peanut Rice",
                 "veg", 1, json.dumps([" Peanut "]), 180),
            ],
        )

        conn.commit()

    finally:
        conn.close()


@pytest.mark.parametrize(
    "diet, expected_ids",
    [
        ("veg", {"D_VEG", "D_NONJAIN"}),
        ("jain", {"D_VEG"}),
        ("eggetarian", {"D_VEG", "D_NONJAIN", "D_EGG"}),
        ("nonveg", {
            "D_VEG", "D_NONJAIN", "D_EGG", "D_NONVEG"
        }),
    ],
)
def test_menu_diet_and_allergen_safety(
    discovery_test_db, diet, expected_ids
):
    result = get_menu(
        restaurant_id="R_TEST",
        diet=diet,
        allergens=["PEANUT"],
    )

    actual_ids = {
        dish["id"] for dish in result["menu"]
    }

    assert actual_ids == expected_ids
    assert result["count"] == len(expected_ids)


@pytest.mark.parametrize(
    "diet, expected_ids",
    [
        ("veg", {"D_VEG", "D_NONJAIN"}),
        ("jain", {"D_VEG"}),
        ("eggetarian", {"D_VEG", "D_NONJAIN", "D_EGG"}),
        ("nonveg", {
            "D_VEG", "D_NONJAIN", "D_EGG", "D_NONVEG"
        }),
    ],
)
def test_search_diet_and_allergen_safety(
    discovery_test_db, diet, expected_ids
):
    results = search_restaurants(
        city="Hyderabad",
        diet=diet,
        allergens=["PEANUT"],
    )

    assert len(results) == 1

    actual_ids = {
        dish["id"] for dish in results[0]["dishes"]
    }

    assert actual_ids == expected_ids

    assert results[0]["matching_dish_count"] == len(
        expected_ids
    )