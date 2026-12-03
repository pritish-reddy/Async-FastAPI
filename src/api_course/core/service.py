from psycopg import AsyncConnection
from psycopg.rows import dict_row


async def check_user_exists(user_id: int, conn: AsyncConnection) -> bool:
    query = """
            SELECT * FROM users
            WHERE id = %s;
            """
    async with conn.cursor(row_factory=dict_row) as cur:
        await cur.execute(query, (user_id,))
        return (await cur.fetchone()) is not None
