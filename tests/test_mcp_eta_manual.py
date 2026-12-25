import asyncio
import httpx2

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
                    "search_restaurants",
                    arguments={"city": "Hyderabad"},
                )

                print("Tool error:", result.is_error)

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)


if __name__ == "__main__":
    token = input("Enter your signup Bearer token: ")
    asyncio.run(main(token))