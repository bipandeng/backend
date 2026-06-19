"""密码哈希工具(bcrypt)。

使用 bcrypt 库直接实现，避免 passlib 的已知 bug。
"""

import bcrypt


def hash_password(plain_password: str) -> str:
    """明文密码 → bcrypt 哈希。"""
    password_bytes = plain_password.encode("utf-8")
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证明文密码是否匹配哈希。"""
    password_bytes = plain_password.encode("utf-8")
    hashed_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(password_bytes, hashed_bytes)
