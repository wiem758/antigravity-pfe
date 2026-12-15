import asyncio
from dotenv import load_dotenv

load_dotenv()

from mcp_server.clients.dwexo_client import dwexo_client


async def main():

    print("URL :", dwexo_client.base_url)
    print("TOKEN PRESENT :", bool(dwexo_client.token))

    response, data = await dwexo_client.request(
        method="GET",
        endpoint="/bank-account/all",
        params={
            "page": 0,
            "pageSize": 10,
        },
    )

    print("STATUS :", response.status_code)
    print("RESPONSE :", data)


if __name__ == "__main__":
    asyncio.run(main())