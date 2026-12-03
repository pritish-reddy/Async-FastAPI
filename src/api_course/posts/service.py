from psycopg import AsyncConnection
from psycopg.rows import class_row

from api_course.posts.schemas import CreatePost, PostOutput


async def create_post_service(data: CreatePost, conn: AsyncConnection) -> PostOutput:
    query = """
            INSERT INTO posts(user_id,title,content)
            VALUES (
                %(user_id)s,
                %(title)s,
                %(content)s
            )
            RETURNING *
            """

    async with conn.cursor(row_factory=class_row(PostOutput)) as cur:
        await cur.execute(query, (data.model_dump()))
        return await cur.fetchone()


async def get_post_service(user_id: int, conn: AsyncConnection) -> PostOutput:
    query = """
            SELECT * FROM posts
            WHERE user_id = %s;
            """

    async with conn.cursor(row_factory=class_row(PostOutput)) as cur:
        await cur.execute(query, (user_id,))
        return await cur.fetchall()
