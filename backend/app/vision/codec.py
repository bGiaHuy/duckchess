from __future__ import annotations

import base64
import binascii

import cv2
import numpy as np


MAX_ENCODED_IMAGE_BYTES = 8 * 1024 * 1024


class ImageDecodeError(ValueError):
    pass


def decode_image_data(image_data: str) -> np.ndarray:
    payload = image_data.split(",", 1)[1] if image_data.startswith("data:") else image_data
    if len(payload) > MAX_ENCODED_IMAGE_BYTES * 2:
        raise ImageDecodeError("Ảnh vượt quá giới hạn 8 MB")
    try:
        raw = base64.b64decode(payload, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ImageDecodeError("Dữ liệu ảnh base64 không hợp lệ") from exc
    if len(raw) > MAX_ENCODED_IMAGE_BYTES:
        raise ImageDecodeError("Ảnh vượt quá giới hạn 8 MB")
    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ImageDecodeError("Không đọc được ảnh JPEG/PNG")
    return image

