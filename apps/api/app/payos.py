"""Gọi API payOS. Không có môi trường thử: mọi lệnh ở đây là thật.

Test thay ba hàm `create_link`, `get_link`, `cancel_link` bằng bản giả.
"""

import hashlib
import hmac
from typing import Any

import httpx

from app.core.config import settings

BASE_URL = "https://api-merchant.payos.vn"
TIMEOUT = 15
_SIGNED = ("amount", "cancelUrl", "description", "orderCode", "returnUrl")


class PayosError(Exception):
    pass


def sign(body: dict[str, Any]) -> str:
    message = "&".join(f"{name}={body[name]}" for name in _SIGNED)
    key = settings.payos_checksum_key.get_secret_value().encode()
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {
        "x-client-id": settings.payos_client_id,
        "x-api-key": settings.payos_api_key.get_secret_value(),
    }
    try:
        response = httpx.request(
            method, BASE_URL + path, json=body, headers=headers, timeout=TIMEOUT
        )
        response.raise_for_status()
        result = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise PayosError(type(error).__name__) from error
    if result.get("code") != "00" or not isinstance(result.get("data"), dict):
        raise PayosError(f"payOS trả mã {result.get('code')}")
    return result["data"]


def create_link(
    order_code: int, amount: int, description: str, return_url: str, expires_at: int
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "orderCode": order_code,
        "amount": amount,
        "description": description,
        "returnUrl": return_url,
        "cancelUrl": return_url,
    }
    body["signature"] = sign(body)
    body["expiredAt"] = expires_at
    return _call("POST", "/v2/payment-requests", body)


def get_link(order_code: int) -> dict[str, Any]:
    return _call("GET", f"/v2/payment-requests/{order_code}")


def cancel_link(order_code: int) -> dict[str, Any]:
    return _call("POST", f"/v2/payment-requests/{order_code}/cancel", {})
