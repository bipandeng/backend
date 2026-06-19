"""账户功能业务逻辑层（Phase 3）。"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.modules.account.level import calculate_level
from app.modules.account.models import (
    UserFavoriteCharacter,
    UserFavoriteScene,
    UserSceneDownload,
)
from app.modules.account.qr import make_qr_png_base64
from app.modules.account.repository import (
    AccountDeletionRepository,
    UserFavoriteCharacterRepository,
    UserFavoriteSceneRepository,
    UserSceneDownloadRepository,
    count_user_conversations,
    count_user_scenes_completed,
    get_user_total_minutes,
)
from app.modules.account.schemas import (
    DownloadResponse,
    FavoriteCharacterListResponse,
    FavoriteSceneListResponse,
    FavoriteToggleResponse,
    FavoritedCharacterResponse,
    FavoritedSceneResponse,
    LevelResponse,
    QrCodeResponse,
    ReminderSettings,
    ReminderSettingsUpdate,
)
from app.modules.content.repository import ContentRepository
from app.modules.user.models import User
from app.modules.user_content.repository import (
    UserCharacterRepository,
    UserSceneRepository,
)


class QRCodeService:
    """二维码服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def generate_qrcode(self, user: User) -> QrCodeResponse:
        """生成用户二维码。"""
        content = f"linguascene://user/{user.id}"
        qr_code_base64 = make_qr_png_base64(content)

        return QrCodeResponse(
            qr_code_base64=qr_code_base64,
            content=content,
            user_id=user.id,
            display_name=user.display_name,
        )


class LevelService:
    """等级服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_level(self, user_id: UUID) -> LevelResponse:
        """获取用户等级（实时计算）。"""
        conversations = await count_user_conversations(self.session, user_id)
        scenes_completed = await count_user_scenes_completed(self.session, user_id)
        total_minutes = await get_user_total_minutes(self.session, user_id)

        return calculate_level(
            conversations=conversations,
            scenes_completed=scenes_completed,
            total_minutes=total_minutes,
        )


class ReminderService:
    """提醒设置服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_reminder_settings(self, user: User) -> ReminderSettings:
        """获取用户提醒设置。"""
        settings = user.reminder_settings
        if settings is None:
            return ReminderSettings()
        return ReminderSettings(**settings)

    async def update_reminder_settings(
        self, user: User, update: ReminderSettingsUpdate
    ) -> ReminderSettings:
        """更新用户提醒设置。"""
        current = user.reminder_settings or {}
        update_data = update.model_dump(exclude_unset=True)
        current.update(update_data)
        user.reminder_settings = current
        await self.session.commit()
        await self.session.refresh(user)
        return ReminderSettings(**current)


class FavoriteService:
    """收藏服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.char_repo = UserFavoriteCharacterRepository(session)
        self.scene_repo = UserFavoriteSceneRepository(session)
        self.content_repo = ContentRepository(session)
        self.user_char_repo = UserCharacterRepository(session)
        self.user_scene_repo = UserSceneRepository(session)

    async def list_favorite_characters(self, user_id: UUID) -> FavoriteCharacterListResponse:
        """列出用户收藏的角色（含系统角色 + 自建角色）。"""
        favorites = await self.char_repo.list_for_user(user_id)
        if not favorites:
            return FavoriteCharacterListResponse(characters=[], total=0)

        # 收集所有收藏的 character_id
        fav_map = {fav.character_id: fav for fav in favorites}
        character_ids = list(fav_map.keys())

        # 查询系统角色
        system_chars = []
        for char_id in character_ids:
            char = await self.content_repo.get_character(char_id)
            if char:
                system_chars.append((char, False, None))

        # 查询自建角色（仅 owner 可见）
        user_chars = []
        for char_id in character_ids:
            user_char = await self.user_char_repo.get(char_id, user_id)
            if user_char:
                user_chars.append((user_char, True, {"id": str(user_id), "display_name": "我"}))

        # 合并并按 favorited_at 排序
        all_chars = []
        for char, is_user_created, created_by in system_chars + user_chars:
            fav = fav_map.get(char.id)
            if fav:
                all_chars.append(
                    FavoritedCharacterResponse(
                        id=char.id,
                        name=char.name,
                        subtitle=char.subtitle,
                        origin=char.origin,
                        accent=char.accent,
                        difficulty=char.difficulty,
                        traits=char.traits if hasattr(char, "traits") else char.traits_json,
                        topics=char.topics if hasattr(char, "topics") else char.topics_json,
                        bio=char.bio,
                        bio_translations=getattr(char, "bio_translations", {}),
                        greeting=char.greeting,
                        greeting_translations=getattr(char, "greeting_translations", {}),
                        avatar_emoji=getattr(char, "avatar_emoji", None),
                        is_user_created=is_user_created,
                        created_by=created_by,
                        favorited_at=fav.favorited_at,
                    )
                )

        all_chars.sort(key=lambda x: x.favorited_at, reverse=True)
        return FavoriteCharacterListResponse(characters=all_chars, total=len(all_chars))

    async def toggle_favorite_character(
        self, user_id: UUID, character_id: UUID
    ) -> FavoriteToggleResponse:
        """切换角色收藏状态。"""
        existing = await self.char_repo.get(user_id, character_id)
        if existing:
            await self.char_repo.delete(user_id, character_id)
            return FavoriteToggleResponse(favorited=False)
        else:
            await self.char_repo.create(user_id, character_id)
            return FavoriteToggleResponse(favorited=True)

    async def list_favorite_scenes(self, user_id: UUID) -> FavoriteSceneListResponse:
        """列出用户收藏的场景（含系统场景 + 自建场景）。"""
        favorites = await self.scene_repo.list_for_user(user_id)
        if not favorites:
            return FavoriteSceneListResponse(scenes=[], total=0)

        fav_map = {fav.scene_id: fav for fav in favorites}
        scene_ids = list(fav_map.keys())

        # 查询系统场景
        system_scenes = []
        for scene_id in scene_ids:
            scene = await self.content_repo.get_scene(scene_id)
            if scene:
                system_scenes.append((scene, False, None))

        # 查询自建场景（仅 owner 可见）
        user_scenes = []
        for scene_id in scene_ids:
            user_scene = await self.user_scene_repo.get(scene_id, user_id)
            if user_scene:
                user_scenes.append((user_scene, True, {"id": str(user_id), "display_name": "我"}))

        all_scenes = []
        for scene, is_user_created, created_by in system_scenes + user_scenes:
            fav = fav_map.get(scene.id)
            if fav:
                all_scenes.append(
                    FavoritedSceneResponse(
                        id=scene.id,
                        title=scene.title,
                        title_en=scene.title_en,
                        category=scene.category,
                        difficulty=scene.difficulty,
                        summary=scene.summary,
                        summary_translations=getattr(scene, "summary_translations", {}),
                        objectives=scene.objectives
                        if hasattr(scene, "objectives")
                        else scene.objectives_json,
                        objectives_translations=getattr(scene, "objectives_translations", {}),
                        key_phrases=getattr(scene, "key_phrases", []),
                        key_phrases_translations=getattr(scene, "key_phrases_translations", {}),
                        recommended_char_id=scene.recommended_char_id,
                        available_char_ids=getattr(scene, "available_char_ids", []),
                        min_participants=scene.min_participants,
                        max_participants=scene.max_participants,
                        estimated_minutes=scene.estimated_minutes,
                        is_user_created=is_user_created,
                        created_by=created_by,
                        favorited_at=fav.favorited_at,
                    )
                )

        all_scenes.sort(key=lambda x: x.favorited_at, reverse=True)
        return FavoriteSceneListResponse(scenes=all_scenes, total=len(all_scenes))

    async def toggle_favorite_scene(self, user_id: UUID, scene_id: UUID) -> FavoriteToggleResponse:
        """切换场景收藏状态。"""
        existing = await self.scene_repo.get(user_id, scene_id)
        if existing:
            await self.scene_repo.delete(user_id, scene_id)
            return FavoriteToggleResponse(favorited=False)
        else:
            await self.scene_repo.create(user_id, scene_id)
            return FavoriteToggleResponse(favorited=True)


class DownloadService:
    """下载服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserSceneDownloadRepository(session)

    async def list_downloads(self, user_id: UUID) -> list[DownloadResponse]:
        """列出用户所有下载。"""
        downloads = await self.repo.list_for_user(user_id)
        return [
            DownloadResponse(
                scene_id=d.scene_id,
                downloaded_at=d.downloaded_at,
                size_kb=d.size_kb,
            )
            for d in downloads
        ]

    async def create_download(
        self, user_id: UUID, scene_id: UUID, size_kb: int
    ) -> DownloadResponse:
        """创建或更新下载记录。"""
        download = await self.repo.upsert(user_id, scene_id, size_kb)
        return DownloadResponse(
            scene_id=download.scene_id,
            downloaded_at=download.downloaded_at,
            size_kb=download.size_kb,
        )

    async def delete_download(self, user_id: UUID, scene_id: UUID) -> None:
        """删除下载记录。"""
        deleted = await self.repo.delete(user_id, scene_id)
        if not deleted:
            raise NotFoundError("下载记录不存在")


class AccountDeletionService:
    """账号注销服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AccountDeletionRepository(session)

    async def purge_and_soft_delete(self, user_id: UUID) -> None:
        """删除用户所有数据并软删除账号。"""
        from app.modules.user.service import UserService

        # 1. 删除 account 模块的表（收藏、下载）
        await self.repo.purge_user_data(user_id)

        # 2. 调用 UserService 的软删除（会删除其他关联数据）
        user_service = UserService(self.session)
        await user_service.delete_account(user_id)
