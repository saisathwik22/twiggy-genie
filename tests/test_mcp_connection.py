
import asyncio
# import getpass

import httpx2

import json
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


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

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                print("MCP connection successful!")

                result = await session.call_tool(
                    "view_cart",
                    arguments={},
                )

                print("Tool error flag:", result.is_error)
                print("Tool response:", result.content)

                print("\nTesting search_restaurants...")

                search_result = await session.call_tool(
                    "search_restaurants",
                    arguments={},
                )

                print("Tool error flag:", search_result.is_error)
                print("Tool response:", search_result.content)

                print("\nTesting get_menu...")

                menu_result = await session.call_tool(
                    "get_menu",
                    arguments={
                        "restaurant_id": "R040"
                    },
                )

                print("Tool error flag:", menu_result.is_error)
                print("Tool response:", menu_result.content)

                print("\nTesting add_to_cart...")

                add_result = await session.call_tool(
                    "add_to_cart",
                    arguments={
                        "dish_id": "D0997",
                        "quantity": 1,
                    },
                )

                print("Tool error flag:", add_result.is_error)
                print("Tool response:", add_result.content)


                print("\nTesting view_cart after adding item...")

                cart_result = await session.call_tool(
                    "view_cart",
                    arguments={},
                )
                
                print("Tool error flag:", cart_result.is_error)
                print("Tool response:", cart_result.content)

                print("\nTesting preview_order...")

                preview_result = await session.call_tool(
                    "preview_order",
                    arguments={},
                )

                print("Tool error flag:", preview_result.is_error)
                print("Tool response:", preview_result.content)


                print("\nTesting place_order...")

                preview_data = json.loads(preview_result.content[0].text)

                place_result = await session.call_tool(
                    "place_order",
                    arguments={
                        "confirmation_id": preview_data["confirmation_id"],
                        "confirm_over_2000": False,
                    },
                )

                print("Tool error flag:", place_result.is_error)
                print("Tool response:", place_result.content)



                print("\nTesting confirmation replay protection...")
                
                replay_result = await session.call_tool(
                    "place_order",
                    arguments={
                        "confirmation_id": preview_data["confirmation_id"],
                        "confirm_over_2000": False,
                    },
                )
                
                print("Tool error flag:", replay_result.is_error)
                print("Tool response:", replay_result.content)
                
                assert replay_result.is_error is True, (
                    "Security failure: confirmation ID was reused successfully"
                )
                
                print("PASS: Reused confirmation ID was rejected.")


                print("\nTesting track_order...")

                placed_data = json.loads(place_result.content[0].text)
                order_id = placed_data["order_id"]

                track_result = await session.call_tool(
                    "track_order",
                    arguments={"order_id": order_id},
                )

                print("Tool error flag:", track_result.is_error)
                print("Tool response:", track_result.content)


                print("\nTesting cancel_order...")

                cancel_result = await session.call_tool(
                    "cancel_order",
                    arguments={"order_id": order_id},
                )

                print("Tool error flag:", cancel_result.is_error)
                print("Tool response:", cancel_result.content)


if __name__ == "__main__":
    token = input("Enter your test Bearer token: ")
    asyncio.run(main(token))

