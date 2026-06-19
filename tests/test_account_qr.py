"""QR 码生成单元测试。"""

import base64

from app.modules.account.qr import make_qr_png_base64


def test_qr_generation_returns_valid_base64():
    """验证返回有效的 base64 字符串。"""
    content = "linguascene://user/12345"
    result = make_qr_png_base64(content)
    # 应该是可解码的 base64
    decoded = base64.b64decode(result)
    assert len(decoded) > 0


def test_qr_generation_returns_png():
    """验证返回的是 PNG 格式（检查 magic bytes）。"""
    content = "test content"
    result = make_qr_png_base64(content)
    decoded = base64.b64decode(result)
    # PNG magic bytes
    assert decoded[:8] == b"\x89PNG\r\n\x1a\n"


def test_qr_generation_different_content():
    """验证不同内容生成不同的 QR 码。"""
    qr1 = make_qr_png_base64("content1")
    qr2 = make_qr_png_base64("content2")
    assert qr1 != qr2
