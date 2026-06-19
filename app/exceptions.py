"""应用统一异常类。"""

from fastapi import HTTPException, status


class AppError(HTTPException):
    """业务异常基类,统一错误响应格式。"""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(
            status_code=status_code,
            detail={"code": code, "message": message, "details": self.details},
        )


class AuthError(AppError):
    """认证失败 (401)。"""

    def __init__(self, message: str = "认证失败", details: dict | None = None) -> None:
        super().__init__(
            code="AUTH_FAILED",
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenError(AppError):
    """权限不足 (403)。"""

    def __init__(self, message: str = "权限不足") -> None:
        super().__init__(
            code="FORBIDDEN",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class NotFoundError(AppError):
    """资源不存在 (404)。"""

    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(
            code="NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class RateLimitError(AppError):
    """请求过于频繁 (429)。"""

    def __init__(self, message: str = "请求过于频繁,请稍后再试") -> None:
        super().__init__(
            code="RATE_LIMITED",
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class ConflictError(AppError):
    """资源冲突 (409)。"""

    def __init__(self, message: str = "资源冲突", code: str = "CONFLICT") -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
