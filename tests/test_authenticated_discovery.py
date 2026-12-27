import httpx2
import pytest

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BASE_URL = "http://127.0.0.1:8000"


@pytest.fixture
def shellfish_user_token():
    with httpx2.Client() as client:
        response = client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "nonveg",
                "allergens": ["shellfish"],
                "city": "Chennai",
                "budget": 500,
            },
        )

        response.raise_for_status()
        return response.json()["token"]


def test_authenticated_allergens_are_list(shellfish_user_token):
    with httpx2.Client() as client:
        response = client.get(
            f"{BASE_URL}/api/me",
            headers={
                "Authorization": f"Bearer {shellfish_user_token}"
            },
        )

        assert response.status_code == 200
        user = response.json()["user"]

        assert isinstance(user["allergens"], list)
        assert user["allergens"] == ["shellfish"]


def test_rest_menu_requires_authentication():
    with httpx2.Client() as client:
        response = client.get(
            f"{BASE_URL}/api/restaurants/R048/menu"
        )

        assert response.status_code in {401, 403}


def test_rest_menu_enforces_stored_allergens(shellfish_user_token):
    with httpx2.Client() as client:
        response = client.get(
            f"{BASE_URL}/api/restaurants/R048/menu",
            headers={
                "Authorization": f"Bearer {shellfish_user_token}"
            },
            params={
                "diet": "nonveg",
                "allergens": "",
            },
        )

        assert response.status_code == 200

        menu = response.json()["menu"]

        assert len(menu) > 0

        for dish in menu:
            assert "shellfish" not in dish["allergens"]
            assert "prawn" not in dish["name"].lower()


@pytest.mark.asyncio
async def test_mcp_menu_enforces_stored_allergens(
    shellfish_user_token,
):
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {shellfish_user_token}"
        }
    ) as client:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "get_menu",
                    arguments={"restaurant_id": "R048"},
                )

                assert not result.is_error

                menu = result.structured_content["menu"]

                assert len(menu) > 0

                for dish in menu:
                    assert "shellfish" not in dish["allergens"]
                    assert "prawn" not in dish["name"].lower()




def test_rest_search_enforces_stored_allergens(
    shellfish_user_token,
):
    with httpx2.Client() as client:
        response = client.get(
            f"{BASE_URL}/api/restaurants",
            headers={
                "Authorization": f"Bearer {shellfish_user_token}"
            },
            params={
                "city": "Chennai",
                "cuisine": "Seafood",
                "allergens": "",
            },
        )

        assert response.status_code == 200

        restaurants = response.json()["restaurants"]

        assert restaurants

        for restaurant in restaurants:
            for dish in restaurant["dishes"]:
                name = dish["name"].lower()

                assert "prawn" not in name
                assert "crab" not in name


@pytest.mark.asyncio
async def test_mcp_search_enforces_stored_allergens(
    shellfish_user_token,
):
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {shellfish_user_token}"
        }
    ) as client:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_restaurants",
                    arguments={"cuisine": "Seafood"},
                )

                assert not result.is_error

                restaurants = result.structured_content[
                    "restaurants"
                ]

                assert restaurants

                for restaurant in restaurants:
                    for dish in restaurant["dishes"]:
                        name = dish["name"].lower()

                        assert "prawn" not in name
                        assert "crab" not in name



@pytest.fixture
def pune_veg_user_token():
    with httpx2.Client() as client:
        response = client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Pune",
                "budget": 4000,
            },
        )

        response.raise_for_status()
        return response.json()["token"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments, expected_count",
    [
        (
            {
                "restaurant_name": "coastal kitchen 113",
                "dish_name": "paneer butter masala",
            },
            1,
        ),
        (
            {"dish_name": "Paneer Biryani"},
            0,
        ),
    ],
)
async def test_mcp_name_filters(
    pune_veg_user_token,
    arguments,
    expected_count,
):
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {pune_veg_user_token}"
        }
    ) as client:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_restaurants",
                    arguments=arguments,
                )

                assert not result.is_error

                restaurants = result.structured_content[
                    "restaurants"
                ]

                assert len(restaurants) == expected_count

                for restaurant in restaurants:
                    assert restaurant["id"] == "R113"
                    assert restaurant["dishes"]

                    for dish in restaurant["dishes"]:
                        assert "paneer butter masala" in (
                            dish["name"].lower()
                        )
                        assert dish["veg_type"] == "veg"


@pytest.mark.asyncio
async def test_mcp_name_filter_enforces_allergens(
    shellfish_user_token,
):
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {shellfish_user_token}"
        }
    ) as client:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "dish_name": "Prawn Curry",
                    },
                )

                assert not result.is_error
                assert result.structured_content["restaurants"] == []