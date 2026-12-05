from datetime import date

from sqlalchemy import BigInteger, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from api_course.core.db import Base


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(50))
    content: Mapped[str] = mapped_column(Text)
    published: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[date] = mapped_column(server_default=func.current_date())
