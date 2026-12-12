"""OBS WebSocket v5 controller for coordinating screen recording.

Uses ``websocket-client`` when available; the rest of the tool runs without
it. Authentication follows the OBS 5 challenge/signature scheme. Only three
requests are used: StartRecord, StopRecord and GetRecordStatus.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from typing import Any

from .driver import ObsHook


def auth_signature(password: str, salt: str, challenge: str) -> str:
    """OBS WS v5: base64(sha256(base64(sha256(secret + salt)) + challenge))."""
    secret = hashlib.sha256((password + salt).encode("utf-8")).digest()
    secret_b64 = base64.b64encode(secret).decode("ascii")
    return base64.b64encode(
        hashlib.sha256((secret_b64 + challenge).encode("utf-8")).digest()
    ).decode("ascii")


class ObsController(ObsHook):
    """Small synchronous OBS WebSocket v5 client."""

    auth_signature = staticmethod(auth_signature)

    def __init__(
        self,
        url: str | None = None,
        password: str | None = None,
        timeout: float = 45.0,
    ) -> None:
        self.url = url or os.environ.get("OBS_WS_URL") or "ws://localhost:4455"
        self.password = password or os.environ.get("OBS_WS_PASSWORD") or ""
        self.timeout = timeout
        self._ws: Any = None
        self._next_id = 1

    def connect(self) -> None:
        try:
            import websocket  # type: ignore
        except ImportError as exc:  # pragma: no cover - depends on host install
            raise RuntimeError(
                "websocket-client is not installed; pip install websocket-client for --obs"
            ) from exc
        self._ws = websocket.create_connection(self.url, timeout=self.timeout)
        hello = json.loads(self._ws.recv())
        if hello.get("op") == 0:
            auth = hello.get("d", {}).get("auth")
            payload: dict[str, Any] = {"rpcVersion": 1}
            if auth:
                payload["authentication"] = auth_signature(
                    self.password, auth["salt"], auth["challenge"]
                )
            self._ws.send(json.dumps({"op": 1, "d": payload}))
        identified = json.loads(self._ws.recv())
        if identified.get("op") != 2:
            raise RuntimeError(f"OBS identification failed: {identified}")

    def _request(self, request_type: str, data: dict[str, Any] | None = None) -> dict:
        if self._ws is None:
            raise RuntimeError("OBS is not connected; call connect() first")
        request_id = str(self._next_id)
        self._next_id += 1
        self._ws.send(
            json.dumps(
                {
                    "op": 6,
                    "d": {
                        "requestType": request_type,
                        "requestId": request_id,
                        "requestData": data or {},
                    },
                }
            )
        )
        while True:
            message = json.loads(self._ws.recv())
            payload = message.get("d", {})
            if message.get("op") == 7 and payload.get("requestId") == request_id:
                status = payload.get("requestStatus", {})
                if not status.get("result", True):
                    raise RuntimeError(
                        f"OBS {request_type} failed: {status.get('comment', 'unknown')}"
                    )
                return payload.get("responseData", {})

    def start(self) -> None:
        self._request("StartRecord")

    def stop(self) -> None:
        self._request("StopRecord")

    def status(self) -> dict:
        return self._request("GetRecordStatus")

    def close(self) -> None:
        if self._ws is not None:
            self._ws.close()
            self._ws = None

    def __enter__(self) -> "ObsController":
        self.connect()
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
