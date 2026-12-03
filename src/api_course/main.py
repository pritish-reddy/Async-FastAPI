from contextlib import asynccontextmanager
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, status
from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation

from api_course.auth.schemas import UserCreate, UserResponse
from api_course.auth.service import create_user_service, get_user_service
from api_course.core.db import close, get_conn, open
from api_course.core.service import check_user_exists
from api_course.posts.schemas import CreatePost, PostOutput
from api_course.posts.service import create_post_service, get_post_service

DBConn = Annotated[AsyncConnection, Depends(get_conn)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    await open()
    yield
    await close()


app = FastAPI(lifespan=lifespan)


@app.post(
    "/users/posts", response_model=PostOutput, status_code=status.HTTP_201_CREATED
)
async def create_post(payload: CreatePost, conn: DBConn):
    if await check_user_exists(payload.user_id, conn):
        post = await create_post_service(payload, conn)
        return post
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="User not found..Create user first",
    )


@app.get("/users/posts/{user_id}")
async def get_post(user_id: int, conn: DBConn):
    if await check_user_exists(user_id, conn):
        posts = await get_post_service(user_id, conn)
        if posts == []:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="user doesnot have any posts",
            )
        return posts
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="User not found..Create user first",
    )


@app.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(payload: UserCreate, conn: DBConn):
    try:
        return await create_user_service(conn, payload)
    except UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )


@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, conn: DBConn):
    user = await get_user_service(user_id, conn)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    return user


@app.get("/")
async def root():
    return {"message": "Hello World"}


def main():
    uvicorn.run("api_course.main:app", host="127.0.0.1", port=8000, reload=True)
