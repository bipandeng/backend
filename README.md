# LinguaScene Backend

FastAPI 后端服务,为 LinguaScene iOS app 提供:
- 邮箱/Apple Sign In 认证
- DeepSeek 流式 AI 对话
- 6 角色 6 场景内容查询
- 5 语言翻译 + 单词释义

## 快速开始

```bash
# 安装依赖
uv sync

# 复制环境变量
cp .env.example .env

# 数据库迁移
uv run alembic upgrade head

# 启动服务
uv run dev    # http://localhost:8000
```

## 测试

```bash
uv run pytest
```

## API 文档

启动后访问 `http://localhost:8000/docs`

## 详见

- 设计规格:`docs/superpowers/specs/2026-06-18-lingua-scene-backend-design.md`
- 实施计划:`docs/superpowers/plans/2026-06-18-lingua-scene-backend-d1-d8.md`