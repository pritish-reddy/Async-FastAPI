from psycopg import AsyncConnection
from psycopg.rows import class_row

from api_course.auth.schemas import UserCreate, UserResponse


async def create_user_service(conn: AsyncConnection, data: UserCreate) -> UserResponse:
    query = """
            INSERT INTO users (first_name,last_name,email,phone_number)
            VALUES (
                %(first_name)s,
                %(last_name)s,
                %(email)s,
                %(phone_number)s
            )
            RETURNING *
            """

    async with conn.cursor(row_factory=class_row(UserResponse)) as cur:
        await cur.execute(
            query, data.model_dump()
        )  # model_dump converts (pydantic model in to dict)
        return await cur.fetchone()


async def get_user_service(id: int, conn: AsyncConnection) -> UserResponse:
    query = """
            SELECT *
            FROM users
            WHERE id = %s;
            """

    async with conn.cursor(row_factory=class_row(UserResponse)) as cur:
        await cur.execute(query, (id,))
        user = await cur.fetchone()
        return user
