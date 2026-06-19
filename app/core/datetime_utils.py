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


def datetime_to_utc_iso(dt: datetime) -> str:
    """把 UTC+8 naive datetime 转为 UTC ISO + 'Z' 后缀。

    适用场景:DB 存 UTC+8 naive,API 响应要 UTC ISO 格式(iOS 期望)。

    Args:
        dt: 实际表示 UTC+8 时间的 naive datetime

    Returns:
        "YYYY-MM-DDTHH:MM:SSZ" 格式的 UTC 字符串
    """
    # 假设 dt 是 UTC+8,转 UTC 等于减 8 小时
    from datetime import timedelta
    utc_dt = dt - timedelta(hours=8)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

