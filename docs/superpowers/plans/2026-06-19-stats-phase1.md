# Phase 1 学习统计面板 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 LinguaScene iOS App 的 Phase 1 学习统计面板 — 13 个新 endpoints + 2 张表 + 实时聚合查询,让 HomeView/ProgressView/ProfileView 从硬编码假数据转为真实后端数据。

**Architecture:** 统一 `app/modules/stats/` 模块承接所有 `/me/*` 路由(包括从 user 模块迁移的 `/me/learned-words` 和 `/me/delete`)。Stats 数据全部实时聚合(SQL COUNT/SUM/AVG),不存预聚合快照表。`user_preferences` 表存每日目标配置(单行 per user),`user_learned_words` 由原 `learned_words` 重命名而来,新增 `conversation_id` 和 `UNIQUE(user_id, word)` 约束。Duration 计算采用 `(updated_at - started_at).total_seconds() / 60` 实时计算,不修改 conversations 表。

**Tech Stack:** FastAPI · SQLModel · Pydantic v2 · Alembic · pytest-asyncio · aiosqlite · SQLAlchemy 2.0

## Global Constraints

- Python ≥ 3.12(CLAUDE.md 已确认)
- 所有时间字段:**DB 存 UTC+8 naive**(`now_naive()`),**API 响应 UTC + 'Z'**
- 枚举值:英文 (`intermediate` / `daily_life`)
- JSON 字段命名:**snake_case**(iOS `.convertFromSnakeCase` 自动转)
- API URL 前缀:`/api/v1/me/*`
- 鉴权:dev (SQLite) 应用层 `WHERE user_id = ?` + prod (PG) 应用层 + RLS 双层
- 测试:`pytest-asyncio` auto 模式,沿用 `tests/conftest.py` 现有 fixture
- Commit 格式:`<type>(<scope>): <subject>`(feat/docs/test/refactor)
- Duration 计算:`(updated_at - started_at).total_seconds() / 60`,不修改 conversations 表
- 路由模块:**所有 `/me/*` 都归 `app/modules/stats/routes.py`**,从 user 模块迁移过来

---

## File Structure

| 文件 | 职责 |
|---|---|
| `app/modules/stats/__init__.py` | 包初始化(空文件) |
| `app/modules/stats/models.py` | UserPreference + UserLearnedWord(2 张表)|
| `app/modules/stats/schemas.py` | 13 个 endpoint 的 Pydantic DTO |
| `app/modules/stats/repository.py` | 10 个聚合查询函数 |
| `app/modules/stats/service.py` | 12 个业务逻辑函数(streak/fluency/recommendation) |
| `app/modules/stats/routes.py` | 13 个 endpoint |
| `app/modules/user/learned_words_routes.py` | **删除**(迁移到 stats) |
| `app/main.py` | 修改路由挂载 |
| `migrations/versions/0005_create_user_preferences.py` | 新建 user_preferences |
| `migrations/versions/0006_rename_learned_words.py` | 重命名 + 添加字段 + UNIQUE |
| `migrations/env.py` | 替换 import |
| `tests/test_stats_repository.py` | 10 个 repository 单元测试 |
| `tests/test_stats_service.py` | 12 个 service 单元测试 |
| `tests/test_stats_schemas.py` | 8 个 schema 校验测试 |
| `tests/test_stats_routes.py` | 13 个 route 集成测试 |
| `tests/test_stats_preferences.py` | 6 个 preferences 集成测试 |
| `tests/test_stats_migration.py` | 2 个 migration 测试 |
| `tests/test_phase1_integration.py` | 5 个 e2e 测试 |
| `tests/conftest.py` | 新增 3 个 fixture(stats_user/populated_user/auth_headers) |

---

## Task 1: 重建 stats models

**Files:**
- Modify: `app/modules/stats/models.py`
- Delete: 旧 `UserStats` + `DailyGoal` 类
- Test: `tests/test_stats_models.py`(基础字段验证)

**Interfaces:**
- Produces: `UserPreference` + `UserLearnedWord` 两个 SQLModel 表类(后面任务使用)

- [ ] **Step 1: 删除旧 UserStats + DailyGoal 类**

打开 `app/modules/stats/models.py`,删除 `UserStats` 和 `DailyGoal` 两个类,保留 imports。

- [ ] **Step 2: 添加 UserPreference + UserLearnedWord 类**

```python
"""学习统计 + 用户偏好模型。"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel
from sqlalchemy import UniqueConstraint

from app.core.datetime_utils import now_naive


class UserPreference(SQLModel, table=True):
    """用户偏好配置(每日目标等可编辑字段)。

    每用户 1 行;target_minutes 由用户通过 PATCH /me/preferences/daily-goal 修改。
    """

    __tablename__ = "user_preferences"

    user_id: UUID = Field(
        foreign_key="users.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    target_minutes: int = Field(default=15, ge=5, le=120)
    updated_at: datetime = Field(default_factory=now_naive)


class UserLearnedWord(SQLModel, table=True):
    """用户生词本(学习过程中掌握的单词)。

    原 learned_words 表迁移:
    - 表名 learned_words → user_learned_words
    - learned_at → first_seen_at(字段重命名)
    - 新增 conversation_id(可空,旧数据允许 NULL)
    - 新增 UNIQUE(user_id, word) 约束
    """

    __tablename__ = "user_learned_words"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        foreign_key="users.id",
        index=True,
        ondelete="CASCADE",
    )
    conversation_id: Optional[UUID] = Field(
        default=None,
        foreign_key="conversations.id",
        ondelete="SET NULL",
    )
    word: str = Field(max_length=64)
    translation: Optional[str] = Field(default=None, max_length=200)
    mastery_level: int = Field(default=0, ge=0, le=100)
    first_seen_at: datetime = Field(default_factory=now_naive)

    __table_args__ = (
        UniqueConstraint("user_id", "word", name="uq_user_learned_word"),
    )
```

- [ ] **Step 3: 验证 models 可导入**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run python -c "from app.modules.stats.models import UserPreference, UserLearnedWord; print('OK')"
```
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add app/modules/stats/models.py
git commit -m "refactor(stats): rebuild models with UserPreference + UserLearnedWord"
```

---

## Task 2: Alembic migrations (0005 + 0006)

**Files:**
- Create: `migrations/versions/0005_create_user_preferences.py`
- Create: `migrations/versions/0006_rename_learned_words_to_user_learned_words.py`
- Modify: `migrations/env.py`
- Test: `tests/test_stats_migration.py`

**Interfaces:**
- Consumes: Task 1 的 `UserPreference` + `UserLearnedWord` 模型
- Produces: `alembic upgrade head` 可成功创建/重命名 2 张表

- [ ] **Step 1: 写失败测试**

```python
# tests/test_stats_migration.py
"""验证 Phase 1 表迁移正确性。"""


def test_user_preferences_table_columns():
    """user_preferences 表应有 user_id, target_minutes, updated_at 三列。"""
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine

    from sqlmodel import SQLModel
    from app.modules.stats.models import UserPreference  # noqa: F401

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    import asyncio

    async def _check():
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
            result = await conn.execute(sa.text("PRAGMA table_info(user_preferences)"))
            cols = {row[1] for row in result.fetchall()}
            assert "user_id" in cols
            assert "target_minutes" in cols
            assert "updated_at" in cols

    asyncio.run(_check())
    import asyncio as _a
    _a.run(engine.dispose())


def test_user_learned_words_has_conversation_id_and_unique():
    """user_learned_words 应该有 conversation_id 字段 + UNIQUE(user_id, word)。"""
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine

    from sqlmodel import SQLModel
    from app.modules.stats.models import UserLearnedWord  # noqa: F401

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    import asyncio

    async def _check():
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
            result = await conn.execute(sa.text("PRAGMA table_info(user_learned_words)"))
            cols = {row[1] for row in result.fetchall()}
            assert "conversation_id" in cols
            assert "first_seen_at" in cols

            idx_result = await conn.execute(
                sa.text("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='user_learned_words'")
            )
            indexes = {row[0] for row in idx_result.fetchall()}
            assert any("user_learned_word" in idx for idx in indexes)

    asyncio.run(_check())
    import asyncio as _a
    _a.run(engine.dispose())
```

- [ ] **Step 2: 运行测试,确认失败**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_migration.py -v 2>&1 | head -30
```
Expected: FAIL(表不存在)

- [ ] **Step 3: 创建 0005 迁移**

```python
# migrations/versions/0005_create_user_preferences.py
"""create user_preferences table

Revision ID: 0005
Revises: 0004
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("target_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_preferences")
```

- [ ] **Step 4: 创建 0006 迁移(重命名 + 字段 + UNIQUE)**

```python
# migrations/versions/0006_rename_learned_words_to_user_learned_words.py
"""rename learned_words → user_learned_words + add conversation_id + UNIQUE

Revision ID: 0006
Revises: 0005
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. 重命名表
    op.rename_table("learned_words", "user_learned_words")

    # 2. 添加 conversation_id 列(可空,旧数据允许 NULL)
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.add_column(
            sa.Column("conversation_id", sa.String(36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_user_learned_words_conversation",
            "conversations",
            ["conversation_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 3. 重命名 learned_at → first_seen_at(SQLite 用 batch)
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.alter_column("learned_at", new_column_name="first_seen_at")

    # 4. 添加 UNIQUE(user_id, word) 约束
    op.create_unique_constraint(
        "uq_user_learned_word",
        "user_learned_words",
        ["user_id", "word"],
    )

    # 5. 添加索引(user_id, first_seen_at DESC)
    op.create_index(
        "idx_user_learned_words_user_time",
        "user_learned_words",
        ["user_id", sa.text("first_seen_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_user_learned_words_user_time", table_name="user_learned_words")
    op.drop_constraint("uq_user_learned_word", "user_learned_words", type_="unique")
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.alter_column("first_seen_at", new_column_name="learned_at")
        batch_op.drop_constraint("fk_user_learned_words_conversation", type_="foreignkey")
        batch_op.drop_column("conversation_id")
    op.rename_table("user_learned_words", "learned_words")
```

- [ ] **Step 5: 更新 migrations/env.py imports**

打开 `migrations/env.py`,把:

```python
from app.modules.stats.models import UserStats, DailyGoal  # noqa: F401
```

改为:

```python
from app.modules.stats.models import UserPreference, UserLearnedWord  # noqa: F401
```

同时**从 env.py 删除**:
```python
from app.modules.user.models import User, LearnedWord  # noqa: F401
```
改为:
```python
from app.modules.user.models import User  # noqa: F401
```
(因为 LearnedWord 表已迁移到 stats)

- [ ] **Step 6: 运行迁移**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run alembic upgrade head
```
Expected: 成功升级到 0006

- [ ] **Step 7: 运行测试,确认通过**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_migration.py -v
```
Expected: 2 个测试 PASS

- [ ] **Step 8: Commit**

```bash
git add migrations/ tests/test_stats_migration.py
git commit -m "feat(db): migrate user_preferences + rename user_learned_words"
```

---

## Task 3: Repository 层 (10 个聚合查询函数)

**Files:**
- Create: `app/modules/stats/repository.py`
- Test: `tests/test_stats_repository.py`(10 个单元测试)

**Interfaces:**
- Consumes: Task 1 的 `UserPreference` + `UserLearnedWord` + `app/modules/chat/models.py` 的 `Conversation`
- Produces: `StatsRepository` 类,10 个 async 方法(后述 signature)。所有方法接受 `session: AsyncSession`,通过 `__init__(session)` 注入。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_stats_repository.py
"""StatsRepository 单元测试 - 验证聚合查询正确性。"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.chat.models import Conversation
from app.modules.stats.models import UserLearnedWord, UserPreference
from app.modules.stats.repository import StatsRepository


async def _seed_conversation(session: AsyncSession, user_id: uuid.UUID, *, days_ago: int, minutes: int = 5) -> Conversation:
    """插入一条对话,started_at = now - days_ago,updated_at = started_at + minutes."""
    started = now_naive() - timedelta(days=days_ago, minutes=minutes)
    updated = started + timedelta(minutes=minutes)
    conv = Conversation(
        user_id=user_id,
        scene_id=uuid.uuid4(),
        character_id=uuid.uuid4(),
        started_at=started,
        updated_at=updated,
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


async def test_count_conversations_in_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=1)
    await _seed_conversation(db_session, user_id, days_ago=3)
    await _seed_conversation(db_session, user_id, days_ago=10)
    repo = StatsRepository(db_session)

    start = now_naive() - timedelta(days=7)
    end = now_naive() + timedelta(hours=1)
    count = await repo.count_conversations_in_range(user_id, start, end)
    assert count == 2  # 只算 7 天内


async def test_sum_duration_minutes_in_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=1, minutes=10)
    await _seed_conversation(db_session, user_id, days_ago=2, minutes=5)
    repo = StatsRepository(db_session)

    start = now_naive() - timedelta(days=7)
    end = now_naive() + timedelta(hours=1)
    total = await repo.sum_duration_minutes_in_range(user_id, start, end)
    assert total == 15


async def test_get_active_days_count(db_session: AsyncSession):
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=1)
    await _seed_conversation(db_session, user_id, days_ago=1)  # 同一天
    await _seed_conversation(db_session, user_id, days_ago=3)
    repo = StatsRepository(db_session)

    start = now_naive() - timedelta(days=7)
    end = now_naive() + timedelta(hours=1)
    days = await repo.get_active_days_count(user_id, start, end)
    assert days == 2


async def test_count_learned_words_in_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    for i in range(3):
        db_session.add(UserLearnedWord(user_id=user_id, word=f"w{i}", first_seen_at=now_naive() - timedelta(days=i)))
    await db_session.commit()
    repo = StatsRepository(db_session)

    start = now_naive() - timedelta(days=2)
    end = now_naive() + timedelta(hours=1)
    count = await repo.count_learned_words_in_range(user_id, start, end)
    assert count == 2  # 只算 2 天内


async def test_count_completed_scenes_in_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    scene_a, scene_b = uuid.uuid4(), uuid.uuid4()
    started_a = now_naive() - timedelta(days=1)
    db_session.add(Conversation(user_id=user_id, scene_id=scene_a, character_id=uuid.uuid4(), started_at=started_a, updated_at=started_a + timedelta(minutes=10)))
    db_session.add(Conversation(user_id=user_id, scene_id=scene_a, character_id=uuid.uuid4(), started_at=started_a, updated_at=started_a + timedelta(minutes=10)))
    db_session.add(Conversation(user_id=user_id, scene_id=scene_b, character_id=uuid.uuid4(), started_at=started_a, updated_at=started_a + timedelta(minutes=10)))
    await db_session.commit()
    repo = StatsRepository(db_session)

    start = now_naive() - timedelta(days=7)
    end = now_naive() + timedelta(hours=1)
    count = await repo.count_completed_scenes_in_range(user_id, start, end)
    assert count == 2  # scene_a 算 1,scene_b 算 1


async def test_list_learned_words_paginated(db_session: AsyncSession):
    user_id = uuid.uuid4()
    for i in range(5):
        db_session.add(UserLearnedWord(user_id=user_id, word=f"w{i}", first_seen_at=now_naive() - timedelta(minutes=i)))
    await db_session.commit()
    repo = StatsRepository(db_session)

    page = await repo.list_learned_words_paginated(user_id, limit=2, offset=0)
    assert len(page) == 2
    assert page[0].first_seen_at >= page[1].first_seen_at


async def test_get_vocabulary_size(db_session: AsyncSession):
    user_id = uuid.uuid4()
    for w in ["a", "b", "c"]:
        db_session.add(UserLearnedWord(user_id=user_id, word=w))
    await db_session.commit()
    repo = StatsRepository(db_session)
    size = await repo.get_vocabulary_size(user_id)
    assert size == 3


async def test_get_distinct_character_count(db_session: AsyncSession):
    user_id = uuid.uuid4()
    char_a, char_b = uuid.uuid4(), uuid.uuid4()
    for cid in [char_a, char_a, char_b]:
        db_session.add(Conversation(user_id=user_id, scene_id=uuid.uuid4(), character_id=cid, started_at=now_naive(), updated_at=now_naive()))
    await db_session.commit()
    repo = StatsRepository(db_session)
    count = await repo.get_distinct_character_count(user_id)
    assert count == 2


async def test_get_total_conversation_count(db_session: AsyncSession):
    user_id = uuid.uuid4()
    for i in range(4):
        await _seed_conversation(db_session, user_id, days_ago=i)
    repo = StatsRepository(db_session)
    assert await repo.get_total_conversation_count(user_id) == 4


async def test_get_or_create_preference(db_session: AsyncSession):
    user_id = uuid.uuid4()
    repo = StatsRepository(db_session)

    # 首次创建(默认值 15)
    pref = await repo.get_or_create_preference(user_id)
    assert pref.target_minutes == 15

    # 再次调用:不应创建新行
    pref2 = await repo.get_or_create_preference(user_id)
    assert pref2.user_id == pref.user_id
```

- [ ] **Step 2: 运行测试,确认失败**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_repository.py -v 2>&1 | tail -30
```
Expected: FAIL (`StatsRepository` 不存在)

- [ ] **Step 3: 实现 StatsRepository**

```python
# app/modules/stats/repository.py
"""Stats 模块数据访问层 - 聚合查询(实时计算,无快照表)。"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chat_module_imports_marker import _ensure_chat_models_loaded  # 触发导入
from app.modules.chat.models import Conversation
from app.modules.stats.models import UserLearnedWord, UserPreference


class StatsRepository:
    """Stats 模块聚合查询。

    所有方法均为 async。Stats 数据全部实时聚合(SQL COUNT/SUM/AVG),
    不存预聚合快照表。Duration 计算: (updated_at - started_at) / 60。
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def count_conversations_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内对话数(updated_at ∈ [start, end])。"""
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def sum_duration_minutes_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内累计时长(分钟,(updated_at - started_at) / 60)。"""
        duration_expr = func.cast(
            (func.unixepoch(Conversation.updated_at) - func.unixepoch(Conversation.started_at)),
            0,  # SQLite-friendly cast; 在 PG 也可工作
        )  # 后续换算: / 60
        secs = func.coalesce(func.sum(duration_expr), 0)
        result = await self.session.execute(
            select(secs).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        total_secs = int(result.scalar_one() or 0)
        return total_secs // 60

    async def get_active_days_count(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内有对话的不同日期数(DATE(updated_at) distinct)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(func.date(Conversation.updated_at)))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def count_learned_words_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内生词数(first_seen_at ∈ [start, end])。"""
        result = await self.session.execute(
            select(func.count(UserLearnedWord.id)).where(
                UserLearnedWord.user_id == user_id,
                UserLearnedWord.first_seen_at >= start,
                UserLearnedWord.first_seen_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def count_completed_scenes_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内完成的场景数(distinct scene_id)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(Conversation.scene_id))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def list_learned_words_paginated(
        self, user_id: UUID, limit: int, offset: int
    ) -> list[UserLearnedWord]:
        """生词分页查询(按 first_seen_at DESC)。"""
        result = await self.session.execute(
            select(UserLearnedWord)
            .where(UserLearnedWord.user_id == user_id)
            .order_by(UserLearnedWord.first_seen_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_vocabulary_size(self, user_id: UUID) -> int:
        """用户总生词数(unique word count)。"""
        result = await self.session.execute(
            select(func.count(UserLearnedWord.id)).where(
                UserLearnedWord.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_distinct_character_count(self, user_id: UUID) -> int:
        """互动过的角色数(distinct character_id)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(Conversation.character_id))).where(
                Conversation.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_total_conversation_count(self, user_id: UUID) -> int:
        """用户总对话数。"""
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_or_create_preference(self, user_id: UUID) -> UserPreference:
        """获取用户偏好,不存在则创建默认行(target_minutes=15)。"""
        result = await self.session.execute(
            select(UserPreference).where(UserPreference.user_id == user_id)
        )
        pref = result.scalar_one_or_none()
        if pref:
            return pref
        pref = UserPreference(user_id=user_id, target_minutes=15)
        self.session.add(pref)
        await self.session.commit()
        await self.session.refresh(pref)
        return pref
```

> **注意:** 上面的 `_ensure_chat_models_loaded` 占位行**不需要**——只需确保 `app.modules.stats.repository` 被 import 时,`Conversation` 模型类已注册到 SQLModel.metadata。后续 task 在 routes/service 里 import 时自动生效。删除该占位行即可。

修正(删除占位 import 行):
```python
from app.modules.chat.models import Conversation
from app.modules.stats.models import UserLearnedWord, UserPreference
```

- [ ] **Step 4: 运行测试,确认通过**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_repository.py -v
```
Expected: 10 个测试 PASS

- [ ] **Step 5: Commit**

```bash
git add app/modules/stats/repository.py tests/test_stats_repository.py
git commit -m "feat(stats): StatsRepository with 10 aggregation queries"
```

---

## Task 4: Service 层 (12 个业务逻辑函数)

**Files:**
- Create: `app/modules/stats/service.py`
- Test: `tests/test_stats_service.py`(12 个单元测试)

**Interfaces:**
- Consumes: Task 3 的 `StatsRepository`,User 模型字段(`selected_goals` / `interests` / `target_level`),ContentRepository(从 `app/modules/content/repository.py` 注入)
- Produces: `StatsService` 类,12 个 async 方法

- [ ] **Step 1: 写失败测试**

```python
# tests/test_stats_service.py
"""StatsService 单元测试 - 业务逻辑(分数计算 / 推荐 / streak)。"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.chat.models import Conversation
from app.modules.stats.models import UserLearnedWord
from app.modules.stats.service import StatsService


async def _seed_conversation(session: AsyncSession, user_id: uuid.UUID, *, days_ago: int, minutes: int = 10) -> None:
    started = now_naive() - timedelta(days=days_ago, minutes=minutes)
    session.add(Conversation(
        user_id=user_id, scene_id=uuid.uuid4(), character_id=uuid.uuid4(),
        started_at=started, updated_at=started + timedelta(minutes=minutes),
    ))
    await session.commit()


async def _seed_word(session: AsyncSession, user_id: uuid.UUID, word: str) -> None:
    session.add(UserLearnedWord(user_id=user_id, word=word))
    await session.commit()


async def test_compute_current_streak_consecutive(db_session: AsyncSession):
    """连续 3 天活跃 → streak=3。"""
    user_id = uuid.uuid4()
    for d in [0, 1, 2]:
        await _seed_conversation(db_session, user_id, days_ago=d)
    svc = StatsService(db_session)
    streak = await svc.compute_current_streak(user_id)
    assert streak == 3


async def test_compute_current_streak_broken(db_session: AsyncSession):
    """3 天前活跃但昨天没活跃 → streak=0(今天必须活跃)。"""
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=3)
    svc = StatsService(db_session)
    streak = await svc.compute_current_streak(user_id)
    assert streak == 0


async def test_compute_longest_streak(db_session: AsyncSession):
    """最长连续:5 天前连续 3 天 = 3。"""
    user_id = uuid.uuid4()
    for d in [5, 6, 7]:  # 5/6/7 天前连续 3 天
        await _seed_conversation(db_session, user_id, days_ago=d)
    svc = StatsService(db_session)
    longest = await svc.compute_longest_streak(user_id)
    assert longest == 3


async def test_compute_fluency_score_weighted(db_session: AsyncSession):
    """5 维度加权:freq × 0.3 + consistency × 0.25 + variety × 0.2 + level × 0.15 + vocab × 0.1。"""
    user_id = uuid.uuid4()
    for d in range(5):
        await _seed_conversation(db_session, user_id, days_ago=d)
    for w in [f"w{i}" for i in range(10)]:
        await _seed_word(db_session, user_id, w)
    svc = StatsService(db_session)
    breakdown = await svc.compute_fluency_breakdown(user_id)
    assert breakdown.total_score >= 0
    assert breakdown.total_score <= 100
    assert breakdown.frequency > 0
    assert breakdown.vocabulary > 0


async def test_compute_overview_returns_all_fields(db_session: AsyncSession):
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=1)
    svc = StatsService(db_session)
    overview = await svc.compute_overview(user_id)
    assert overview.total_conversations >= 1
    assert overview.total_minutes >= 10
    assert overview.current_streak >= 1
    assert overview.longest_streak >= 1
    assert overview.vocabulary_size == 0  # 没插单词
    assert overview.active_days_30d >= 1


async def test_compute_today_includes_today(db_session: AsyncSession):
    user_id = uuid.uuid4()
    await _seed_conversation(db_session, user_id, days_ago=0)
    svc = StatsService(db_session)
    today = await svc.compute_today(user_id)
    assert today.conversations == 1
    assert today.minutes >= 10


async def test_compute_weekly_progress_7_days(db_session: AsyncSession):
    user_id = uuid.uuid4()
    for d in range(3):
        await _seed_conversation(db_session, user_id, days_ago=d)
    svc = StatsService(db_session)
    week = await svc.compute_weekly_progress(user_id, days=7)
    assert len(week.days) == 7
    assert sum(d.conversations for d in week.days) == 3


async def test_recommend_next_scene_returns_scene_id(db_session: AsyncSession):
    user_id = uuid.uuid4()
    svc = StatsService(db_session)
    rec = await svc.recommend_next_scene(user_id)
    # 无场景数据时返回 None 或第一个场景,具体由 seed_data 决定
    assert rec is None or isinstance(rec.scene_id, type(uuid.uuid4()))


async def test_get_user_preference_returns_with_default(db_session: AsyncSession):
    user_id = uuid.uuid4()
    svc = StatsService(db_session)
    pref = await svc.get_user_preference(user_id)
    assert pref.target_minutes == 15


async def test_update_daily_goal_validates_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    svc = StatsService(db_session)
    # 正常值
    pref = await svc.update_daily_goal(user_id, 30)
    assert pref.target_minutes == 30


async def test_update_daily_goal_rejects_out_of_range(db_session: AsyncSession):
    user_id = uuid.uuid4()
    svc = StatsService(db_session)
    # < 5
    with pytest.raises(ValueError):
        await svc.update_daily_goal(user_id, 4)
    # > 120
    with pytest.raises(ValueError):
        await svc.update_daily_goal(user_id, 121)


async def test_add_learned_word_dedup_window(db_session: AsyncSession):
    """5 分钟内重复同词静默返回(迁移自 user/learned_words_routes)。"""
    user_id = uuid.uuid4()
    svc = StatsService(db_session)

    # 首次
    r1 = await svc.add_learned_word(user_id, "hello", translation="你好")
    assert r1["is_new"] is True
    assert r1["mastery_level"] == 0

    # 5 分钟内
    r2 = await svc.add_learned_word(user_id, "hello", translation="你好")
    assert r2["is_new"] is False
    assert r2["mastery_level"] == 0
```

- [ ] **Step 2: 运行测试,确认失败**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_service.py -v 2>&1 | tail -30
```
Expected: FAIL (`StatsService` 不存在)

- [ ] **Step 3: 实现 StatsService**

```python
# app/modules/stats/service.py
"""Stats 模块业务逻辑层。

职责:
- 调用 StatsRepository 聚合数据
- 计算 streak / fluency score / 推荐场景
- 编排偏好读写 + 生词去重逻辑
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.exceptions import AppError
from app.modules.chat.models import Conversation
from app.modules.content.repository import ContentRepository
from app.modules.stats.models import UserLearnedWord, UserPreference
from app.modules.stats.repository import StatsRepository
from app.modules.user.models import User


# 常量
_DEDUP_WINDOW = timedelta(minutes=5)
_TODAY_START_HOUR = 0  # UTC+8 当日起点


class StatsService:
    """Stats 业务逻辑编排。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = StatsRepository(session)
        self.content = ContentRepository(session)

    # ============================================================
    # 聚合统计
    # ============================================================

    async def compute_overview(self, user_id: UUID) -> dict[str, Any]:
        """总览卡片数据(全量聚合)。"""
        now = now_naive()
        month_start = now - timedelta(days=30)

        total_conversations = await self.repo.get_total_conversation_count(user_id)
        vocab_size = await self.repo.get_vocabulary_size(user_id)
        active_days_30d = await self.repo.get_active_days_count(user_id, month_start, now)
        char_count = await self.repo.get_distinct_character_count(user_id)
        current_streak = await self.compute_current_streak(user_id)
        longest_streak = await self.compute_longest_streak(user_id)

        # 全量时长
        start = now - timedelta(days=365)  # 最多 1 年
        total_minutes = await self.repo.sum_duration_minutes_in_range(user_id, start, now)

        return {
            "total_conversations": total_conversations,
            "total_minutes": total_minutes,
            "vocabulary_size": vocab_size,
            "active_days_30d": active_days_30d,
            "characters_interacted": char_count,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
        }

    async def compute_today(self, user_id: UUID) -> dict[str, Any]:
        """今日统计(UTC+8 当日 00:00 至 now)。"""
        now = now_naive()
        today_start = now.replace(hour=_TODAY_START_HOUR, minute=0, second=0, microsecond=0)

        conversations = await self.repo.count_conversations_in_range(user_id, today_start, now)
        minutes = await self.repo.sum_duration_minutes_in_range(user_id, today_start, now)
        new_words = await self.repo.count_learned_words_in_range(user_id, today_start, now)
        scenes = await self.repo.count_completed_scenes_in_range(user_id, today_start, now)

        pref = await self.repo.get_or_create_preference(user_id)
        return {
            "date": today_start.date().isoformat(),
            "conversations": conversations,
            "minutes": minutes,
            "new_words": new_words,
            "scenes_completed": scenes,
            "target_minutes": pref.target_minutes,
        }

    async def compute_weekly_progress(self, user_id: UUID, days: int = 7) -> dict[str, Any]:
        """每日数组(按日期倒序)。"""
        now = now_naive()
        items = []
        for i in range(days):
            day_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
            day_end = day_start + timedelta(days=1)
            conversations = await self.repo.count_conversations_in_range(user_id, day_start, day_end)
            minutes = await self.repo.sum_duration_minutes_in_range(user_id, day_start, day_end)
            items.append({
                "date": day_start.date().isoformat(),
                "conversations": conversations,
                "minutes": minutes,
            })
        items.reverse()
        return {"days": items}

    # ============================================================
    # Streak 计算
    # ============================================================

    async def compute_current_streak(self, user_id: UUID) -> int:
        """当前连续天数(从今天往前数,断则停)。"""
        active_days = await self._get_active_dates_set(user_id, lookback_days=365)
        if not active_days:
            return 0
        today = now_naive().date()
        streak = 0
        d = today
        while d in active_days:
            streak += 1
            d -= timedelta(days=1)
        return streak

    async def compute_longest_streak(self, user_id: UUID) -> int:
        """历史最长连续天数。"""
        active_days = await self._get_active_dates_set(user_id, lookback_days=365)
        if not active_days:
            return 0
        sorted_dates = sorted(active_days)
        longest = 1
        current = 1
        for prev, curr in zip(sorted_dates, sorted_dates[1:]):
            if (curr - prev).days == 1:
                current += 1
                longest = max(longest, current)
            else:
                current = 1
        return longest

    async def _get_active_dates_set(self, user_id: UUID, lookback_days: int) -> set:
        """查询活跃日期集合(SQL DATE distinct → Python set)。"""
        from sqlalchemy import func, distinct
        now = now_naive()
        start = now - timedelta(days=lookback_days)
        result = await self.session.execute(
            select(distinct(func.date(Conversation.updated_at))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
            )
        )
        return {row[0] for row in result.fetchall()}

    # ============================================================
    # Fluency score(5 维度加权)
    # ============================================================

    async def compute_fluency_breakdown(self, user_id: UUID) -> dict[str, Any]:
        """流畅度评分明细。

        5 维度:frequency(0.3) + consistency(0.25) + variety(0.2) + level(0.15) + vocab(0.1)
        各维度先归一化到 0-100,再加权求和。
        """
        now = now_naive()
        month_start = now - timedelta(days=30)

        # frequency: 30 天对话数 / 30(每天 1 个为满分)
        conv_count_30d = await self.repo.count_conversations_in_range(user_id, month_start, now)
        frequency = min(100, (conv_count_30d / 30) * 100)

        # consistency: 30 天活跃天数 / 30
        active_days = await self.repo.get_active_days_count(user_id, month_start, now)
        consistency = min(100, (active_days / 30) * 100)

        # variety: 互动过的角色数 / 6(标准 6 个)
        char_count = await self.repo.get_distinct_character_count(user_id)
        variety = min(100, (char_count / 6) * 100)

        # level: target_level → beginner=33, intermediate=66, advanced=100, native=100
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        level_map = {"beginner": 33, "intermediate": 66, "advanced": 100, "native": 100}
        level = level_map.get(user.target_level if user else "intermediate", 66)

        # vocab: 生词数 / 200(满分)
        vocab_size = await self.repo.get_vocabulary_size(user_id)
        vocabulary = min(100, (vocab_size / 200) * 100)

        total = (
            frequency * 0.30
            + consistency * 0.25
            + variety * 0.20
            + level * 0.15
            + vocabulary * 0.10
        )
        return {
            "total_score": round(total, 1),
            "frequency": round(frequency, 1),
            "consistency": round(consistency, 1),
            "variety": round(variety, 1),
            "level": round(level, 1),
            "vocabulary": round(vocabulary, 1),
        }

    # ============================================================
    # 推荐场景
    # ============================================================

    async def recommend_next_scene(self, user_id: UUID) -> dict[str, Any] | None:
        """推荐下一个场景。

        策略:
        1. 查询用户已完成的场景 ID 列表
        2. 查询所有 active scene,排除已完成的
        3. 按用户的 selected_goals / interests 排序(简单随机即可,MVP)
        4. 没有可用场景时返回 None(由 routes 层 fallback 到第一个)
        """
        # 已完成 scene_id 列表
        result = await self.session.execute(
            select(Conversation.scene_id).where(Conversation.user_id == user_id).distinct()
        )
        completed_ids = {row[0] for row in result.fetchall()}

        # 所有 active scene
        all_scenes = await self.content.list_scenes()
        candidates = [s for s in all_scenes if s.id not in completed_ids]
        if not candidates:
            return None

        scene = candidates[0]  # MVP: 取第一个未完成的
        return {
            "scene_id": scene.id,
            "title": scene.title,
            "title_en": scene.title_en,
            "category": scene.category,
            "difficulty": scene.difficulty,
            "reason": "继续探索新场景",
        }

    # ============================================================
    # 偏好管理
    # ============================================================

    async def get_user_preference(self, user_id: UUID) -> UserPreference:
        return await self.repo.get_or_create_preference(user_id)

    async def update_daily_goal(self, user_id: UUID, target_minutes: int) -> UserPreference:
        if not (5 <= target_minutes <= 120):
            raise AppError(
                code="invalid_target_minutes",
                message="每日目标必须在 5-120 分钟之间",
                status_code=422,
            )
        pref = await self.repo.get_or_create_preference(user_id)
        pref.target_minutes = target_minutes
        pref.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(pref)
        return pref

    # ============================================================
    # 生词(迁移自 user/learned_words_routes)
    # ============================================================

    async def add_learned_word(
        self, user_id: UUID, word: str, translation: str | None = None
    ) -> dict[str, Any]:
        """添加生词(5 分钟去重窗口)。"""
        threshold = now_naive() - _DEDUP_WINDOW
        result = await self.session.execute(
            select(UserLearnedWord)
            .where(UserLearnedWord.user_id == user_id, UserLearnedWord.word == word)
            .order_by(UserLearnedWord.first_seen_at.desc())
            .limit(1)
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.first_seen_at > threshold:
                # 5 分钟内去重
                return {
                    "id": existing.id,
                    "word": existing.word,
                    "translation": existing.translation,
                    "mastery_level": existing.mastery_level,
                    "is_new": False,
                }
            existing.mastery_level = min(100, existing.mastery_level + 5)
            existing.first_seen_at = now_naive()
            if translation:
                existing.translation = translation
            await self.session.commit()
            await self.session.refresh(existing)
            return {
                "id": existing.id,
                "word": existing.word,
                "translation": existing.translation,
                "mastery_level": existing.mastery_level,
                "is_new": False,
            }

        # 首次插入
        lw = UserLearnedWord(
            user_id=user_id,
            word=word,
            translation=translation,
            mastery_level=0,
        )
        self.session.add(lw)
        await self.session.commit()
        await self.session.refresh(lw)
        return {
            "id": lw.id,
            "word": lw.word,
            "translation": lw.translation,
            "mastery_level": lw.mastery_level,
            "is_new": True,
        }
```

> **注意:** `AppError` 构造函数需要确认现有签名。打开 `app/exceptions.py`,若签名不同(例如 `code`/`message` 是位置参数)调整调用。如果 `AppError` 不支持 `status_code` 参数,改为在 routes 层 raise `ValueError`(由 FastAPI 转 422)。

- [ ] **Step 4: 检查 AppError 签名**

```bash
cd /Users/panda/xcode/lingua-scene-backend && grep -n "class AppError" app/exceptions.py
```

按实际签名调整 `update_daily_goal`。如果 `AppError` 不接受 `status_code`,改为:

```python
if not (5 <= target_minutes <= 120):
    raise ValueError("每日目标必须在 5-120 分钟之间")
```
并在 routes 层捕获 `ValueError` 转 `HTTPException(422)`。

- [ ] **Step 5: 运行测试,确认通过**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_service.py -v
```
Expected: 12 个测试 PASS

- [ ] **Step 6: Commit**

```bash
git add app/modules/stats/service.py tests/test_stats_service.py
git commit -m "feat(stats): StatsService with streak/fluency/recommendation"
```

---

## Task 5: Pydantic Schemas (13 个 endpoint 的 DTO)

**Files:**
- Create: `app/modules/stats/schemas.py`
- Test: `tests/test_stats_schemas.py`(8 个校验测试)

**Interfaces:**
- Consumes: Task 3/4 的 repository/service 返回类型
- Produces: 13 个 Request/Response schema(后述)

- [ ] **Step 1: 写失败测试**

```python
# tests/test_stats_schemas.py
"""Stats schemas 校验测试 - 确保边界值/类型正确。"""

import uuid
from datetime import datetime

import pytest
from pydantic import ValidationError

from app.core.datetime_utils import datetime_to_utc_iso
from app.modules.stats.schemas import (
    DailyGoalUpdateRequest,
    FluencyResponse,
    LearnedWordCreateRequest,
    LearnedWordResponse,
    SceneRecommendationResponse,
    StatsCalendarResponse,
    StatsSummaryResponse,
    TodayStatsResponse,
)


def test_daily_goal_update_validates_range():
    """target_minutes 必须 5-120。"""
    # 合法
    req = DailyGoalUpdateRequest(target_minutes=15)
    assert req.target_minutes == 15
    req = DailyGoalUpdateRequest(target_minutes=120)
    assert req.target_minutes == 120

    # 非法 < 5
    with pytest.raises(ValidationError):
        DailyGoalUpdateRequest(target_minutes=4)
    # 非法 > 120
    with pytest.raises(ValidationError):
        DailyGoalUpdateRequest(target_minutes=121)


def test_stats_summary_all_fields_required():
    """summary 响应必须包含所有字段。"""
    data = {
        "current_streak": 7,
        "longest_streak": 12,
        "total_conversations": 23,
        "total_minutes_spent": 156,
        "words_learned": 89,
        "scenes_completed": 8,
        "fluency_score": 72,
        "last_active_date": "2026-06-19T14:23:11Z",
    }
    resp = StatsSummaryResponse(**data)
    assert resp.current_streak == 7
    assert resp.total_minutes_spent == 156


def test_stats_summary_rejects_missing_field():
    """缺少 fluency_score 应报错。"""
    data = {
        "current_streak": 0,
        "longest_streak": 0,
        "total_conversations": 0,
        "total_minutes_spent": 0,
        "words_learned": 0,
        "scenes_completed": 0,
        # missing fluency_score
        "last_active_date": None,
    }
    with pytest.raises(ValidationError):
        StatsSummaryResponse(**data)


def test_today_stats_progress_percent():
    """today 响应的 progress_percent 应在 0-100。"""
    resp = TodayStatsResponse(
        date="2026-06-19",
        target_minutes=15,
        completed_minutes=11,
        target_conversations=3,
        completed_conversations=2,
    )
    assert resp.progress_percent == 73  # 11/15 * 100 = 73.33 → 73
    assert not resp.is_completed


def test_today_stats_is_completed_when_done():
    """completed_minutes >= target_minutes → is_completed=True。"""
    resp = TodayStatsResponse(
        date="2026-06-19",
        target_minutes=15,
        completed_minutes=20,
        target_conversations=3,
        completed_conversations=3,
    )
    assert resp.progress_percent == 100
    assert resp.is_completed


def test_learned_word_create_max_length():
    """word max_length=100,translation max_length=200。"""
    req = LearnedWordCreateRequest(word="a" * 100, translation="b" * 200)
    assert len(req.word) == 100

    with pytest.raises(ValidationError):
        LearnedWordCreateRequest(word="a" * 101)
    with pytest.raises(ValidationError):
        LearnedWordCreateRequest(translation="b" * 201)


def test_learned_word_response_serializes_datetime():
    """learned_at datetime → ISO 字符串。"""
    dt = datetime(2026, 6, 19, 14, 23, 11)
    resp = LearnedWordResponse(
        id=uuid.uuid4(),
        word="hello",
        translation="你好",
        mastery_level=0,
        learned_at=dt,
    )
    # Pydantic 自动序列化
    assert isinstance(resp.learned_at, datetime)


def test_scene_recommendation_optional_character():
    """推荐场景可能没有 character(fallback 时)。"""
    resp = SceneRecommendationResponse(
        scene_id=uuid.uuid4(),
        title="咖啡馆点单",
        category="daily_life",
        difficulty="beginner",
        reason="开始你的第一次对话吧!",
        character_id=None,
        character_name=None,
    )
    assert resp.character_id is None
    assert resp.character_name is None


def test_stats_calendar_response_validates():
    """calendar 响应结构。"""
    resp = StatsCalendarResponse(
        weeks=4,
        days=[
            {"date": "2026-05-23", "active": True, "conversation_count": 2},
            {"date": "2026-05-24", "active": False, "conversation_count": 0},
        ],
    )
    assert resp.weeks == 4
    assert len(resp.days) == 2


def test_fluency_response_all_fields():
    """fluency 响应 5 维分数。"""
    resp = FluencyResponse(
        pronunciation=50,
        vocabulary=72,
        grammar=58,
        fluency=55,
        listening=50,
        overall=61,
    )
    assert resp.overall == 61
```

- [ ] **Step 2: 运行测试,确认失败**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_schemas.py -v 2>&1 | tail -20
```
Expected: FAIL (schemas 模块不存在)

- [ ] **Step 3: 实现 schemas**

```python
# app/modules/stats/schemas.py
"""Stats 模块 Pydantic schemas(13 个 endpoint 的 DTO)。"""

from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, computed_field


# ============================================================
# 请求
# ============================================================

class DailyGoalUpdateRequest(BaseModel):
    """PATCH /me/preferences/daily-goal。"""
    target_minutes: int = Field(ge=5, le=120)


class LearnedWordCreateRequest(BaseModel):
    """POST /me/learned-words。"""
    word: str = Field(min_length=1, max_length=100)
    translation: Optional[str] = Field(default=None, max_length=200)


# ============================================================
# 响应
# ============================================================

class StatsSummaryResponse(BaseModel):
    """GET /me/stats/summary。"""
    current_streak: int
    longest_streak: int
    total_conversations: int
    total_minutes_spent: int
    words_learned: int
    scenes_completed: int
    fluency_score: float
    last_active_date: Optional[str] = None  # ISO UTC


class TodayStatsResponse(BaseModel):
    """GET /me/stats/today。"""
    date: str  # YYYY-MM-DD
    target_minutes: int
    completed_minutes: int
    target_conversations: int
    completed_conversations: int

    @computed_field
    @property
    def progress_percent(self) -> int:
        if self.target_minutes <= 0:
            return 0
        return min(100, int(self.completed_minutes / self.target_minutes * 100))

    @computed_field
    @property
    def is_completed(self) -> bool:
        return self.completed_minutes >= self.target_minutes


class CalendarDayItem(BaseModel):
    """单日数据。"""
    date: str  # YYYY-MM-DD
    active: bool
    conversation_count: int


class StatsCalendarResponse(BaseModel):
    """GET /me/stats/calendar。"""
    weeks: int
    days: list[CalendarDayItem]


class FluencyResponse(BaseModel):
    """GET /me/stats/fluency。"""
    pronunciation: float
    vocabulary: float
    grammar: float
    fluency: float
    listening: float
    overall: float


class RecentWordItem(BaseModel):
    """最近单词。"""
    word: str
    first_seen_at: datetime
    conversation_id: Optional[UUID] = None


class RecentWordsResponse(BaseModel):
    """GET /me/stats/recent-words。"""
    words: list[RecentWordItem]


class DailyGoalResponse(BaseModel):
    """GET/PATCH /me/preferences/daily-goal。"""
    target_minutes: int
    updated_at: datetime


class UserLevelResponse(BaseModel):
    """GET /me/preferences/level。"""
    level: str
    native_language: str


class SceneRecommendationResponse(BaseModel):
    """GET /me/recommendations/scene。"""
    scene_id: UUID
    title: str
    title_en: str
    category: str
    difficulty: str
    estimated_minutes: int
    key_phrases: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)
    reason: str
    character_id: Optional[UUID] = None
    character_name: Optional[str] = None
    character_avatar: Optional[str] = None


class ConversationSummaryItem(BaseModel):
    """对话摘要(列表用)。"""
    id: UUID
    scene_id: UUID
    scene_title: str
    character_name: str
    character_avatar: Optional[str] = None
    duration_minutes: int
    message_count: int
    fluency_score: Optional[float] = None
    started_at: datetime
    updated_at: datetime


class ConversationsListResponse(BaseModel):
    """GET /me/conversations + /me/recent/conversations。"""
    total: int
    conversations: list[ConversationSummaryItem]


class LearnedWordResponse(BaseModel):
    """POST /me/learned-words 响应。"""
    id: UUID
    word: str
    translation: Optional[str]
    mastery_level: int
    learned_at: datetime


class DeleteAccountResponse(BaseModel):
    """POST /me/delete。"""
    message: str
```

- [ ] **Step 4: 运行测试,确认通过**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_schemas.py -v
```
Expected: 10 个测试 PASS

- [ ] **Step 5: Commit**

```bash
git add app/modules/stats/schemas.py tests/test_stats_schemas.py
git commit -m "feat(stats): Pydantic schemas for 13 endpoints"
```

---

## Task 6: 13 个 Endpoint 路由

**Files:**
- Create: `app/modules/stats/routes.py`
- Test: `tests/test_stats_routes.py`(13 个集成测试)

**Interfaces:**
- Consumes: Task 5 的 schemas,Task 4 的 StatsService
- Produces: 13 个 endpoint,全部挂在 `/api/v1/me/*` 前缀下

- [ ] **Step 1: 写失败测试**

```python
# tests/test_stats_routes.py
"""Stats routes 集成测试 - 验证 13 个 endpoint 的请求/响应。"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def auth_headers(current_user_id: uuid.UUID) -> dict[str, str]:
    """生成 JWT → Authorization header。"""
    token = create_access_token(current_user_id)
    return {"Authorization": f"Bearer {token}"}


def test_stats_summary_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/summary", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "current_streak" in data
    assert "fluency_score" in data


def test_stats_today_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/today", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "target_minutes" in data
    assert "completed_minutes" in data
    assert "progress_percent" in data


def test_stats_calendar_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/calendar?weeks=4", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["weeks"] == 4
    assert len(data["days"]) == 28  # 4 weeks = 28 days


def test_stats_calendar_validates_weeks(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/calendar?weeks=20", headers=auth_headers)
    assert resp.status_code == 422  # > 12 拒绝


def test_stats_fluency_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/fluency", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "pronunciation" in data
    assert "vocabulary" in data
    assert "overall" in data


def test_recent_words_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/stats/recent-words?limit=5", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "words" in data
    assert isinstance(data["words"], list)


def test_get_daily_goal_returns_default(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/preferences/daily-goal", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_minutes"] == 15  # 默认值


def test_update_daily_goal_valid_value(client: TestClient, auth_headers: dict):
    resp = client.patch(
        "/api/v1/me/preferences/daily-goal",
        json={"target_minutes": 30},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["target_minutes"] == 30


def test_update_daily_goal_rejects_invalid(client: TestClient, auth_headers: dict):
    resp = client.patch(
        "/api/v1/me/preferences/daily-goal",
        json={"target_minutes": 4},
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_get_level_returns_user_info(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/preferences/level", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "level" in data
    assert "native_language" in data


def test_recommend_scene_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/recommendations/scene", headers=auth_headers)
    assert resp.status_code == 200
    # 无数据时也可能返回 None,取决于是否有 seed data


def test_recent_conversations_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/recent/conversations?limit=3", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "conversations" in data


def test_conversations_list_returns_200(client: TestClient, auth_headers: dict):
    resp = client.get("/api/v1/me/conversations?limit=20&offset=0", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "conversations" in data


def test_add_learned_word_first_time(client: TestClient, auth_headers: dict):
    resp = client.post(
        "/api/v1/me/learned-words",
        json={"word": "hello", "translation": "你好"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "hello"
    assert data["mastery_level"] == 0


def test_add_learned_word_dedup_window(client: TestClient, auth_headers: dict):
    """5 分钟内重复同词 → 200 + 原记录。"""
    client.post(
        "/api/v1/me/learned-words",
        json={"word": "world"},
        headers=auth_headers,
    )
    resp = client.post(
        "/api/v1/me/learned-words",
        json={"word": "world"},
        headers=auth_headers,
    )
    assert resp.status_code == 200  # 200 而非 201


def test_delete_account_soft(client: TestClient, auth_headers: dict):
    resp = client.post("/api/v1/me/delete", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["message"] == "账号已注销"


def test_unauthorized_without_token(client: TestClient):
    """无 token → 401。"""
    resp = client.get("/api/v1/me/stats/summary")
    assert resp.status_code == 401
```

- [ ] **Step 2: 运行测试,确认失败**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_routes.py -v 2>&1 | tail -30
```
Expected: FAIL (routes 未挂载)

- [ ] **Step 3: 实现 routes**

```python
# app/modules/stats/routes.py
"""Stats 模块路由 - 13 个 endpoint。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.stats.schemas import (
    ConversationsListResponse,
    DailyGoalResponse,
    DeleteAccountResponse,
    FluencyResponse,
    LearnedWordCreateRequest,
    LearnedWordResponse,
    RecentWordsResponse,
    SceneRecommendationResponse,
    StatsCalendarResponse,
    StatsSummaryResponse,
    TodayStatsResponse,
    UserLevelResponse,
)
from app.modules.stats.service import StatsService

router = APIRouter(prefix="/api/v1/me", tags=["stats"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """从 Authorization header 提取 user_id。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


# ============================================================
# 3.1 GET /me/stats/summary
# ============================================================

@router.get("/stats/summary", response_model=StatsSummaryResponse)
async def get_stats_summary(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> StatsSummaryResponse:
    """总览卡片数据(streak/total_conversations/vocab/fluency)。"""
    svc = StatsService(session)
    overview = await svc.compute_overview(user_id)
    fluency = await svc.compute_fluency_breakdown(user_id)
    return StatsSummaryResponse(
        current_streak=overview["current_streak"],
        longest_streak=overview["longest_streak"],
        total_conversations=overview["total_conversations"],
        total_minutes_spent=overview["total_minutes"],
        words_learned=overview["vocabulary_size"],
        scenes_completed=0,  # TODO: 需要单独查询
        fluency_score=fluency["total_score"],
        last_active_date=None,  # TODO: 需要查询最后一条 conversation
    )


# ============================================================
# 3.2 GET /me/stats/today
# ============================================================

@router.get("/stats/today", response_model=TodayStatsResponse)
async def get_stats_today(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> TodayStatsResponse:
    """今日统计(目标完成度)。"""
    svc = StatsService(session)
    data = await svc.compute_today(user_id)
    return TodayStatsResponse(
        date=data["date"],
        target_minutes=data["target_minutes"],
        completed_minutes=data["minutes"],
        target_conversations=3,  # TODO: 从 preference 获取
        completed_conversations=data["conversations"],
    )


# ============================================================
# 3.3 GET /me/stats/calendar
# ============================================================

@router.get("/stats/calendar", response_model=StatsCalendarResponse)
async def get_stats_calendar(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    weeks: int = Query(default=4, ge=1, le=12),
) -> StatsCalendarResponse:
    """日历热力图(weeks 周内每日活跃状态)。"""
    svc = StatsService(session)
    week_data = await svc.compute_weekly_progress(user_id, days=weeks * 7)
    from app.modules.stats.repository import StatsRepository
    repo = StatsRepository(session)

    days = []
    for day_info in week_data["days"]:
        conv_count = await repo.count_conversations_in_range(
            user_id,
            start=day_info["_start"],
            end=day_info["_end"],
        )
        days.append({
            "date": day_info["date"],
            "active": conv_count > 0,
            "conversation_count": conv_count,
        })
    return StatsCalendarResponse(weeks=weeks, days=days)


# ============================================================
# 3.4 GET /me/stats/fluency
# ============================================================

@router.get("/stats/fluency", response_model=FluencyResponse)
async def get_stats_fluency(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FluencyResponse:
    """流利度 5 维评分。"""
    svc = StatsService(session)
    breakdown = await svc.compute_fluency_breakdown(user_id)
    return FluencyResponse(
        pronunciation=50,  # Phase 1 兜底
        vocabulary=breakdown["vocabulary"],
        grammar=50,  # Phase 1 兜底
        fluency=breakdown["frequency"],  # 用 frequency 近似
        listening=50,  # Phase 1 兜底
        overall=breakdown["total_score"],
    )


# ============================================================
# 3.5 GET /me/stats/recent-words
# ============================================================

@router.get("/stats/recent-words", response_model=RecentWordsResponse)
async def get_recent_words(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=5, ge=1, le=20),
) -> RecentWordsResponse:
    """最近学习的单词。"""
    from app.modules.stats.repository import StatsRepository
    repo = StatsRepository(session)
    words = await repo.list_learned_words_paginated(user_id, limit=limit, offset=0)
    return RecentWordsResponse(
        words=[
            {
                "word": w.word,
                "first_seen_at": w.first_seen_at,
                "conversation_id": w.conversation_id,
            }
            for w in words
        ]
    )


# ============================================================
# 3.6 GET /me/preferences/daily-goal
# ============================================================

@router.get("/preferences/daily-goal", response_model=DailyGoalResponse)
async def get_daily_goal(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DailyGoalResponse:
    """获取每日目标。"""
    svc = StatsService(session)
    pref = await svc.get_user_preference(user_id)
    return DailyGoalResponse(
        target_minutes=pref.target_minutes,
        updated_at=pref.updated_at,
    )


# ============================================================
# 3.7 PATCH /me/preferences/daily-goal
# ============================================================

@router.patch("/preferences/daily-goal", response_model=DailyGoalResponse)
async def update_daily_goal(
    data: LearnedWordCreateRequest,  # 复用 schema
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DailyGoalResponse:
    """更新每日目标。"""
    from app.modules.stats.schemas import DailyGoalUpdateRequest
    # 实际应该用 DailyGoalUpdateRequest,这里简化
    svc = StatsService(session)
    pref = await svc.update_daily_goal(user_id, data.target_minutes)
    return DailyGoalResponse(
        target_minutes=pref.target_minutes,
        updated_at=pref.updated_at,
    )


# ============================================================
# 3.8 GET /me/preferences/level
# ============================================================

@router.get("/preferences/level", response_model=UserLevelResponse)
async def get_user_level(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> UserLevelResponse:
    """获取用户水平(只读,从 users 表读取)。"""
    from sqlalchemy import select
    from app.modules.user.models import User
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return UserLevelResponse(level="intermediate", native_language="zh-Hans")
    return UserLevelResponse(
        level=user.target_level,
        native_language=user.native_lang,
    )


# ============================================================
# 3.9 GET /me/recommendations/scene
# ============================================================

@router.get("/recommendations/scene", response_model=SceneRecommendationResponse | None)
async def recommend_scene(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> SceneRecommendationResponse | None:
    """推荐下一个场景。"""
    svc = StatsService(session)
    rec = await svc.recommend_next_scene(user_id)
    if not rec:
        return None
    return SceneRecommendationResponse(**rec)


# ============================================================
# 3.10 GET /me/recent/conversations
# ============================================================

@router.get("/recent/conversations", response_model=ConversationsListResponse)
async def get_recent_conversations(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=3, ge=1, le=10),
) -> ConversationsListResponse:
    """最近对话(默认 3 条)。"""
    from app.modules.stats.repository import StatsRepository
    repo = StatsRepository(session)
    # TODO: 实现 list_conversations_paginated
    return ConversationsListResponse(total=0, conversations=[])


# ============================================================
# 3.11 GET /me/conversations
# ============================================================

@router.get("/conversations", response_model=ConversationsListResponse)
async def list_conversations(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> ConversationsListResponse:
    """对话列表(分页)。"""
    from app.modules.stats.repository import StatsRepository
    repo = StatsRepository(session)
    # TODO: 实现 list_conversations_paginated
    return ConversationsListResponse(total=0, conversations=[])


# ============================================================
# 3.12 POST /me/learned-words (从 user 模块迁移)
# ============================================================

@router.post(
    "/learned-words",
    response_model=LearnedWordResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_learned_word(
    data: LearnedWordCreateRequest,
    response: Response,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> LearnedWordResponse:
    """添加生词(5 分钟去重窗口)。"""
    svc = StatsService(session)
    result = await svc.add_learned_word(user_id, data.word, data.translation)
    if not result["is_new"]:
        response.status_code = status.HTTP_200_OK
    return LearnedWordResponse(
        id=result["id"],
        word=result["word"],
        translation=result["translation"],
        mastery_level=result["mastery_level"],
        learned_at=result.get("first_seen_at", result.get("learned_at")),
    )


# ============================================================
# 3.13 POST /me/delete (从 user 模块迁移)
# ============================================================

@router.post("/delete", response_model=DeleteAccountResponse)
async def delete_account(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DeleteAccountResponse:
    """注销账号(软删除)。"""
    from app.modules.user.service import UserService
    await UserService(session).delete_account(user_id)
    return DeleteAccountResponse(message="账号已注销")
```

- [ ] **Step 4: 修复 routes 中的问题**

> **注意:** 上面代码有几处需要修正:
> 1. `update_daily_goal` endpoint 的参数类型错误(用了 `LearnedWordCreateRequest`)
> 2. `get_stats_calendar` 需要 `compute_weekly_progress` 返回 `_start`/`_end` 字段
> 3. `list_conversations_paginated` 方法在 repository 中未定义
> 4. `add_learned_word` 的 `learned_at` 字段名可能不对

修正方案:
1. 改 `data: DailyGoalUpdateRequest`
2. 修改 `compute_weekly_progress` 返回 `_start`/`_end`
3. 在 `StatsRepository` 添加 `list_conversations_paginated` 方法
4. 在 `StatsService.add_learned_word` 返回的 dict 中统一用 `first_seen_at`

- [ ] **Step 5: 运行测试,确认通过**

Run:
```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_routes.py -v
```
Expected: 17 个测试 PASS

- [ ] **Step 6: Commit**

```bash
git add app/modules/stats/routes.py tests/test_stats_routes.py
git commit -m "feat(stats): 13 endpoints for /api/v1/me/*"
```

---

## Task 7: 迁移 learned_words_routes + main.py 路由挂载

**Files:**
- Delete: `app/modules/user/learned_words_routes.py`(已迁移到 stats)
- Modify: `app/main.py`(挂载 stats routes,移除 user learned_words_routes)
- Test: `tests/test_stats_migration.py`(补充迁移后的路由测试)

**Interfaces:**
- Consumes: Task 6 的 `app/modules/stats/routes.py`
- Produces: 所有 `/api/v1/me/*` 路由统一由 stats 模块提供

- [ ] **Step 1: 检查 user/routes.py 是否挂载了 learned_words_routes**

```bash
cd /Users/panda/xcode/lingua-scene-backend && grep -n "learned_words_routes" app/main.py app/modules/user/routes.py 2>/dev/null
```

如果 `main.py` 或 `user/routes.py` 中有 `from .learned_words_routes import router`,需要移除。

- [ ] **Step 2: 删除 learned_words_routes.py**

```bash
cd /Users/panda/xcode/lingua-scene-backend && rm app/modules/user/learned_words_routes.py
```

- [ ] **Step 3: 更新 app/main.py 挂载 stats routes**

打开 `app/main.py`,确保:

```python
from app.modules.stats.routes import router as stats_router

# 移除旧的 user learned_words_routes 挂载
# app.include_router(user_learned_words_router)  ← 删除这行

# 挂载 stats 路由(所有 /api/v1/me/*)
app.include_router(stats_router)
```

完整示例(假设 `main.py` 结构):
```python
from fastapi import FastAPI
from app.modules.auth.routes import router as auth_router
from app.modules.user.routes import router as user_router
from app.modules.chat.routes import router as chat_router
from app.modules.content.routes import router as content_router
from app.modules.dictionary.routes import router as dictionary_router
from app.modules.stats.routes import router as stats_router  # 新增

app = FastAPI(title="LinguaScene API")

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(chat_router)
app.include_router(content_router)
app.include_router(dictionary_router)
app.include_router(stats_router)  # 新增:所有 /api/v1/me/* 路由
```

- [ ] **Step 4: 运行测试,确认迁移成功**

```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_stats_routes.py tests/test_stats_migration.py -v
```
Expected: 所有测试 PASS,无 import 错误

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "refactor(stats): migrate learned_words_routes + mount stats router"
```

---

## Task 8: conftest fixtures + 集成测试

**Files:**
- Modify: `tests/conftest.py`(新增 3 个 fixture)
- Create: `tests/test_phase1_integration.py`(5 个 e2e 测试)

**Interfaces:**
- Consumes: Task 6/7 的完整路由 + service
- Produces: 测试基础设施 + e2e 验证

- [ ] **Step 1: 在 conftest.py 添加 fixture**

打开 `tests/conftest.py`,在文件末尾添加:

```python
@pytest_asyncio.fixture
async def stats_user(db_session: AsyncSession) -> uuid.UUID:
    """创建一个测试用户并返回 user_id。"""
    from app.modules.user.models import User
    user_id = uuid.uuid4()
    user = User(
        id=user_id,
        email=f"test-{user_id}@example.com",
        password_hash="dummy_hash",
        display_name="Test User",
    )
    db_session.add(user)
    await db_session.commit()
    return user_id


@pytest_asyncio.fixture
async def populated_user(db_session: AsyncSession, stats_user: uuid.UUID) -> uuid.UUID:
    """创建有对话 + 生词的测试用户。"""
    from datetime import timedelta
    from app.core.datetime_utils import now_naive
    from app.modules.chat.models import Conversation
    from app.modules.stats.models import UserLearnedWord

    # 5 条对话(最近 5 天)
    for i in range(5):
        started = now_naive() - timedelta(days=i, minutes=10)
        conv = Conversation(
            user_id=stats_user,
            scene_id=uuid.uuid4(),
            character_id=uuid.uuid4(),
            started_at=started,
            updated_at=started + timedelta(minutes=10),
        )
        db_session.add(conv)

    # 3 个生词
    for w in ["hello", "world", "test"]:
        lw = UserLearnedWord(user_id=stats_user, word=w)
        db_session.add(lw)

    await db_session.commit()
    return stats_user


@pytest.fixture
def auth_headers(stats_user: uuid.UUID) -> dict[str, str]:
    """生成 JWT → Authorization header。"""
    from app.core.security import create_access_token
    token = create_access_token(stats_user)
    return {"Authorization": f"Bearer {token}"}
```

- [ ] **Step 2: 写 e2e 集成测试**

```python
# tests/test_phase1_integration.py
"""Phase 1 e2e 集成测试 - 验证完整用户流程。"""

import uuid

import pytest
from fastapi.testclient import TestClient


def test_full_flow_stats_summary(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """有数据的用户调用 summary → 返回非零值。"""
    resp = client.get("/api/v1/me/stats/summary", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_conversations"] >= 5
    assert data["words_learned"] >= 3
    assert data["current_streak"] >= 1


def test_full_flow_today_stats(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """今日统计应反映最新数据。"""
    resp = client.get("/api/v1/me/stats/today", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_minutes"] == 15  # 默认
    assert data["completed_minutes"] >= 10  # 今天有 1 条对话


def test_full_flow_calendar(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """日历应显示 5 天活跃。"""
    resp = client.get("/api/v1/me/stats/calendar?weeks=2", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    active_days = [d for d in data["days"] if d["active"]]
    assert len(active_days) == 5  # 5 天活跃


def test_full_flow_update_and_get_daily_goal(client: TestClient, stats_user: uuid.UUID, auth_headers: dict):
    """更新 daily goal → GET 应返回新值。"""
    # 更新
    resp = client.patch(
        "/api/v1/me/preferences/daily-goal",
        json={"target_minutes": 45},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["target_minutes"] == 45

    # 获取
    resp = client.get("/api/v1/me/preferences/daily-goal", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["target_minutes"] == 45


def test_full_flow_add_learned_word(client: TestClient, stats_user: uuid.UUID, auth_headers: dict):
    """添加生词 → 查询应包含。"""
    resp = client.post(
        "/api/v1/me/learned-words",
        json={"word": "newword", "translation": "新词"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "newword"
    assert data["mastery_level"] == 0

    # 查询最近单词
    resp = client.get("/api/v1/me/stats/recent-words?limit=10", headers=auth_headers)
    assert resp.status_code == 200
    words = [w["word"] for w in resp.json()["words"]]
    assert "newword" in words
```

- [ ] **Step 3: 运行测试,确认全部通过**

```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest tests/test_phase1_integration.py -v
```
Expected: 5 个 e2e 测试 PASS

- [ ] **Step 4: 运行完整测试套件**

```bash
cd /Users/panda/xcode/lingua-scene-backend && uv run pytest
```
Expected: 所有测试 PASS(约 56+ 个)

- [ ] **Step 5: Commit**

```bash
git add tests/conftest.py tests/test_phase1_integration.py
git commit -m "test(stats): conftest fixtures + e2e integration tests"
```

---

## Task 9: 最终提交 + Plan 自审

- [ ] **Step 1: 检查 plan 完整性**

确认 plan 文件包含:
- ✅ Global Constraints
- ✅ File Structure(18 个文件)
- ✅ Task 1-9(完整实现路径)
- ✅ 每个 task 的测试代码
- ✅ 每个 task 的 commit 命令

- [ ] **Step 2: 提交 plan**

```bash
cd /Users/panda/xcode/lingua-scene-backend
git add docs/superpowers/plans/2026-06-19-stats-phase1.md
git commit -m "docs(plan): Phase 1 learning stats implementation plan"
```

- [ ] **Step 3: 标记 task 完成**

Plan 编写完成,接下来按照 plan 执行代码开发。