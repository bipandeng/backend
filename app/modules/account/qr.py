"""QR 码生成工具（Phase 3）。"""

import base64
import io

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def make_qr_png_base64(content: str) -> str:
    """生成 QR 码 PNG 并返回 base64 编码字符串。

    Args:
        content: QR 码内容（通常是 deep link URL）

    Returns:
        str: PNG 图片的 base64 编码字符串
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(content)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")
