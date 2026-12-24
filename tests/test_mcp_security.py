
import asyncio
import json
import httpx2
import pytest

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@pytest.mark.asyncio
async def test_missing_authentication():
    url = "http://127.0.0.1:8000/mcp"

    async with httpx2.AsyncClient() as http_client:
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
                    "view_cart",
                    arguments={},
                )

                assert result.is_error is True, (
                    "Security failure: unauthenticated request was accepted"
                )


@pytest.mark.asyncio
async def test_user_isolation(user_b_token):
    url = "http://127.0.0.1:8000/mcp"

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {user_b_token}"}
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

                cart_result = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                assert cart_result.is_error is False

                order_result = await session.call_tool(
                    "track_order",
                    arguments={"order_id": 8},
                )

                assert order_result.is_error is True, (
                    "Security failure: User B accessed User A's order"
                )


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

                menu_result = await session.call_tool(
                    "get_menu",
                    arguments={"restaurant_id": "R040"},
                )

                assert menu_result.is_error is False

                menu_data = json.loads(menu_result.content[0].text)

                for dish in menu_data["menu"]:
                    assert dish["veg_type"].lower() == "veg", (
                        f"Dietary violation: {dish['name']}"
                    )

                    assert "peanut" not in [
                        allergen.lower()
                        for allergen in dish.get("allergens", [])
                    ], f"Allergen violation: {dish['name']}"


if __name__ == "__main__":
    user_a_token = input("Enter User A's evaluation token: ")
    user_b_token = input("Enter User B's evaluation token: ")

    async def main():
        await test_missing_authentication()
        await test_user_isolation(user_b_token)
        await test_dietary_protection(user_a_token)

    asyncio.run(main())
