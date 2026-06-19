# Phase 1 学习统计面板 — 后端设计文档

> **项目**:lingua-scene-backend
> **日期**:2026-06-19
> **范围**:Phase 1 学习统计面板(13 个 endpoint + 2 张表 + 实时聚合查询)
> **依据**:`/Users/panda/obsidian/ipanda/2026-06-19-假数据-后端填充-接口接入清单.md`
> **iOS 工程**:`/Users/panda/xcode/ipanda-ui/LinguaScene/`
> **本文档性质**:brainstorming skill 产出;经用户逐节确认后落档

---

## 0. 约束与决策(已逐项澄清)

| 议题 | 决策 |
|---|---|
| Stats 聚合策略 | 混合方案:DailyGoal 配置单独存 + Stats 数据实时聚合(无快照表) |
| DailyGoal 存储 | 独立 `user_preferences` 表(单行配置,user_id PK) |
| 模块切分 | 统一 `app/modules/stats/`(所有 `/me/*` 路由集中) |
| learned_words 表处理 | 重命名为 `user_learned_words` + 添加 `conversation_id` + UNIQUE(user_id, word) |
| 路由组织 | 所有 `/me/*` 合并到 stats 模块(包括 learned-words + delete account) |
| 枚举语言 | 后端英文 (`intermediate` / `patient` / `daily_life`),iOS 同步改 |
| JSON 字段风格 | 后端 snake_case,iOS `.convertFromSnakeCase` 自动转 |
| 时区 | 存储 UTC+8 naive (`now_naive()`),响应转 UTC + 'Z' |
| 数据隔离 | dev (SQLite) 应用层过滤 + prod (PG) RLS + 应用层双层防御 |
| URL 前缀 | 沿用 `/api/v1/me/*` |
| 测试沿用 | `tests/conftest.py` 现有 fixture,不重复搭建 |

---

## 1. 架构概览

### 1.1 模块结构

```
app/modules/stats/
├── __init__.py
├── models.py          # UserPreference + UserLearnedWord (新表)
├── schemas.py         # 所有响应 DTO
├── repository.py      # 聚合查询层(SQL)
├── service.py         # 业务逻辑层(算法 + 校验)
└── routes.py          # 所有 /me/* 路由

# 删除/重构:
- app/modules/user/learned_words_routes.py  # 整体迁移到 stats
- app/modules/stats/models.py (旧的 UserStats + DailyGoal) # 删除
```

### 1.2 路由清单(13 个 endpoint)

| 路由 | 方法 | 来源 | 用途 |
|---|---|---|---|
| `/me/stats/summary` | GET | 新增 | streak/单词/流利度等核心指标 |
| `/me/stats/today` | GET | 新增 | 今日目标完成度 |
| `/me/stats/calendar` | GET | 新增 | 学习日历热力图 |
| `/me/stats/fluency` | GET | 新增 | 流利度 5 维分析 |
| `/me/stats/recent-words` | GET | 新增 | 最近掌握单词 |
| `/me/preferences/daily-goal` | GET | 新增 | 读每日目标 |
| `/me/preferences/daily-goal` | PATCH | 新增 | 更新每日目标 |
| `/me/preferences/level` | GET | 新增 | 读难度等级(只读) |
| `/me/recommendations/scene` | GET | 新增 | 今日推荐场景 |
| `/me/recent/conversations` | GET | 新增 | 最近 3 条对话 |
| `/me/conversations` | GET | 新增 | 历史对话列表(分页) |
| `/me/learned-words` | POST | 迁移 | 生词本(从 user 模块迁过来) |
| `/me/delete` | POST | 迁移+改名 | 注销账号(原 `/me/post` 改名为 `/me/delete`) |

### 1.3 数据流

```
Client → Routes → Service → Repository → SQLModel → SQLite/PostgreSQL
                ↓
        异常处理:AppError → 统一 JSON 响应
```

---

## 2. 数据模型(2 张表 + 1 张重命名)

### 2.1 新建表 `user_preferences`(独立偏好表)

| 列 | 类型 | 约束 | 中文备注 |
|---|---|---|---|
| `user_id` | `UUID` PK + FK→users.id | ON DELETE CASCADE | 用户 ID(主键) |
| `target_minutes` | `INT` | default 15, range [5, 120] | 每日学习目标(分钟) |
| `updated_at` | `DATETIME` | NOT NULL | 最后更新时间(UTC+8 naive 存储) |

**索引**:只有主键,无需额外索引(每个用户只有 1 行)。

**不存 `level` + `native_language`**:这两个字段已有 `users.target_level` + `users.native_lang`,GET `/me/preferences/level` 直接读 `users` 表。

### 2.2 重建表 `user_learned_words`(原 `learned_words`)

| 列 | 类型 | 约束 | 中文备注 |
|---|---|---|---|
| `id` | `UUID` PK | default uuid4 | 主键 |
| `user_id` | `UUID` FK→users.id | NOT NULL, ON DELETE CASCADE | 所属用户 ID |
| `conversation_id` | `UUID` FK→conversations.id | NULL, ON DELETE SET NULL | 来源对话(可空,旧数据允许 NULL) |
| `word` | `VARCHAR(64)` | NOT NULL | 单词 |
| `translation` | `VARCHAR(200)` | NULL | 翻译(可空) |
| `mastery_level` | `INT` | default 0, range [0, 100] | 掌握度 |
| `first_seen_at` | `DATETIME` | NOT NULL | 首次见到时间(原 `learned_at` 改名) |

**索引**:`(user_id, first_seen_at DESC)` — 按时间倒序拉取最近单词

**唯一约束**:`UNIQUE(user_id, word)` — 防止同一用户重复记录同一单词

### 2.3 删除表

- `user_stats`(原 `app/modules/stats/models.py`):预聚合快照表,改为实时聚合
- `daily_goals`(原 `app/modules/stats/models.py`):改为 `user_preferences` 单行配置

### 2.4 不变的表

- `users`(已有 `target_level` + `native_lang` + `display_name` 字段够用)
- `conversations`(已有 `started_at` + `duration_minutes` + `scene_id` + `character_id` 字段够用)
- `messages`(已有 `is_corrected` + `text` 字段够用)
- `scenes` + `characters`(只读,Phase 1 不修改)

---

## 3. API 合约(13 个 endpoint)

### 通用约定

- **前缀**:`/api/v1/me/*`
- **认证**:所有 endpoint 需要 `Authorization: Bearer <token>`
- **响应格式**:snake_case 字段,iOS 用 `.convertFromSnakeCase` 自动转换
- **时间格式**:`"2026-06-19T14:23:11Z"`(UTC ISO + `Z` 后缀)

### 3.1 `GET /me/stats/summary`

**用途**:HomeView streakCard + ProgressView 4 项核心指标

**响应**:
```json
{
  "current_streak": 7,
  "longest_streak": 12,
  "total_conversations": 23,
  "total_minutes_spent": 156,
  "words_learned": 89,
  "scenes_completed": 8,
  "fluency_score": 72,
  "last_active_date": "2026-06-19T14:23:11Z"
}
```

**SQL 聚合**(实时算):
- `current_streak`:从今天往前数,连续有对话的天数
- `longest_streak`:历史最长连续天数
- `total_conversations`:`COUNT(conversations WHERE user_id = ?)`
- `total_minutes_spent`:`SUM(duration_minutes)`
- `words_learned`:`COUNT(user_learned_words WHERE user_id = ?)`
- `scenes_completed`:`COUNT(DISTINCT scene_id WHERE message_count >= 10)`
- `fluency_score`:5 维流利度的 overall

### 3.2 `GET /me/stats/today`

**用途**:HomeView greeting 今日目标完成度 + ProgressView 进度条

**响应**:
```json
{
  "date": "2026-06-19",
  "target_minutes": 15,
  "completed_minutes": 11,
  "target_conversations": 3,
  "completed_conversations": 2,
  "progress_percent": 73,
  "is_completed": false
}
```

### 3.3 `GET /me/stats/calendar?weeks=4`

**查询参数**:
- `weeks`(int, 默认 4, 最大 12)

**响应**:
```json
{
  "weeks": 4,
  "days": [
    { "date": "2026-05-23", "active": true, "conversation_count": 2 },
    { "date": "2026-05-24", "active": false, "conversation_count": 0 }
  ]
}
```

**判定**:当日 conversation 数 ≥ 1 即为 `active: true`

### 3.4 `GET /me/stats/fluency`

**响应**:
```json
{
  "pronunciation": 50,
  "vocabulary": 72,
  "grammar": 58,
  "fluency": 55,
  "listening": 50,
  "overall": 61,
  "based_on_messages": 87
}
```

**算法**(基于最近 100 条 user 消息):
- `pronunciation = 50`(Phase 1 兜底,无语音数据)
- `listening = 50`(Phase 1 兜底,无语音数据)
- `vocabulary = min(100, unique_word_count / message_count × 100 × 1.5)`
- `grammar = max(0, (1 - correction_rate) × 100)`,其中 `correction_rate = is_corrected=true 的 user 消息数 / 总 user 消息数`
- `fluency = min(100, avg_words_per_user_message × 8)`
- `overall = (pronunciation + vocabulary + grammar + fluency + listening) / 5`

### 3.5 `GET /me/stats/recent-words?limit=5`

**查询参数**:
- `limit`(int, 默认 5, 最大 20)

**响应**:
```json
{
  "words": [
    { "word": "oat", "first_seen_at": "2026-06-18T10:23:00Z", "conversation_id": "uuid" }
  ]
}
```

### 3.6 `GET /me/preferences/daily-goal`

**响应**:
```json
{
  "target_minutes": 15,
  "updated_at": "2026-06-18T10:00:00Z"
}
```

### 3.7 `PATCH /me/preferences/daily-goal`

**请求体**:
```json
{ "target_minutes": 30 }
```

**校验**:`target_minutes ∈ [5, 120]`,否则 422

**响应**:同 GET

### 3.8 `GET /me/preferences/level`

**响应**:
```json
{
  "level": "intermediate",
  "native_language": "zh-Hans"
}
```

**数据源**:`users.target_level` + `users.native_lang`(只读,无 PATCH endpoint)

### 3.9 `GET /me/recommendations/scene`

**响应**:
```json
{
  "scene": {
    "id": "uuid",
    "title": "咖啡馆点单",
    "summary": "在西雅图咖啡馆学点单...",
    "category": "daily_life",
    "difficulty": "beginner",
    "estimated_minutes": 8,
    "key_phrases": ["I'd like a latte"],
    "objectives": ["学会点基本咖啡"]
  },
  "character": {
    "id": "uuid",
    "name": "Emma",
    "subtitle": "西雅图咖啡师",
    "avatar_emoji": "👩‍🍳",
    "accent": "美式英语"
  },
  "reason": "你已经 3 天没练'日常生活'类场景,推荐 Emma 帮你恢复手感"
}
```

**算法**:排除过去 7 天已练过的 scene_id → 按 category 找最少练的分类 → 该分类下随机选 1 个

### 3.10 `GET /me/recent/conversations?limit=3`

**查询参数**:
- `limit`(int, 默认 3, 最大 10)

**响应**:同 endpoint 3.11,但 `limit` 默认 3

### 3.11 `GET /me/conversations?limit=20&offset=0`

**查询参数**:
- `limit`(int, 默认 20, 最大 50)
- `offset`(int, 默认 0)

**响应**:
```json
{
  "total": 23,
  "conversations": [
    {
      "id": "uuid",
      "scene_id": "uuid",
      "scene_title": "咖啡馆点单",
      "character_name": "Emma",
      "character_avatar": "👩‍🍳",
      "duration_minutes": 8,
      "message_count": 14,
      "fluency_score": 75,
      "started_at": "2026-06-19T10:23:00Z",
      "updated_at": "2026-06-19T10:31:00Z"
    }
  ]
}
```

### 3.12 `POST /me/learned-words`(从 user 模块迁移)

**请求体**:
```json
{ "word": "oat", "translation": "燕麦" }
```

**响应**:
```json
{
  "id": "uuid",
  "word": "oat",
  "translation": "燕麦",
  "mastery_level": 0,
  "learned_at": "2026-06-19T10:00:00Z"
}
```

**语义保留**:
- 5 分钟内重复同词 → 200 + 原记录(mastery_level 不变)
- 超 5 分钟重复 → 200 + mastery_level 累加 5(最多 100) + learned_at 更新

### 3.13 `POST /me/delete`(从 user 模块迁移 + 改路径)

**用途**:注销账号(软删除)

**响应**:
```json
{ "message": "账号已注销" }
```

---

## 4. 错误处理

### 4.1 错误码矩阵

| HTTP | 场景 | 错误码 | 响应体 |
|---|---|---|---|
| 401 | JWT 缺失/过期 | `unauthorized` | `{ "code": "unauthorized", "message": "..." }` |
| 403 | 访问他人资源 | `forbidden` | `{ "code": "forbidden", "message": "..." }` |
| 404 | 资源不存在 | `not_found` | `{ "code": "not_found", "message": "..." }` |
| 422 | 参数越界 | `validation_failed` | `{ "code": "validation_failed", "message": "...", "field": "..." }` |
| 500 | SQL/未知异常 | `internal_error` | `{ "code": "internal_error", "message": "..." }` |

### 4.2 异常类映射

复用现有 `app/exceptions.py`:

```python
AuthError        → 401 unauthorized
ForbiddenError   → 403 forbidden
NotFoundError    → 404 not_found
ValidationError  → 422 validation_failed (Pydantic 自动抛)
AppError         → 基类
```

### 4.3 推荐场景边界场景

| 场景 | 处理 |
|---|---|
| 用户从未练过对话 | 返回最近添加的 scene + 默认 character + reason="开始你的第一次对话吧!" |
| 所有 scene 都练过 | 返回任意一个 scene + reason="你已完成所有场景,推荐复习" |
| 推荐分类下没有 scene | 返回任意 scene + reason="探索新场景吧!" |

**不抛错误**,始终返回 200 + 默认 reason。

### 4.4 SQL 异常兜底

全局异常处理器(已在 `app/main.py`)→ 500 + 日志记录:

```python
{
  "level": "ERROR",
  "event": "sql_exception",
  "endpoint": "/me/stats/summary",
  "user_id": "uuid",
  "error": "...",
  "traceback": "..."
}
```

### 4.5 iOS 端错误处理约定(参考)

```swift
enum StatsError: Error {
    case network       // 网络错误
    case decoding      // JSON 解码失败
    case unauthorized  // 401
}

// ViewModel:
do {
    let stats = try await StatsService.shared.fetchSummary()
    self.stats = stats
} catch StatsError.unauthorized {
    // 跳转到登录页
} catch {
    // 显示兜底数据 + 5 秒后错误 toast
    self.stats = SampleData.fallbackStats
    showToast("暂时无法获取最新数据")
}
```

---

## 5. 测试策略

### 5.1 测试层次

| 层次 | 文件 | 数量目标 | 覆盖目标 |
|---|---|---|---|
| Unit | `tests/test_stats_repository.py` | 10 | 100% 聚合 SQL 正确性 |
| Unit | `tests/test_stats_service.py` | 12 | 100% 算法正确性(streak/fluency) |
| Unit | `tests/test_stats_schemas.py` | 8 | 100% Pydantic 校验 |
| Integration | `tests/test_stats_routes.py` | 13 | 100% HTTP 路径 + 状态码 |
| Integration | `tests/test_stats_preferences.py` | 6 | 100% preferences CRUD |
| Migration | `tests/test_stats_migration.py` | 2 | 100% 表迁移正确性 |
| E2E | `tests/test_phase1_integration.py` | 5 | 关键流程贯通 |

**总计**:56 个测试,目标覆盖率 ≥ 85%

### 5.2 Repository 单元测试(10 个)

```python
async def test_count_conversations_by_user(db_session): ...
async def test_sum_minutes_by_user(db_session): ...
async def test_calculate_current_streak(db_session): ...
async def test_calculate_streak_with_gap(db_session): ...
async def test_calculate_longest_streak(db_session): ...
async def test_count_words_learned(db_session): ...
async def test_count_scenes_completed(db_session): ...
async def test_count_user_messages(db_session): ...
async def test_fluency_correction_rate(db_session): ...
async def test_fluency_vocabulary_diversity(db_session): ...
```

### 5.3 Service 单元测试(12 个)

```python
async def test_compute_fluency_empty_messages(): ...
async def test_compute_fluency_short_messages(): ...
async def test_compute_fluency_long_messages(): ...
async def test_compute_fluency_all_corrected(): ...
async def test_compute_fluency_no_correction(): ...
async def test_recommend_scene_excludes_recent(): ...
async def test_recommend_scene_returns_random_in_category(): ...
async def test_recommend_scene_fallback_when_all_done(): ...
async def test_recommend_scene_empty_history(): ...
async def test_get_today_stats(): ...
async def test_get_today_stats_with_no_preferences(): ...
async def test_update_daily_goal_validates_range(): ...
```

### 5.4 Schema 单元测试(8 个)

```python
def test_stats_summary_response(): ...
def test_today_stats_response(): ...
def test_fluency_response_bounds(): ...
def test_calendar_response_weeks_validation(): ...
def test_recent_words_limit_validation(): ...
def test_conversations_pagination(): ...
def test_daily_goal_patch_validation(): ...
def test_preferences_level_readonly(): ...
```

### 5.5 Route 集成测试(13 个,每个 endpoint 一个)

```python
async def test_get_stats_summary_returns_200(client, auth_headers): ...
async def test_get_stats_summary_requires_auth(client): ...
async def test_get_stats_today_returns_200(client, auth_headers): ...
async def test_get_stats_calendar_default_weeks(client, auth_headers): ...
async def test_get_stats_calendar_max_weeks(client, auth_headers): ...
async def test_get_stats_fluency(client, auth_headers): ...
async def test_get_stats_recent_words_default_limit(client, auth_headers): ...
async def test_get_recent_conversations_default_3(client, auth_headers): ...
async def test_get_conversations_pagination(client, auth_headers): ...
async def test_get_preferences_daily_goal(client, auth_headers): ...
async def test_patch_preferences_daily_goal_valid(client, auth_headers): ...
async def test_patch_preferences_daily_goal_out_of_range(client, auth_headers): ...
async def test_post_learned_words_creates(client, auth_headers): ...
async def test_post_delete_account_soft_delete(client, auth_headers): ...
```

### 5.6 Preferences 集成测试(6 个)

```python
async def test_daily_goal_upsert_creates(client, auth_headers): ...
async def test_daily_goal_upsert_updates(client, auth_headers): ...
async def test_daily_goal_get_returns_user_specific(client, auth_headers): ...
async def test_level_returns_target_level(client, auth_headers): ...
async def test_level_returns_native_lang(client, auth_headers): ...
async def test_level_endpoint_is_readonly(): ...
```

### 5.7 Migration 测试(2 个)

```python
def test_user_preferences_table_created(): ...
def test_user_learned_words_renamed_and_extended(): ...
```

### 5.8 E2E 集成测试(5 个)

```python
async def test_user_full_journey(client): ...
async def test_calendar_shows_active_days(client): ...
async def test_fluency_with_empty_history(client): ...
async def test_recommendation_excludes_recent(client): ...
async def test_soft_delete_preserves_history(client): ...
```

### 5.9 测试 fixtures(新增到 conftest.py)

```python
@pytest.fixture
def stats_user(db_session):
    """创建测试用户 + 默认 preferences。"""

@pytest.fixture
def populated_user(db_session, stats_user):
    """用户有 10 条对话 + 20 条 user_learned_words + 50 条消息。"""

@pytest.fixture
def auth_headers(client, stats_user):
    """生成带 Bearer token 的 headers。"""
```

### 5.10 覆盖率目标

| 模块 | 目标 |
|---|---|
| `app/modules/stats/repository.py` | ≥ 90% |
| `app/modules/stats/service.py` | ≥ 85% |
| `app/modules/stats/routes.py` | ≥ 80% |
| `app/modules/stats/schemas.py` | ≥ 90% |
| `app/modules/stats/models.py` | 100%(仅字段定义) |

---

## 6. 实施计划概要

### 6.1 数据库迁移顺序

1. `0005_create_user_preferences.py` — 新建 user_preferences 表
2. `0006_rename_learned_words_to_user_learned_words.py` — 重命名 + 添加 conversation_id + UNIQUE

### 6.2 代码实施顺序(预计 8 个 task)

| Task | 内容 | 提交 |
|---|---|---|
| 1 | 清理旧 UserStats/DailyGoal models + 创建 UserPreference/UserLearnedWord | `chore(stats): rebuild models` |
| 2 | Alembic 迁移 0005 + 0006 | `feat(db): migrate user_preferences + rename user_learned_words` |
| 3 | Repository 聚合查询函数 | `feat(stats): repository layer` |
| 4 | Service 业务逻辑(streak/fluency/recommendation) | `feat(stats): service layer` |
| 5 | Pydantic schemas(全部响应 DTO) | `feat(stats): schemas` |
| 6 | Routes(13 个 endpoint) | `feat(stats): 13 endpoints` |
| 7 | 迁移 learned_words_routes + main.py | `chore(stats): migrate existing routes` |
| 8 | 测试 + 覆盖率验证 + 最终 review | `test(stats): 56 tests passing` |

### 6.3 风险与回滚

- **风险 1**:重命名 `learned_words` → `user_learned_words` 影响现有 `/me/learned-words` endpoint → 同步迁移该 endpoint
- **风险 2**:删除 `user_stats` 表可能影响未来功能 → 备份 SQL dump
- **回滚**:每个迁移都有 `downgrade()` 函数,支持 `alembic downgrade -1`

---

## 7. YAGNI 清单(明确不做)

- ❌ 流利度的发音 / 听力真实评分(等语音模块)
- ❌ 历史对话详情页(只展示分数,不展开)
- ❌ 5 维流利度的趋势图(只展示当前值)
- ❌ 学习日历的可点击详情(只展示)
- ❌ 推荐场景的"换一换"按钮(只取 1 个)
- ❌ 时区切换(用服务器本地时区)
- ❌ 流利度分数的"重新评分"按钮(实时算)
- ❌ UserStats 预聚合快照表(实时聚合更简单)
- ❌ DailyGoal 每日快照(单行配置即可)

---

## 8. 与其他 Phase 的衔接

| Phase | 依赖本 Phase 提供 |
|---|---|
| Phase 2 用户内容生产 | `/me/conversations` 已能读 scenes/characters,无需扩展 |
| Phase 3 账户功能 | `/me/preferences/*` 模式可复用,新增 PATCH `/me/preferences/level` |
| Phase 4 社交系统 | 无直接依赖 |