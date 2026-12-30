import hashlib
import json
import math
from pathlib import Path
from typing import Any

from bantam_data import prompt
from bantam_data.evening import FORM_KEYS, members

from bantam_eval.cost import PRICES, at_most, cost
from bantam_eval.vendors import (
    CUT,
    FINAL,
    REFUSED,
    REJECTED,
    VENDORS,
    Answer,
    Settings,
    batch_file,
    is_model,
    lines,
)

MANIFEST = Path(__file__).resolve().parents[4] / "testsets" / "manifest.json"
MODE = "batch"
OPEN, SETTLED = "open", "settled"

REQUEST = "request not as settled"
PROMPT = "prompt not the pinned one"
CHANGED = "stored file changed"
AGAIN = "asked again without an error"
MODEL = "another model"
PRICE = "price of another day"
LIMIT = "over the limit"
OTHER = "answer under another question"
LATER = "not the first answer"
FINISH = "cut or refused, and not named"
THOUGHT = "thinking not named"
SWITCHED = "thought, though switched off"
COST = "cost not as used"
LEFT_OUT = "question left out"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def run_sha256(folder: Path) -> str:
    events = lines((folder / "ledger.jsonl").read_bytes())
    came = [e["batch"] for e in events if e["event"] == "answers"]
    files = [batch_file(folder, n, k) for n in came for k in ("requests", "answers")]
    listed = "".join(f"{sha256(f.read_bytes())}  {f.name}\n" for f in files)
    return sha256(listed.encode())


def pinned_rows(settings: Settings) -> dict[int, dict[str, Any]]:
    rows = json.loads(MANIFEST.read_text("utf-8"))["rows"]
    return {r["id"]: r for r in members(settings.part, rows)}


def is_pinned(messages: list[dict[str, str]], row: dict[str, Any], form: str) -> bool:
    said = prompt.granite_chat([prompt.Message(**m) for m in messages])
    if prompt.digest(said) != row[FORM_KEYS[form]]:
        return False
    alone = form != "no examples" or len(messages) == 1
    return alone and (
        form != "no examples"
        or prompt.digest(messages[0]["content"]) == row["prompt_user"]
    )


def findings(folder: Path, settings: Settings) -> list[str]:
    vendor = VENDORS[settings.vendor]
    limit = int(settings.request[vendor.limit_key])
    prices = json.loads(PRICES.read_text("utf-8"))
    pinned = pinned_rows(settings)
    found: list[str] = []
    state: dict[int, str | None] = {}
    sent: dict[int, dict[str, Any]] = {}
    finals: dict[int, list[Answer]] = {}
    models: set[str] = set()
    spent = 0.0

    def name(kind: str, detail: object) -> None:
        found.append(f"{kind}: {detail}")

    for e in lines((folder / "ledger.jsonl").read_bytes()):
        number = e.get("batch")
        if e["event"] == "sending":
            sent[e["batch"]] = e
            raw = batch_file(folder, e["batch"], "requests").read_bytes()
            asked = {
                int(r["custom_id"].rpartition("-")[2]): vendor.body(r)
                for r in lines(raw)
            }
            if sha256(raw) != e["requests_sha256"] or list(asked) != e["ids"]:
                name(CHANGED, f"the requests of batch {number}")
            most = 0.0
            for i, body in asked.items():
                messages = body[vendor.messages_key]
                settled = settings.request[vendor.messages_key]
                if {**body, vendor.messages_key: settled} != settings.request:
                    name(REQUEST, i)
                if i not in pinned or not is_pinned(messages, pinned[i], settings.form):
                    name(PROMPT, i)
                if state.get(i) is not None:
                    name(AGAIN, i)
                size = sum(len(m["content"].encode()) for m in messages)
                most += at_most(size, limit, e["price"], MODE)
                state[i] = OPEN
            price = e["price"]
            here = (price["vendor"], price["model"], price["read"])
            wanted = (settings.vendor, settings.request["model"], e["at"][:10])
            if here != wanted or price not in prices:
                name(PRICE, f"batch {number}, {e['at'][:10]}")
            if spent + most > e["limit_usd"]:
                name(LIMIT, f"batch {number}")
        elif e["event"] == "not created":
            if e["by"] == "person" or e.get("status") in REJECTED:
                state.update(dict.fromkeys(sent[e["batch"]]["ids"], None))
        elif e["event"] == "answers":
            raw = batch_file(folder, e["batch"], "answers").read_bytes()
            if sha256(raw) != e["sha256"]:
                name(CHANGED, f"the answers of batch {number}")
            for answer in map(vendor.read, lines(raw)):
                i = int(answer.custom_id.rpartition("-")[2])
                spent += cost(answer.usage, sent[e["batch"]]["price"], MODE)
                state[i] = SETTLED if answer.outcome in FINAL else None
                if answer.outcome in FINAL:
                    finals.setdefault(i, []).append(answer)
                    models.add(str(answer.model))
                if answer.usage.thinking and settings.thinking == "off":
                    name(SWITCHED, i)

    for model in sorted(models):
        if not is_model(model, settings.request["model"]):
            name(MODEL, model)
    claims = {r["id"]: r for r in lines((folder / "replies.jsonl").read_bytes())}
    for i in sorted(set(pinned) - (set(finals) & set(claims))):
        name(LEFT_OUT, i)
    for i, claim in claims.items():
        texts = ["" if a.outcome == REFUSED else a.text for a in finals.get(i, [])]
        if claim["text"] not in texts:
            name(OTHER, i)
        elif claim["text"] != texts[0]:
            name(LATER, i)
        else:
            finish = {CUT: "length", REFUSED: "refused"}.get(finals[i][0].outcome)
            if claim["finish"] != (finish or "eos"):
                name(FINISH, i)
    record = json.loads((folder / "run.json").read_text("utf-8"))
    if record["settings"]["revision"] != " ".join(sorted(models)):
        name(MODEL, record["settings"]["revision"])
    if record["thinking"]["answers"] != sum(
        a[0].usage.thinking > 0 for a in finals.values()
    ):
        name(THOUGHT, record["thinking"]["answers"])
    if not math.isclose(record["cost_usd"]["paid"], spent):
        name(COST, record["cost_usd"]["paid"])
    if record["run_sha256"] != run_sha256(folder):
        name(CHANGED, "the run's hash")
    return found
