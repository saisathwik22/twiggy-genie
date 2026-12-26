import asyncio
import json
import getpass

import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


MAX_DELIVERY_MINUTES = 30
MAX_SPICE_LEVEL = 2


async def main(token):
    url = "http://127.0.0.1:8000/mcp"

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as http_client:

        async with streamable_http_client(
            url,
            http_client=http_client,
        ) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                print("MCP connection successful!")

                result = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "city": "Hyderabad",
                        "max_delivery_minutes": MAX_DELIVERY_MINUTES,
                        "max_spice_level": MAX_SPICE_LEVEL,
                    },
                )

                assert not result.is_error, result.content

                restaurants = []

                for item in result.content:
                    if hasattr(item, "text"):
                        data = json.loads(item.text)

                        if isinstance(data, list):
                            restaurants.extend(data)
                        elif isinstance(data, dict):
                            restaurants.append(data)

                assert restaurants, (
                    "No restaurants returned. Check GPS coordinates "
                    "or increase the delivery-time limit."
                )

                checked_dishes = 0

                print(f"\nRestaurants found: {len(restaurants)}\n")

                for restaurant in restaurants:
                    eta = restaurant["estimated_delivery_minutes"]

                    assert eta is not None
                    assert eta <= MAX_DELIVERY_MINUTES

                    print(
                        f"{restaurant['name']} | "
                        f"ETA: {eta} minutes"
                    )

                    for dish in restaurant["dishes"]:
                        dish_eta = dish["estimated_delivery_minutes"]

                        assert dish_eta is not None
                        assert dish_eta <= MAX_DELIVERY_MINUTES, (
                            f"ETA violation: {dish['name']}"
                        )
                        spice_level = dish["spice_level"]

                        assert 0 <= spice_level <= MAX_SPICE_LEVEL, (
                            f"Spice violation: {dish['name']}"
                        )

                        print(f"  Spice level: {spice_level}")

                        checked_dishes += 1

                        print(
                            f"  - {dish['name']}: "
                            f"{dish_eta} minutes"
                        )

                print(f"\nDishes checked: {checked_dishes}")
                print("PASS: All returned ETAs satisfy the limit.")


if __name__ == "__main__":
    token = getpass.getpass("Enter your signup Bearer token: ")
    asyncio.run(main(token))