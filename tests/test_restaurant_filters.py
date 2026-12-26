import pytest

from app.restaurant_service import search_restaurants


TEST_LATITUDE = 17.3850
TEST_LONGITUDE = 78.4867


def search_with_location(**filters):
    return search_restaurants(
        city="Hyderabad",
        diet="nonveg",
        customer_latitude=TEST_LATITUDE,
        customer_longitude=TEST_LONGITUDE,
        **filters,
    )


def test_max_delivery_time_filter():
    restaurants = search_with_location(
        max_delivery_minutes=30,
    )

    assert restaurants

    for restaurant in restaurants:
        assert restaurant["estimated_delivery_minutes"] <= 30

        for dish in restaurant["dishes"]:
            assert dish["estimated_delivery_minutes"] <= 30


def test_max_spice_level_filter():
    restaurants = search_with_location(
        max_spice_level=2,
    )

    assert restaurants

    for restaurant in restaurants:
        for dish in restaurant["dishes"]:
            assert 0 <= dish["spice_level"] <= 2


def test_combined_restaurant_filters():
    restaurants = search_with_location(
        max_price=300,
        max_spice_level=2,
        max_delivery_minutes=30,
    )

    assert restaurants

    for restaurant in restaurants:
        assert restaurant["estimated_delivery_minutes"] <= 30

        for dish in restaurant["dishes"]:
            assert dish["price"] <= 300
            assert 0 <= dish["spice_level"] <= 2
            assert dish["estimated_delivery_minutes"] <= 30


def test_zero_spice_level_filter():
    restaurants = search_with_location(
        max_spice_level=0,
    )

    assert restaurants

    for restaurant in restaurants:
        for dish in restaurant["dishes"]:
            assert dish["spice_level"] == 0


def test_delivery_filter_without_coordinates():
    restaurants = search_restaurants(
        city="Hyderabad",
        diet="nonveg",
        max_delivery_minutes=30,
    )

    assert restaurants == []


@pytest.mark.parametrize("invalid_level", [-1, 6])
def test_invalid_spice_level(invalid_level):
    with pytest.raises(
        ValueError,
        match="Spice level must be between 0 and 5",
    ):
        search_with_location(
            max_spice_level=invalid_level,
        )