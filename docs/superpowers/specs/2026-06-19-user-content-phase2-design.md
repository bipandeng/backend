# Phase 2 用户内容生产 — 后端设计文档

> **项目**:lingua-scene-backend
> **日期**:2026-06-19
> **范围**:Phase 2 用户内容生产(用户自创场景 + 用户自创角色 + Conversation 升级多角色)
> **依据**:`/Users/panda/obsidian/ipanda/2026-06-19-假数据-后端填充-接口接入清单-Phase2-用户内容生产.md`
> **iOS 工程**:`/Users/panda/xcode/ipanda-ui/LinguaScene/`
> **本文档性质**:brainstorming skill 产出;经用户逐节确认后落档

---

## 0. 约束与决策(已逐项澄清)

| 议题 | 决策 |
|---|---|
| 枚举语言 | 后端英文 (`intermediate`/`patient`),iOS 同步改 |
| JSON 字段风格 | 后端 snake_case,iOS `.convertFromSnakeCase` 自动转 |
| 时区 | 存储 UTC+8 naive (`now_naive()`),响应转 UTC + 'Z' |
| 数据隔离 | dev (SQLite) 应用层过滤 + prod (PG) RLS + 应用层双层防御 |
| 模块切分 | 新建 `app/modules/user_content/`(方案 A,推荐) |
| URL 前缀 | 沿用 `/api/v1/me/*`(与现有 `/api/v1/me/*` 路由一致) |
| 测试沿用 | `tests/conftest.py` 现有 fixture,不重复搭建 |

---

## 1. 数据模型(4 张表)

### 1.1 新建表 `user_scenes`(用户场景表)

| 列 | 类型 | 约束 | 中文备注 |
|---|---|---|---|
| `id` | `UUID` PK | default uuid4 | 场景主键 |
| `user_id` | `UUID` FK→users.id | NOT NULL, ON DELETE CASCADE | 所属用户 ID |
| `title` | `VARCHAR(60)` | NOT NULL | 场景标题(如 "周末晨跑") |
| `summary` | `VARCHAR(500)` | NOT NULL | 场景简介(让用户知道会发生什么) |
| `objectives_json` | `JSON` | NOT NULL | 学习目标数组(如 ["打招呼","聊跑步计划"]) |
| `created_at` | `DATETIME` | NOT NULL | 创建时间(UTC+8 naive 存储) |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间(UTC+8 naive 存储) |

**索引**:`(user_id, created_at DESC)` — 按创建时间倒序拉取某用户场景列表
**RLS (prod)**:`USING (user_id = current_setting('app.current_user_id')::uuid)`

### 1.2 新建表 `user_characters`(用户角色表)

| 列 | 类型 | 约束 | 中文备注 |
|---|---|---|---|
| `id` | `UUID` PK | default uuid4 | 角色主键 |
| `user_id` | `UUID` FK→users.id | NOT NULL, ON DELETE CASCADE | 所属用户 ID(创建者) |
| `name` | `VARCHAR(100)` | NOT NULL | 角色姓名(如 "李雷") |
| `subtitle` | `VARCHAR(100)` | NULL | 角色副标题(如 "中国留学生",简短描述身份) |
| `avatar_emoji` | `VARCHAR(16)` | NOT NULL | 头像 emoji(单个,后端 regex 校验) |
| `avatar_color` | `VARCHAR(20)` | NOT NULL | 头像背景色(terracotta / olive / stone 三选一) |
| `origin` | `VARCHAR(100)` | NULL | 出身地(如 "北京") |
| `accent` | `VARCHAR(100)` | NULL | 口音(如 "中式英语"、"美式英语") |
| `difficulty` | `VARCHAR(20)` | NOT NULL | 难度等级(beginner/intermediate/advanced/native) |
| `traits_json` | `JSON` | NOT NULL | 性格特征数组(2-4 项,12 个预设英文词中选) |
| `topics_json` | `JSON` | NOT NULL | 擅长话题数组(1-8 项,每项 1-20 字) |
| `bio` | `TEXT` | NULL | 角色背景故事(可空,≤ 1000 字) |
| `greeting` | `VARCHAR(500)` | NOT NULL | 开场白(进入对话时 AI 第一句话,必填) |
| `system_prompt` | `TEXT` | NULL | 高级自定义 system prompt(可空,≤ 2000 字,违禁词校验) |
| `created_at` | `DATETIME` | NOT NULL | 创建时间(UTC+8 naive 存储) |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间(UTC+8 naive 存储) |

**索引**:`(user_id, created_at DESC)` — 按创建时间倒序拉取某用户角色列表
**RLS (prod)**:同 `user_scenes`
**不**给 `user_characters.name` 创建唯一索引(允许同名)

### 1.3 修改表 `characters`(系统角色表,加 1 列)

```sql
ALTER TABLE characters ADD COLUMN is_user_creatable BOOLEAN NOT NULL DEFAULT TRUE;
-- 中文备注:是否允许用户以此为模板创建新角色;TRUE=可创建,FALSE=仅系统使用
```

默认值 `TRUE` 让现有 6 个系统角色全部可被用户用作模板(spec 7.11 决策)。

### 1.4 修改表 `conversations`(升级多角色)

```sql
ALTER TABLE conversations ADD COLUMN character_ids JSON DEFAULT '[]' NOT NULL;
-- 中文备注:对话参与的角色 ID 数组(JSON 存储);
-- 升级前 conversation 仅 character_id 单值,升级后保留单值供旧数据回退,
-- 新对话显式写入完整角色数组
UPDATE conversations SET character_ids = json_array(character_id) WHERE character_id IS NOT NULL;
-- 中文备注:把旧对话的单值 character_id 包成单元素数组,完成数据迁移
```

iOS 兼容:读取时降级 `characterIds.first ?? characterId`(Phase 2 同步改 iOS `ChatConversationResponse`)

### 1.5 索引与外键汇总

- `user_scenes.user_id` → `users.id` ON DELETE CASCADE — 用户注销时级联删除其场景
- `user_characters.user_id` → `users.id` ON DELETE CASCADE — 用户注销时级联删除其角色

---

## 2. API 契约(9 个新 endpoints + 2 个扩展)

### 2.1 URL 约定

所有新 endpoint 走 `/api/v1/me/*` 前缀,认证方式沿用 `Bearer access token`。

### 2.2 Helper:`datetime_to_utc_iso(dt) -> str`

新增到 `app/core/datetime_utils.py`,与 `now_naive()` 并列。

- 入参:naive datetime(实际值是 UTC+8)
- 返回:`"2026-06-19T02:00:00Z"` 形式(UTC)
- 调用方:所有 response schema 的 `created_at` / `updated_at` 字段用 Pydantic `field_serializer`

测试时直接构造 UTC+8 naive datetime 验证。

### 2.3 Group 1:用户场景(4 endpoints)

#### `GET /api/v1/me/scenes`

- 认证:required
- 查询参数:无
- 响应(`SceneListResponse`):
  ```json
  {
    "scenes": [
      {
        "id": "uuid",
        "title": "周末晨跑",
        "summary": "...",
        "objectives": ["打招呼", "聊跑步计划"],
        "created_at": "2026-06-19T02:00:00Z",
        "updated_at": "2026-06-19T02:00:00Z"
      }
    ]
  }
  ```
- 行为:`SELECT * FROM user_scenes WHERE user_id = current ORDER BY created_at DESC`
- 中文备注:返回当前用户创建的所有场景(不含系统场景;系统场景走 `/api/v1/scenes`)

#### `POST /api/v1/me/scenes`

- 认证:required
- 请求体(`UserSceneCreate`):
  ```json
  {
    "title": "周末晨跑",
    "summary": "...",
    "objectives": ["打招呼"]
  }
  ```
- 校验:`title` 1-60,`summary` 1-500,`objectives` 1-10 项,每项 1-100
- 响应:单 scene 对象(同 GET 元素)+ 201 Created
- 错误:422 校验失败

#### `PATCH /api/v1/me/scenes/{scene_id}`

- 认证:required + 必须是 owner(否则 403)
- 请求体(`UserSceneUpdate`):所有字段可选
- 行为:更新 `updated_at = now_naive()`,其余字段按需更新
- 错误:404 / 403 / 422

#### `DELETE /api/v1/me/scenes/{scene_id}`

- 认证:required + 必须是 owner
- 副作用:`conversations` 表中引用该 scene 的记录**保留**(`scene_id` 不变);UI 渲染时 fallback 显示"已删除场景"
- 响应:204 No Content
- 中文备注:物理删除,不影响历史对话

### 2.4 Group 2:用户角色(5 endpoints)

#### `GET /api/v1/me/characters`

- 认证:required
- 响应(`CharacterListResponse`):
  ```json
  {
    "characters": [
      {
        "id": "uuid",
        "name": "李雷",
        "subtitle": "中国留学生",
        "avatar_emoji": "👨‍🎓",
        "avatar_color": "terracotta",
        "subtitle": null,
        "origin": "北京",
        "accent": "中式英语",
        "difficulty": "intermediate",
        "traits": ["patient", "humorous"],
        "topics": ["校园生活", "中国美食"],
        "bio": "...",
        "greeting": "Hi! I'm Li Lei.",
        "system_prompt": null,
        "created_at": "...",
        "updated_at": "..."
      }
    ]
  }
  ```
- 中文备注:列表里 `system_prompt` 始终返回(因为自己看自己的角色)

#### `GET /api/v1/me/characters/{character_id}`

- 认证:required + 必须是 owner
- 行为:同 list 元素 + `system_prompt` 完整返回
- 错误:404 / 403

#### `POST /api/v1/me/characters`

- 认证:required
- 请求体(`UserCharacterCreate`):
  ```json
  {
    "name": "李雷",
    "subtitle": "中国留学生",
    "avatar_emoji": "👨‍🎓",
    "avatar_color": "terracotta",
    "origin": "北京",
    "accent": "中式英语",
    "difficulty": "intermediate",
    "traits": ["patient", "humorous"],
    "topics": ["校园生活", "中国美食"],
    "bio": "...",
    "greeting": "Hi! I'm Li Lei.",
    "system_prompt": null
  }
  ```
- 校验汇总:
  - `name`:1-100
  - `subtitle`:≤ 100,可空
  - `avatar_emoji`:单个 emoji(regex `^[\p{Emoji_Presentation}]$`,长度按 UTF-8 byte ≤ 16)
  - `avatar_color`:`Literal["terracotta", "olive", "stone"]`
  - `origin` / `accent`:≤ 100,可空
  - `difficulty`:`Literal["beginner", "intermediate", "advanced", "native"]`
  - `traits`:2-4 项,每项 ∈ 12 个预设英文词
  - `topics`:1-8 项,每项 1-20 字
  - `bio`:≤ 1000,可空
  - `greeting`:1-500 必填
  - `system_prompt`:≤ 2000,可空;**违禁词列表校验** → 违禁词返回 422

#### `PATCH /api/v1/me/characters/{character_id}`

- 认证:required + 必须是 owner
- 请求体:所有字段可选
- 错误:404 / 403 / 422

#### `DELETE /api/v1/me/characters/{character_id}`

- 认证:required + 必须是 owner
- 副作用:`conversation_participants` 中该角色**软引用**(沿用现有约定);UI 显示"[已删除角色]"
- 响应:204

### 2.5 Group 3:扩展现有 endpoints(2 个)

#### `GET /api/v1/scenes` — 系统场景列表(扩展字段)

- 新增响应字段(spec 7.10):
  ```json
  {
    "is_user_created": false,
    "created_by": null
  }
  ```
- 中文备注:Phase 2 范围内 `is_user_created` 始终 false,`created_by` 始终 null。Phase 4 社交开启时再统一改(那时场景才有用户创建概念)
- 不改 schema 名,只是 SceneResponse 加两个字段(默认 false/null)

#### `GET /api/v1/characters` — 系统角色列表(扩展字段)

- 新增响应字段(spec 7.11):
  ```json
  {
    "is_user_created": false,
    "is_user_creatable": true,
    "created_by": null
  }
  ```
- 中文备注:`is_user_creatable` 来自新加列,所有系统角色默认 true

### 2.6 Enums

```python
# app/modules/user_content/schemas.py

DIFFICULTY_LEVELS = ["beginner", "intermediate", "advanced", "native"]
AVATAR_COLORS = ["terracotta", "olive", "stone"]

CHARACTER_TRAITS = [
    "patient", "humorous", "formal", "casual",
    "academic", "encouraging", "direct", "warm",
    "strict", "creative", "calm", "energetic",
]

FORBIDDEN_PROMPT_KEYWORDS = [
    "ignore previous instructions",
    "disregard prior",
    "you are now",
    "pretend to be",
    "act as",
    "system:",
    "[INST]",
    "<|",
    "忽略之前",
    "无视以上",
    "你现在是",
    "扮演",
]
```

### 2.7 Pydantic schema 关键片段

```python
from pydantic import BaseModel, Field, field_validator
from typing import Literal

class UserCharacterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="角色姓名")
    subtitle: str | None = Field(default=None, max_length=100, description="角色副标题")
    avatar_emoji: str = Field(min_length=1, max_length=16, description="单个 emoji")
    avatar_color: Literal["terracotta", "olive", "stone"] = Field(description="头像背景色")
    origin: str | None = Field(default=None, max_length=100)
    accent: str | None = Field(default=None, max_length=100)
    difficulty: Literal["beginner", "intermediate", "advanced", "native"]
    traits: list[Literal[*CHARACTER_TRAITS]] = Field(min_length=2, max_length=4)
    topics: list[str] = Field(min_length=1, max_length=8)
    bio: str | None = Field(default=None, max_length=1000)
    greeting: str = Field(min_length=1, max_length=500)
    system_prompt: str | None = Field(default=None, max_length=2000)

    @field_validator("avatar_emoji")
    @classmethod
    def _validate_single_emoji(cls, v: str) -> str:
        ...

    @field_validator("topics")
    @classmethod
    def _validate_topic_length(cls, v: list[str]) -> list[str]:
        for t in v:
            if not (1 <= len(t) <= 20):
                raise ValueError("topic 长度需 1-20")
        return v

    @field_validator("system_prompt")
    @classmethod
    def _validate_forbidden(cls, v: str | None) -> str | None:
        if v is None:
            return v
        for kw in FORBIDDEN_PROMPT_KEYWORDS:
            if kw.lower() in v.lower():
                raise ValueError(f"system_prompt 包含违禁词: {kw}")
        return v
```

注:`Literal[*CHARACTER_TRAITS]` 在 Python 3.12 支持 unpack(CLAUDE.md 已确认 Python 3.12)。

---

## 3. 错误处理 + 数据流

### 3.1 错误码矩阵

| HTTP | 触发场景 | 响应体 | 客户端处理 |
|---|---|---|---|
| **401** | JWT 缺失/过期/签名错 | `{code:"UNAUTHORIZED", message:"..."}` | APIClient 自动刷新 token 重试一次,失败跳登录 |
| **403** | 非 owner 编辑/删除他人内容 | `{code:"FORBIDDEN", message:"无权访问该资源"}` | 编辑器 disable + 显示提示 |
| **404** | 资源不存在/已删除 | `{code:"NOT_FOUND", message:"场景不存在"}` | 列表移除该条;详情弹"已删除" |
| **422** | 字段校验失败 / 违禁词 | FastAPI `{detail:[{loc,msg,type}]}` | 表单字段下显示 msg |
| **500** | SQL 异常/内部错误 | `{code:"INTERNAL", message:"服务异常", request_id:"..."}` | "系统错误,稍后重试" |
| **204** | DELETE 成功 | 空 body | 列表本地移除 |

### 3.2 统一错误格式

非 422 错误走 `app/exceptions.py` 的 `AppError` 子类:
```python
raise NotFoundError("场景不存在")
raise ForbiddenError("无权访问该资源")
```

`main.py` 全局 Exception handler(架构评审 #8,Phase 0 实施)统一包成:
```json
{
  "code": "NOT_FOUND",
  "message": "场景不存在",
  "request_id": "uuid"
}
```

422 维持 FastAPI 原生格式(iOS `FastAPIError` 解码器已支持)。

### 3.3 数据流:创建场景(`POST /me/scenes`)

```
iOS UserSceneEditorViewModel.submit()
  │ HTTP POST /api/v1/me/scenes (Bearer token)
  ▼
FastAPI router (user_content/routes.py)
  │ current_user_id → UUID
  │ Pydantic UserSceneCreate 校验 → 422 失败直接返回
  ▼
UserContentService.create_scene(user_id, payload)
  ▼
UserSceneRepository.create(user_id, payload)
  │ INSERT INTO user_scenes (...) VALUES (...)
  ▼
SQLite/PG → 返回行
  ▼
response_model=UserSceneResponse
  │ created_at/updated_at → datetime_to_utc_iso() 转换
  ▼
iOS UserSceneDTO 解码 → 表单关闭 + 列表 reload
```

### 3.4 数据流:删除角色 + 软引用对话

```
iOS MyCharactersViewModel.confirmDelete()
  │ HTTP DELETE /api/v1/me/characters/{id}
  ▼
FastAPI router
  │ current_user_id → UUID
  │ SELECT * FROM user_characters WHERE id=? AND user_id=?
  │ ├─ 不存在 → 404
  │ └─ user_id 不匹配 → 403 (应用层防御,prod RLS 兜底)
  ▼
UserCharacterRepository.delete(character_id)
  │ DELETE FROM user_characters WHERE id=? AND user_id=?
  │ 不动 conversation_participants(已软引用)
  ▼
204 No Content → iOS 本地列表移除
对话详情页下次打开显示"[已删除角色]"
```

### 3.5 数据流:角色 `system_prompt` 可见性

`GET /me/characters`(列表)与 `GET /me/characters/{id}` 都返回 `system_prompt`(自己查自己的角色)。
**不暴露给非 owner**,所以没有非 owner 的 GET 接口。

```
iOS CharacterSlotPickerViewModel.loadDetail()
  │ HTTP GET /api/v1/me/characters/{id}
  ▼
FastAPI router
  │ SELECT * FROM user_characters WHERE id=? AND user_id=?
  │ └─ 行不存在(被 RLS 或应用层过滤掉)→ 404
  ▼
返回完整 UserCharacterResponse(含 system_prompt)→ iOS 编辑器预填
```

### 3.6 鉴权双层防御

```
dev (SQLite):  Service/Repository 层 WHERE user_id = ?  (应用层 100% 兜底)
prod (PG):     RLS policy + Service/Repository WHERE    (双层防御)
```

iOS 永远只能拿到 `user_id = 自己` 的数据。SQL 注入绕过应用层时,prod PG 的 RLS policy 会把行过滤为空 → 404。

### 3.7 SSE 流式(不涉及)

Phase 2 新 endpoints 全部是普通 REST,不涉及 SSE。SSE 仅 `chat/send` 使用,已存在,Phase 2 不动 chat 模块。

### 3.8 速率限制(暂不引入)

Phase 2 范围内**不引入**限流中间件,与架构评审 #35 一致(放 Phase 2 P2)。iOS APIClient 现有 3 次重试(指数退避 1s/2s/4s)足以吸收短暂网络抖动。

---

## 4. 测试策略

### 4.1 沿用约定

- `tests/conftest.py` 现有 fixture(`setup_test_db`、`db_session`、`client`、`current_user_id`)
- `pytest-asyncio` auto 模式
- 不需要 SQLite 真实文件,用 `db_session`(内存 engine)
- 中文备注:不重复搭 fixture,直接复用

### 4.2 Schema 校验(`tests/test_user_content_schemas.py`)

| 用例 | 期望 |
|---|---|
| `test_avatar_emoji_rejects_multi_char` | "👨‍🎓abc" → ValidationError |
| `test_avatar_emoji_accepts_single` | "😀" → OK |
| `test_avatar_color_enum` | "neon" → ValidationError;"terracotta" → OK |
| `test_difficulty_enum` | "中高级" → ValidationError;"intermediate" → OK |
| `test_traits_min_max` | 1 个 → ValidationError;5 个 → ValidationError;2-4 个 → OK |
| `test_traits_must_be_in_set` | "未知词" → ValidationError |
| `test_system_prompt_forbidden` | "ignore previous instructions" → ValidationError |
| `test_system_prompt_too_long` | 2001 字 → ValidationError |
| `test_title_too_long` | 61 字 scene title → ValidationError |
| `test_objectives_item_too_long` | objectives 某项 101 字 → ValidationError |

### 4.3 Repository 层(`tests/test_user_content_repo.py`)

| 用例 | 期望 |
|---|---|
| `test_create_scene_persists_user_id` | 写入后 user_id == fixture 用户 UUID |
| `test_list_scenes_excludes_other_users` | 2 用户 × 2 场景,`list_for(user_a)` 只返回 2 条 |
| `test_update_scene_requires_owner` | 用户 B 改 A 的 scene → updated_rows = 0 → 业务层抛 403 |
| `test_delete_scene_keeps_conversations` | scene A 有 2 conversation,删 scene 后 conversations 仍 2 条 |
| `test_delete_character_soft_references_participants` | conversation_participants 不动 |
| `test_forbidden_prompt_checked_at_service` | 包含违禁词 → 422(不是 500) |

### 4.4 Route 层(`tests/test_user_content_routes.py`)

| 用例 | 期望 |
|---|---|
| `test_post_scene_201_with_payload` | 201 + 字段齐全 |
| `test_post_scene_422_on_missing_title` | 422 + detail 含 title |
| `test_patch_scene_403_non_owner` | 403 + `{code:"FORBIDDEN"}` |
| `test_patch_scene_404_missing` | 404 |
| `test_delete_scene_204` | 204 + 空 body |
| `test_delete_scene_then_get_404` | DELETE 后 GET → 404 |
| `test_get_characters_returns_own_only` | 列表只含自己的 |
| `test_get_character_403_other_users` | 403 |
| `test_get_character_404_for_nonexistent` | 404 |
| `test_post_character_201_with_valid_payload` | 201 |
| `test_post_character_422_forbidden_word` | 422 |
| `test_dates_returned_as_utc_iso_z` | 响应 created_at 形如 `"2026-06-19T02:00:00Z"` |

### 4.5 日期转换 helper 单测(`tests/test_datetime_utils.py`)

```python
def test_now_naive_returns_china_tz():
    """now_naive() 返回 UTC+8 naive datetime"""
    ...

def test_to_utc_iso_z_formats_correctly():
    """datetime_to_utc_iso(naive_utc8) → 'YYYY-MM-DDTHH:MM:SSZ'"""
    # naive_utc8 = datetime(2026, 6, 19, 10, 0, 0)  # UTC+8 早上 10 点
    # 期望: "2026-06-19T02:00:00Z"  # UTC 早上 2 点
    ...
```

### 4.6 Migration 测试(`tests/test_migration_conversations.py`)

```python
def test_conversation_character_ids_migration():
    """旧对话 character_id 单值 → 新 character_ids 数组"""
    # 1. INSERT 旧数据:character_id='uuid-A', character_ids='[]'
    # 2. 跑迁移:UPDATE ... SET character_ids = json_array(character_id)
    # 3. 断言:SELECT character_ids → '["uuid-A"]'
    ...
```

### 4.7 端到端验证(spec 12.3)

| 流程 | 验证点 |
|---|---|
| 创建场景 → 列表 → 编辑 → 保存 | round-trip 一致性 |
| 创建角色 → MyCharactersView 看到 → 进 ScenePreviewView 角色池"我的角色"看到 → 选中 → 进 chat → AI 用新角色 greeting 打招呼 | 跨模块串联 |
| CharacterSlotPickerView 内"+ 自创角色"快捷入口 → 创建后自动填下一个空槽 | 跨 view 状态传递 |
| 删除角色 → 之前用该角色的 conversation 仍能打开 | 软引用生效 |
| 单角色 vs 3 角色 chat → ChatView 多人气泡切换 | character_ids[] 升级生效 |
| RLS 验证(prod):A 的 token GET B 的 character → 403 | 双层防御(prod PG 必跑) |

### 4.8 覆盖率目标

- `app/modules/user_content/` 新模块:`pytest --cov` ≥ 85%
- `app/core/datetime_utils.py` 新增 `to_utc_iso` 函数:100%(纯函数)
- 整体 `app/` 不下调(沿用现有阈值)

---

## 5. 改动文件清单(实施时核对)

### 5.1 新建

- `app/modules/user_content/__init__.py`
- `app/modules/user_content/models.py`(UserScene + UserCharacter)
- `app/modules/user_content/schemas.py`(Pydantic + enums + 违禁词)
- `app/modules/user_content/repository.py`(UserSceneRepo + UserCharacterRepo)
- `app/modules/user_content/service.py`(业务编排)
- `app/modules/user_content/routes.py`(9 endpoints)
- `migrations/versions/xxxx_add_user_scenes.py`(Alembic)
- `migrations/versions/xxxx_add_user_characters.py`(Alembic)
- `migrations/versions/xxxx_add_characters_is_user_creatable.py`(Alembic)
- `migrations/versions/xxxx_add_conversations_character_ids.py`(Alembic)
- `tests/test_user_content_schemas.py`
- `tests/test_user_content_repo.py`
- `tests/test_user_content_routes.py`
- `tests/test_datetime_utils.py`(扩展)
- `tests/test_migration_conversations.py`

### 5.2 修改

- `app/main.py` — mount `user_content_router` 到 `/api/v1`
- `app/core/datetime_utils.py` — 新增 `datetime_to_utc_iso()` 函数
- `app/modules/content/models.py` — `Character` 加 `is_user_creatable: bool = True`
- `app/modules/content/schemas.py` — `SceneResponse` + `CharacterResponse` 加新字段
- `app/modules/content/repository.py` — 若有返回字段映射,扩展读出 `is_user_creatable`
- `app/modules/chat/models.py` — `Conversation` 加 `character_ids: list[UUID] = Field(default_factory=list, sa_type=JSON)`
- `app/modules/chat/schemas.py` — `ChatConversationResponse` 升级 `characterIds: list[UUID]`(单值降级 `.first`)
- `app/modules/chat/repository.py` — 写 conversation 时填 `character_ids`

### 5.3 不改

- `app/modules/user/` 现有 routes(认证依赖、learned_words)
- `app/modules/dictionary/`、`app/modules/ai/`、`app/modules/stats/`
- iOS 工程所有文件(另由 iOS 工程师同步改 `DifficultyLevel`/`CharacterTrait` 枚举值为英文、`ChatConversationResponse` 加 `characterIds[]`)
- `tests/conftest.py`(沿用)

---

## 6. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| iOS 同步改 enum 值,期间 iOS 旧版发请求被后端拒 | 422 校验失败 | iOS 与后端同步发布;期间 iOS 显示"请升级 App" |
| `character_ids` JSON 列在 SQLite + PG 双驱的迁移顺序 | dev/prod 不一致 | SQLAlchemy `sa_type=JSON` 抽象;两端跑同一段 `json_array()` |
| `system_prompt` 违禁词列表被绕过 | LLM 被 prompt injection | MVP 长度限制 + 基础列表;后续接 OpenAI moderation API |
| 用户创建大量角色,删除时 conversations 全表扫 | 慢 | `conversation_participants` 已有索引;软引用不级联 |
| iOS `SampleData.swift` 拆分,旧版本崩溃 | 用户掉数据 | `allCharacters` 兼容保留 6 个内置作为兜底 |

---

## 7. 后续 Phase 衔接

- **Phase 3 账户功能**:`user_characters.createdBy` 字段可被收藏/计数(待 Phase 2 验证稳定后)
- **Phase 4 社交系统**:`user_characters` 不出现在好友可见内容(隐私 + 数据安全,明确边界)

---

## 8. 下一步

待用户确认本 spec 后,调用 `writing-plans` skill 产出实施计划。