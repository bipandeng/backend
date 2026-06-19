"""社交系统 ORM 模型（Phase 4：好友请求、好友关系）。"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Index, text
from sqlmodel import Field, SQLModel

from app.core.datetime_utils import now_naive


class FriendRequest(SQLModel, table=True):
    """好友请求表（状态机：pending → accepted / rejected / cancelled）。"""

    __tablename__ = "friend_requests"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    from_user_id: UUID = Field(
        foreign_key="users.id", index=True, nullable=False, ondelete="CASCADE"
    )
    to_user_id: UUID = Field(foreign_key="users.id", index=True, nullable=False, ondelete="CASCADE")
    message: str | None = Field(default=None, max_length=200)
    status: str = Field(default="pending", max_length=20)
    created_at: datetime = Field(default_factory=now_naive, nullable=False)
    updated_at: datetime = Field(default_factory=now_naive, nullable=False)

    __table_args__ = (
        # 部分唯一索引：同一对 from→to 只能有一个 pending 请求
        Index(
            "idx_friend_req_pending_unique",
            "from_user_id",
            "to_user_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
        Index("idx_friend_req_to", "to_user_id", "status", "created_at"),
    )


class Friendship(SQLModel, table=True):
    """好友关系表（双向记录：A→B 和 B→A 各一行）。"""

    __tablename__ = "friendships"

    user_id: UUID = Field(
        foreign_key="users.id", primary_key=True, nullable=False, ondelete="CASCADE"
    )
    friend_id: UUID = Field(
        foreign_key="users.id", primary_key=True, nullable=False, ondelete="CASCADE"
    )
    created_at: datetime = Field(default_factory=now_naive, nullable=False)

    __table_args__ = (
        CheckConstraint("user_id != friend_id"),
        Index("idx_friendships_user_created", "user_id", "created_at"),
    )
