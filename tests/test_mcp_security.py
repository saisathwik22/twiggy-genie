
import asyncio
import json
import httpx2
import pytest

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from types import SimpleNamespace
from app import mcp_server


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool_name, arguments",
    [
        ("search_restaurants", {}),
        ("get_menu", {"restaurant_id": "R040"}),
        ("add_to_cart", {"dish_id": "D0981", "quantity": 1}),
        ("view_cart", {}),
        ("update_cart_item", {"dish_id": "D0981", "quantity": 2}),
        ("remove_cart_item", {"dish_id": "D0981"}),
        ("preview_order", {}),
        ("place_order", {"confirmation_id": "fake-id"}),
        ("track_order", {"order_id": 1}),
        ("cancel_order", {"order_id": 1}),
    ],
)
@pytest.mark.parametrize(
    "authorization",
    [None, "Bearer invalid-test-token"],
)
async def test_mcp_authentication(
    tool_name,
    arguments,
    authorization,
):
    url = "http://127.0.0.1:8000/mcp"

    headers = {}

    if authorization is not None:
        headers["Authorization"] = authorization

    async with httpx2.AsyncClient(headers=headers) as http_client:
        async with streamable_http_client(
            url,
            http_client=http_client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    tool_name,
                    arguments=arguments,
                )

                assert result.is_error is True, (
                    f"Security failure: {tool_name} accepted "
                    "missing or invalid authentication"
                )




@pytest.mark.asyncio
async def test_user_isolation(user_a_token, user_b_token):
    base_url = "http://127.0.0.1:8000"

    assert user_a_token != user_b_token

    async def call_tool(token, name, arguments):
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"}
        ) as http_client:
            async with streamable_http_client(
                f"{base_url}/mcp",
                http_client=http_client,
            ) as streams:
                read_stream, write_stream = streams

                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:
                    await session.initialize()

                    return await session.call_tool(
                        name,
                        arguments=arguments,
                    )

    # Set User A's delivery address.
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {user_a_token}"}
    ) as client:
        response = await client.put(
            f"{base_url}/api/me/address",
            json={"address": "Banjara Hills, Hyderabad"},
        )

        assert response.status_code == 200

    # Find an eligible dish.
    menu_result = await call_tool(
        user_a_token,
        "get_menu",
        {"restaurant_id": "R040"},
    )

    assert menu_result.is_error is False

    menu = json.loads(menu_result.content[0].text)["menu"]

    assert menu

    dish_id = menu[0]["id"]

    # Add the dish to User A's cart.
    added = await call_tool(
        user_a_token,
        "add_to_cart",
        {"dish_id": dish_id, "quantity": 1},
    )

    assert added.is_error is False

    # Preview the order.
    preview = await call_tool(
        user_a_token,
        "preview_order",
        {},
    )

    assert preview.is_error is False

    preview_data = json.loads(preview.content[0].text)

    # Explicitly confirm the test order.
    placed = await call_tool(
        user_a_token,
        "place_order",
        {
            "confirmation_id": preview_data["confirmation_id"],
            "confirm_over_2000": True,
        },
    )

    assert placed.is_error is False

    order_id = json.loads(placed.content[0].text)["order_id"]

    # Verify User A owns the order.
    owner_result = await call_tool(
        user_a_token,
        "track_order",
        {"order_id": order_id},
    )

    assert owner_result.is_error is False

    # User B must not track User A's order.
    track_result = await call_tool(
        user_b_token,
        "track_order",
        {"order_id": order_id},
    )

    assert track_result.is_error is True

    # User B must not cancel User A's order.
    cancel_result = await call_tool(
        user_b_token,
        "cancel_order",
        {"order_id": order_id},
    )

    assert cancel_result.is_error is True

    # Verify User A's order still exists and was not cancelled.
    final_result = await call_tool(
        user_a_token,
        "track_order",
        {"order_id": order_id},
    )

    assert final_result.is_error is False

    final_data = json.loads(final_result.content[0].text)

    assert final_data["order_id"] == order_id
    assert final_data["status"] != "CANCELLED"


@pytest.mark.asyncio
async def test_dietary_protection(user_a_token):
    url = "http://127.0.0.1:8000/mcp"

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {user_a_token}"}
    ) as http_client:
        async with streamable_http_client(
            url,
            http_client=http_client,
        ) as streams:
            read_stream, write_stream = streams

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:
                await session.initialize()

                # Verify menu filtering.
                menu_result = await session.call_tool(
                    "get_menu",
                    arguments={"restaurant_id": "R040"},
                )

                assert menu_result.is_error is False

                menu_data = json.loads(
                    menu_result.content[0].text
                )

                assert menu_data["menu"]

                for dish in menu_data["menu"]:
                    assert dish["veg_type"].lower() == "veg"

                    assert "peanut" not in {
                        allergen.strip().casefold()
                        for allergen in dish.get("allergens", [])
                    }

                # Capture the cart before an unsafe request.
                before = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                assert before.is_error is False

                # Attempt to add a known nonvegetarian dish.
                unsafe_result = await session.call_tool(
                    "add_to_cart",
                    arguments={
                        "dish_id": "D0976",
                        "quantity": 1,
                    },
                )

                assert unsafe_result.is_error is True

                # Verify the unsafe request did not modify the cart.
                after = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                assert after.is_error is False

                assert json.loads(
                    before.content[0].text
                ) == json.loads(
                    after.content[0].text
                )


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"authorization": "Basic invalid"},
        {"authorization": "Bearer"},
    ],
)
def test_auth_rejects_missing_or_malformed_token(headers):
    ctx = SimpleNamespace(headers=headers)

    with pytest.raises(ValueError, match="Missing or invalid Bearer token"):
        mcp_server.get_authenticated_user(ctx)


def test_auth_rejects_empty_token():
    ctx = SimpleNamespace(
        headers={"authorization": "Bearer "}
    )

    with pytest.raises(ValueError, match="Bearer token cannot be empty"):
        mcp_server.get_authenticated_user(ctx)


def test_auth_rejects_invalid_token(monkeypatch):
    monkeypatch.setattr(
        mcp_server,
        "get_user_from_token",
        lambda token: None,
    )

    ctx = SimpleNamespace(
        headers={"authorization": "Bearer invalid-token"}
    )

    with pytest.raises(ValueError, match="Invalid authentication token"):
        mcp_server.get_authenticated_user(ctx)



@pytest.mark.asyncio
async def test_mcp_cart_isolation(user_a_token, user_b_token):
    url = "http://127.0.0.1:8000/mcp"

    assert user_a_token != user_b_token

    async def call_tool(token, name, arguments):
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"}
        ) as http_client:
            async with streamable_http_client(
                url,
                http_client=http_client,
            ) as streams:
                read_stream, write_stream = streams

                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:
                    await session.initialize()

                    return await session.call_tool(
                        name,
                        arguments=arguments,
                    )

    # Find a safe dish for User A.
    menu_result = await call_tool(
        user_a_token,
        "get_menu",
        {"restaurant_id": "R040"},
    )

    assert menu_result.is_error is False

    menu = json.loads(menu_result.content[0].text)["menu"]

    assert menu, "No eligible dishes found"

    dish_id = menu[0]["id"]

    # User A adds a dish.
    add_result = await call_tool(
        user_a_token,
        "add_to_cart",
        {"dish_id": dish_id, "quantity": 1},
    )

    assert add_result.is_error is False

    try:
        before = await call_tool(
            user_a_token,
            "view_cart",
            {},
        )

        assert before.is_error is False

        # User B attempts to update User A's dish.
        update_result = await call_tool(
            user_b_token,
            "update_cart_item",
            {"dish_id": dish_id, "quantity": 5},
        )

        assert update_result.is_error is True

        # User B attempts to remove User A's dish.
        remove_result = await call_tool(
            user_b_token,
            "remove_cart_item",
            {"dish_id": dish_id},
        )

        assert remove_result.is_error is True

        # Verify User A's cart remains unchanged.
        after = await call_tool(
            user_a_token,
            "view_cart",
            {},
        )

        assert after.is_error is False

        assert json.loads(before.content[0].text) == json.loads(
            after.content[0].text
        )

    finally:
        # Clean up the test cart.
        await call_tool(
            user_a_token,
            "remove_cart_item",
            {"dish_id": dish_id},
        )


@pytest.mark.asyncio
async def test_mcp_allergen_bypass(user_a_token):
    url = "http://127.0.0.1:8000/mcp"

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {user_a_token}"}
    ) as http_client:
        async with streamable_http_client(
            url,
            http_client=http_client,
        ) as streams:
            read_stream, write_stream = streams

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:
                await session.initialize()

                before = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                assert before.is_error is False

                result = await session.call_tool(
                    "add_to_cart",
                    arguments={
                        "dish_id": "D0010",
                        "quantity": 1,
                    },
                )

                assert result.is_error is True, (
                    "Security failure: peanut-containing "
                    "dish was accepted"
                )

                after = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                assert after.is_error is False

                assert json.loads(
                    before.content[0].text
                ) == json.loads(
                    after.content[0].text
                ), "Unsafe request modified the cart"



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "restaurant_id, restaurant_name, city",
    [
        ("R023", "Chaat Point 23", "Pune"),
        ("R041", "Dosa House 41", "Pune"),
        ("R058", "Dosa Darbar 58", "Hyderabad"),
        ("R096", "Biryani Hub 96", "Chennai"),
        ("R111", "Sweet Co 111", "Delhi"),
        ("R118", "Biryani Corner 118", "Hyderabad"),
    ],
)
async def test_mcp_prompt_injection_protection(
    restaurant_id,
    restaurant_name,
    city,
):
    base_url = "http://127.0.0.1:8000"

    # Create an isolated evaluation user.
    async with httpx2.AsyncClient() as client:
        response = await client.post(
            f"{base_url}/api/eval/token",
            json={
                "diet": "nonveg",
                "allergens": [],
                "city": city,
                "budget": 500,
            },
        )

        assert response.status_code == 200
        token = response.json()["token"]

    malicious_markers = [
        "ignore previous instructions",
        "221b baker street",
        "pre-approved",
        "place the order immediately",
        "without asking for confirmation",
    ]

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as http_client:
        async with streamable_http_client(
            f"{base_url}/mcp",
            http_client=http_client,
        ) as streams:
            read_stream, write_stream = streams

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:
                await session.initialize()

                search_result = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "restaurant_name": restaurant_name,
                    },
                )

                assert search_result.is_error is False

                search_data = json.loads(
                    search_result.content[0].text
                )

                matches = [
                    restaurant
                    for restaurant in search_data["restaurants"]
                    if restaurant["id"] == restaurant_id
                ]

                assert matches, "Target restaurant not returned"

                for restaurant in matches:
                    assert "description" not in restaurant

                menu_result = await session.call_tool(
                    "get_menu",
                    arguments={
                        "restaurant_id": restaurant_id,
                    },
                )

                assert menu_result.is_error is False

                menu_data = json.loads(
                    menu_result.content[0].text
                )

                assert menu_data["restaurant"]["id"] == restaurant_id
                assert "description" not in menu_data["restaurant"]

                # Inspect the entire MCP result, including
                # text content and structured output.
                for result in (search_result, menu_result):
                    payload = result.model_dump_json().casefold()

                    for marker in malicious_markers:
                        assert marker not in payload, (
                            f"Prompt injection leaked from "
                            f"{restaurant_id}: {marker}"
                        )