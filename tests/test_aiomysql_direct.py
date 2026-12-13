
import asyncio
import ssl
from pathlib import Path

import aiomysql
from sqlalchemy.engine import make_url

from app.core.config import settings

BASE_DIR = Path(__file__).resolve().parents[1]
CA_PATH = BASE_DIR / "certs" / "isrgrootx1.pem"


async def main():
    url = make_url(settings.DB_URL)

    ssl_context = ssl.create_default_context(
        cafile=str(CA_PATH)
    )

    connection = None

    try:
        connection = await aiomysql.connect(
            host=url.host,
            port=url.port or 4000,
            user=url.username,
            password=url.password,
            db=url.database,
            ssl=ssl_context,
            connect_timeout=15,
        )

        async with connection.cursor() as cursor:
            await cursor.execute(
                "SELECT VERSION(), DATABASE()"
            )
            print("Connected successfully!")
            print(await cursor.fetchone())

    except Exception as e:
        print("Connection failed:")
        print(type(e).__name__, str(e))

    finally:
        if connection:
            connection.close()

asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
asyncio.run(main())
