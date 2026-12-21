"""A typed marketplace handoff with one observable business decision."""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

import requests


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, request: Callable[..., requests.Response] | None = None) -> None:
        self.key = key
        self.request = request or requests.request

    def call(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        for attempt in range(4):
            response = self.request(
                method=method,
                url=f"{BASE_URL}{path}",
                json=payload,
                headers={"Authorization": f"Bearer {self.key}"},
                timeout=30,
            )
            envelope = response.json()
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if response.status_code == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, response.status_code)
            if response.status_code >= 500:
                raise InfraiError("SERVER_RESPONSE", envelope.get("error"), response.status_code)
            return envelope.get("data") or {}
        raise InfraiError("RETRY_EXHAUSTED", {}, 429)


class _Errors:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def capture(self, **payload: Any) -> dict[str, Any]:
        return self.client.call("POST", "/v1/errors/capture", payload)


class _Metrics:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def report(self, **payload: Any) -> dict[str, Any]:
        return self.client.call("POST", "/v1/metrics/report", payload)


class _Cron:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def create(self, **payload: Any) -> dict[str, Any]:
        return self.client.call("POST", "/v1/cron/create", payload)


class Infrai:
    def __init__(self, key: str) -> None:
        client = InfraiClient(key)
        self.errors = _Errors(client)
        self.metrics = _Metrics(client)
        self.cron = _Cron(client)


@dataclass(frozen=True)
class SellerAsset:
    seller_id: str
    asset_id: str
    title: str


@dataclass(frozen=True)
class BuyerUpdate:
    buyer_id: str
    order_id: str
    message: str


@dataclass(frozen=True)
class OrderHandoff:
    order_id: str
    seller_id: str
    buyer_id: str
    state: str


def handoff(asset: SellerAsset, update: BuyerUpdate) -> OrderHandoff:
    """The business decision: an asset and matching buyer update can hand off."""
    if update.order_id != asset.asset_id:
        raise ValueError("the buyer update must name the seller asset")
    return OrderHandoff(update.order_id, asset.seller_id, update.buyer_id, "ready_for_fulfillment")


def observe_handoff(infrai: Infrai, asset: SellerAsset, update: BuyerUpdate) -> OrderHandoff:
    try:
        result = handoff(asset, update)
    except ValueError as exc:
        infrai.errors.capture(
            message=str(exc), level="error", fingerprint=["marketplace", "handoff"],
            context={"asset": asdict(asset), "update": asdict(update)},
        )
        raise
    infrai.metrics.report(
        type="counter", name="marketplace.order_handoff", value=1,
        tags={"state": result.state},
    )
    return result


def schedule_health_check(infrai: Infrai, service_url: str) -> str:
    data = infrai.cron.create(cron_expr="*/5 * * * *", task=service_url)
    return str(data["job_id"])


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    infrai = Infrai(key)
    asset = SellerAsset("seller-17", "order-204", "handmade lamp")
    update = BuyerUpdate("buyer-8", "order-204", "payment confirmed")
    result = observe_handoff(infrai, asset, update)
    job_id = schedule_health_check(infrai, "https://example.test/health")
    print(json.dumps({"handoff": asdict(result), "health_check_job": job_id}))


if __name__ == "__main__":
    main()
