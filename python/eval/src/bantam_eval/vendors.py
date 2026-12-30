import datetime as dt
import hashlib
import http.client
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from bantam_data import evening

from bantam_eval.cost import Usage

Http = Callable[[str, str, bytes | None, str], bytes]
JSON = "application/json"
TIMEOUT = 300.0
ANSWERED, CUT, REFUSED = "answered", "cut", "refused"
VENDOR_ERROR, BAD_REQUEST = "vendor error", "bad request"
FINAL = (ANSWERED, CUT, REFUSED)
SLOW_DOWN = 429
CANCELED = "canceled"
REJECTED = (400, 401, 402, 403, 404, 413, 422, SLOW_DOWN)


FORMS = ("no examples", "worked examples")
THINKING = ("as shipped", "off")


class RejectedError(Exception):
    def __init__(self, status: int, where: str):
        super().__init__(f"{status} at {where}")
        self.status = status


class FailedError(RejectedError):
    pass


class LostError(Exception):
    pass


class UnreadError(ValueError):
    pass


@dataclass(frozen=True)
class Answer:
    custom_id: str
    outcome: str
    text: str
    reason: str
    model: str | None
    usage: Usage
    thought: bool = False
    ran: tuple[str | None, str | None] = (None, None)


@dataclass(frozen=True)
class Settings:
    vendor: str
    set: str
    group: str | None
    form: str
    thinking: str
    request: dict[str, Any]
    sha256: str

    @property
    def part(self) -> evening.Part:
        name = f"{self.group or self.set}, {self.form}"
        return evening.Part(name, self.form, self.set, self.group)


NOTHING = Usage(0, 0, 0, 0, 0)


def settings_of(path: Path) -> Settings:
    raw = path.read_bytes()
    found = Settings(**json.loads(raw), sha256=hashlib.sha256(raw).hexdigest())
    if found.form not in FORMS or found.thinking not in THINKING:
        raise ValueError(f"{path.name}: no such form or thinking")
    return found


def is_model(answered: str, asked: str) -> bool:
    dated = re.escape(asked) + r"(-\d{4}-?\d{2}-?\d{2})?"
    return re.fullmatch(dated, answered) is not None


def run_name(first: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(first, sort_keys=True).encode()).hexdigest()[:16]


def batch_file(folder: Path, number: int, kind: str) -> Path:
    return folder / f"batch-{number}.{kind}.jsonl"


def lines(raw: bytes) -> list[dict[str, Any]]:
    return [json.loads(x) for x in raw.decode("utf-8").split("\n") if x.strip()]


class Vendor(Protocol):
    base: str
    key_name: str
    headers: Mapping[str, str]
    messages_key: str
    limit_key: str
    priced: tuple[str | None, str | None]

    def request(self, custom_id: str, body: dict[str, Any]) -> dict[str, Any]: ...
    def body(self, request: dict[str, Any]) -> dict[str, Any]: ...
    def send(self, call: Http, raw: bytes, run: str, batch: int) -> str: ...
    def find(
        self, call: Http, run: str, batch: int, since: float, size: int
    ) -> tuple[list[str], bool]: ...
    def answers(self, call: Http, batch_id: str) -> bytes | None: ...
    def read(self, line: dict[str, Any]) -> Answer: ...


class Anthropic:
    base = "https://api.anthropic.com"
    key_name = "ANTHROPIC_API_KEY"
    headers: Mapping[str, str] = {"anthropic-version": "2026-10-21"}
    messages_key = "messages"
    limit_key = "max_tokens"
    priced: tuple[str | None, str | None] = ("global", "batch")
    path = "/v1/messages/batches"
    ends: Mapping[str, str] = {
        "end_turn": ANSWERED,
        "max_tokens": CUT,
        "model_context_window_exceeded": CUT,
        "refusal": REFUSED,
    }

    def request(self, custom_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return {"custom_id": custom_id, "params": body}

    def body(self, request: dict[str, Any]) -> dict[str, Any]:
        found: dict[str, Any] = request["params"]
        return found

    def send(self, call: Http, raw: bytes, run: str, batch: int) -> str:
        whole = b'{"requests":[' + b",".join(raw.strip(b"\n").split(b"\n")) + b"]}"
        return str(json.loads(call("POST", self.path, whole, JSON))["id"])

    def find(
        self, call: Http, run: str, batch: int, since: float, size: int
    ) -> tuple[list[str], bool]:
        page = json.loads(call("GET", f"{self.path}?limit=1000", None, JSON))
        made = [(moment(b["created_at"]), b) for b in page["data"]]
        fits = [
            b["id"]
            for at, b in made
            if at >= since and sum(b["request_counts"].values()) == size
        ]
        return fits, not page["has_more"] or min(at for at, _ in made) < since

    def answers(self, call: Http, batch_id: str) -> bytes | None:
        state = json.loads(call("GET", f"{self.path}/{batch_id}", None, JSON))
        if state["processing_status"] != "ended":
            return None
        return call("GET", f"{self.path}/{batch_id}/results", None, JSON)

    def read(self, line: dict[str, Any]) -> Answer:
        custom_id, result = str(line["custom_id"]), line["result"]
        if result["type"] != "succeeded":
            error = (result.get("error") or {}).get("error") or {}
            reason = error.get("type") or result["type"]
            bad = reason == "invalid_request_error"
            outcome = BAD_REQUEST if bad else VENDOR_ERROR
            return Answer(custom_id, outcome, "", reason, None, NOTHING)
        message = result["message"]
        reason, used = message["stop_reason"], message["usage"]
        if reason not in self.ends:
            raise UnreadError(f"{custom_id}: stop_reason {reason!r} is not known")
        thinking = (used.get("output_tokens_details") or {}).get("thinking_tokens") or 0
        kinds = {b["type"] for b in message["content"]}
        return Answer(
            custom_id,
            self.ends[reason],
            "".join(b["text"] for b in message["content"] if b["type"] == "text"),
            reason,
            message["model"],
            Usage(
                used["input_tokens"],
                used.get("cache_read_input_tokens") or 0,
                used.get("cache_creation_input_tokens") or 0,
                used["output_tokens"],
                thinking,
            ),
            thinking > 0 or bool(kinds & {"thinking", "redacted_thinking"}),
            (used.get("inference_geo"), used.get("service_tier")),
        )


class OpenAI:
    base = "https://api.openai.com"
    key_name = "OPENAI_API_KEY"
    headers: Mapping[str, str] = {}
    messages_key = "input"
    limit_key = "max_output_tokens"
    priced: tuple[str | None, str | None] = (None, None)
    path = "/v1/batches"
    endpoint = "/v1/responses"
    border = "bantam-sql-batch-file"

    def request(self, custom_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return {
            "custom_id": custom_id,
            "method": "POST",
            "url": self.endpoint,
            "body": body,
        }

    def body(self, request: dict[str, Any]) -> dict[str, Any]:
        found: dict[str, Any] = request["body"]
        return found

    def send(self, call: Http, raw: bytes, run: str, batch: int) -> str:
        form = (
            f"--{self.border}\r\nContent-Disposition: form-data; "
            f'name="purpose"\r\n\r\nbatch\r\n--{self.border}\r\n'
            'Content-Disposition: form-data; name="file"; filename="batch.jsonl"\r\n'
            "Content-Type: application/jsonl\r\n\r\n"
        ).encode()
        kind = f"multipart/form-data; boundary={self.border}"
        whole = form + raw + f"\r\n--{self.border}--\r\n".encode()
        file_id = json.loads(call("POST", "/v1/files", whole, kind))["id"]
        asked = {
            "input_file_id": file_id,
            "endpoint": self.endpoint,
            "completion_window": "24h",
            "metadata": {"run": run, "batch": str(batch)},
        }
        made = call("POST", self.path, json.dumps(asked).encode(), JSON)
        return str(json.loads(made)["id"])

    def find(
        self, call: Http, run: str, batch: int, since: float, size: int
    ) -> tuple[list[str], bool]:
        page = json.loads(call("GET", f"{self.path}?limit=100", None, JSON))
        mine = {"run": run, "batch": str(batch)}
        fits = [b["id"] for b in page["data"] if b.get("metadata") == mine]
        oldest = min((b["created_at"] for b in page["data"]), default=since)
        return fits, not page["has_more"] or oldest < since

    def answers(self, call: Http, batch_id: str) -> bytes | None:
        state = json.loads(call("GET", f"{self.path}/{batch_id}", None, JSON))
        if state["status"] == "failed":
            raise FailedError(400, "the check of the batch's file")
        if state["status"] not in ("completed", "expired", "cancelled"):
            return None
        files = (state.get("output_file_id"), state.get("error_file_id"))
        parts = [
            call("GET", f"/v1/files/{f}/content", None, JSON).strip(b"\n")
            for f in files
            if f
        ]
        return b"\n".join(parts) + b"\n"

    def read(self, line: dict[str, Any]) -> Answer:
        custom_id, response = str(line["custom_id"]), line.get("response") or {}
        body = response.get("body") or {}
        error = line.get("error") or body.get("error")
        if error or response.get("status_code") != 200:
            reason = str((error or {}).get("code") or response.get("status_code"))
            bad = response.get("status_code") in (400, 404, 422)
            outcome = BAD_REQUEST if bad else VENDOR_ERROR
            return Answer(custom_id, outcome, "", reason, None, NOTHING)
        parts = [
            c
            for item in body["output"]
            if item["type"] == "message"
            for c in item["content"]
        ]
        why = (body.get("incomplete_details") or {}).get("reason")
        if body["status"] == "completed":
            refused = any(c["type"] == "refusal" for c in parts)
            outcome, reason = (REFUSED if refused else ANSWERED), "completed"
        elif why in ("max_output_tokens", "content_filter"):
            outcome, reason = (CUT if why == "max_output_tokens" else REFUSED), why
        else:
            raise UnreadError(f"{custom_id}: {body['status']}, {why} is not known")
        used = body["usage"]
        put, got = used["input_tokens_details"], used["output_tokens_details"]
        cached, written = put["cached_tokens"], put.get("cache_write_tokens") or 0
        return Answer(
            custom_id,
            outcome,
            "".join(c["text"] for c in parts if c["type"] == "output_text"),
            reason,
            body["model"],
            Usage(
                used["input_tokens"] - cached - written,
                cached,
                written,
                used["output_tokens"],
                got["reasoning_tokens"],
            ),
            got["reasoning_tokens"] > 0
            or any(item["type"] == "reasoning" for item in body["output"]),
        )


VENDORS: dict[str, Vendor] = {"anthropic": Anthropic(), "openai": OpenAI()}


def moment(text: str) -> float:
    return dt.datetime.fromisoformat(text).timestamp()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any) -> None:
        return None


def https(vendor: Vendor, key: str, timeout: float = TIMEOUT) -> Http:
    opener = urllib.request.build_opener(NoRedirect)

    def call(method: str, path: str, body: bytes | None, kind: str) -> bytes:
        asked = urllib.request.Request(vendor.base + path, data=body, method=method)
        said = {
            **vendor.headers,
            "Authorization": f"Bearer {key}",
            "Content-Type": kind,
        }
        for name, value in said.items():
            asked.add_header(name, value)
        try:
            with opener.open(asked, timeout=timeout) as answer:
                found: bytes = answer.read()
                return found
        except urllib.error.HTTPError as error:
            if error.code in REJECTED:
                said_back = error.read(300).decode("utf-8", "replace")
                where = f"{method} {path}: {said_back}"
                raise RejectedError(error.code, where) from error
            raise LostError(f"{error.code} at {method} {path}") from error
        except (OSError, http.client.HTTPException) as error:
            raise LostError(f"{type(error).__name__} at {method} {path}") from error

    return call
