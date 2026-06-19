"""时间工具 - 统一使用中国时区（CST, UTC+8）。

为什么不用 UTC：
- 当前阶段单地区部署（中国），使用本地时间更直观
- 数据库显示的时间与用户认知一致
- 多地区部署时改 timezone 配置即可

实现方式：
- 无论服务器在哪个时区,始终用 UTC + 8 小时 = 中国时间
- 不依赖系统时区设置,确保一致性
"""

from datetime import datetime, timezone, timedelta

# 中国时区 (UTC+8)
CHINA_OFFSET = timedelta(hours=8)


def now() -> datetime:
    """获取当前中国时区时间(带时区信息)。"""
    return datetime.now(timezone.utc).astimezone(timezone(CHINA_OFFSET))


def now_naive() -> datetime:
    """获取当前中国时区时间(不带时区信息,用于数据库存储)。

    无论服务器时区,始终返回 UTC+8 的时间值。
    """
    return (datetime.now(timezone.utc) + CHINA_OFFSET).replace(tzinfo=None)

