"""Alembic env:使用 SQLModel metadata。"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import settings
from sqlmodel import SQLModel

# 导入所有模型以确保 metadata 注册完整
from app.modules.user.models import User  # noqa: F401
from app.modules.content.models import Character, Scene  # noqa: F401
from app.modules.chat.models import Conversation, Message, ConversationParticipant  # noqa: F401
from app.modules.user_content.models import UserScene, UserCharacter  # noqa: F401
from app.modules.stats.models import UserPreference, UserLearnedWord  # noqa: F401
from app.modules.account.models import UserFavoriteCharacter, UserFavoriteScene, UserSceneDownload  # noqa: F401
from app.modules.social.models import FriendRequest, Friendship  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url.replace("+aiosqlite", ""))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
