import hashlib
import json
import math
from pathlib import Path
from typing import Any

from bantam_data import prompt
from bantam_data.evening import FORM_KEYS, members

from bantam_eval.cost import PRICES, at_most, cost, per_thousand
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
    run_name,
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
PLACE = "not at the place or tier of the table's price"
FOREIGN = "not under this run's name"
SETTINGS = "settings not the run's"
RECORD = "record not as stored"
FIELDS = {"thinking": THOUGHT, "cost_usd": COST}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def files_sha256(folder: Path) -> str:
    kinds = {"sending": "requests", "answers": "answers"}
    files = [
        batch_file(folder, e["batch"], kinds[e["event"]])
        for e in lines((folder / "ledger.jsonl").read_bytes())
        if e["event"] in kinds
    ]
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


def same(a: Any, b: Any) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, float) and isinstance(b, int | float):
        return math.isclose(a, b)
    return bool(a == b)


def findings(folder: Path, settings: Settings) -> list[str]:
    vendor = VENDORS[settings.vendor]
    limit = int(settings.request[vendor.limit_key])
    prices = json.loads(PRICES.read_text("utf-8"))
    pinned = pinned_rows(settings)
    events = lines((folder / "ledger.jsonl").read_bytes())
    first = events[0]
    run = run_name(first)
    found: list[str] = []
    state: dict[int, str | None] = {}
    sent: dict[int, dict[str, Any]] = {}
    most: dict[int, float] = {}
    created: dict[int, dict[str, Any]] = {}
    denied: dict[int, str] = {}
    came: list[Answer] = []
    finals: dict[int, list[Answer]] = {}
    paid = unsure = 0.0

    def name(kind: str, detail: object) -> None:
        found.append(f"{kind}: {detail}")

    if settings.sha256 != first["settings_sha256"]:
        name(SETTINGS, settings.sha256)
    for e in events:
        number = e.get("batch", 0)
        if e["event"] == "sending":
            sent[number], most[number] = e, 0.0
            raw = batch_file(folder, number, "requests").read_bytes()
            asked = {str(r["custom_id"]): vendor.body(r) for r in lines(raw)}
            if sha256(raw) != e["requests_sha256"]:
                name(CHANGED, f"the requests of batch {number}")
            if list(asked) != [f"{run}-{i}" for i in e["ids"]]:
                name(FOREIGN, f"the requests of batch {number}")
            for i, body in zip(e["ids"], asked.values(), strict=False):
                messages = body[vendor.messages_key]
                settled = settings.request[vendor.messages_key]
                if {**body, vendor.messages_key: settled} != settings.request:
                    name(REQUEST, i)
                if i not in pinned or not is_pinned(messages, pinned[i], settings.form):
                    name(PROMPT, i)
                if state.get(i) is not None:
                    name(AGAIN, i)
                size = sum(len(m["content"].encode()) for m in messages)
                most[number] += at_most(size, limit, e["price"], MODE)
                state[i] = OPEN
            price = e["price"]
            here = (price["vendor"], price["model"], price["read"])
            wanted = (settings.vendor, settings.request["model"], e["at"][:10])
            if here != wanted or price not in prices:
                name(PRICE, f"batch {number}, {e['at'][:10]}")
            if paid + unsure + most[number] > e["limit_usd"]:
                name(LIMIT, f"batch {number}")
        elif e["event"] == "created":
            created[number] = e
        elif e["event"] == "not ours":
            del created[number]
        elif e["event"] == "not created":
            denied[number] = e["by"]
            if e["by"] == "person":
                unsure += most[number]
            if e.get("status") in REJECTED or (
                e["by"] == "person" and number not in created
            ):
                state.update(dict.fromkeys(sent[number]["ids"], None))
        elif e["event"] == "answers":
            raw = batch_file(folder, number, "answers").read_bytes()
            if sha256(raw) != e["sha256"]:
                name(CHANGED, f"the answers of batch {number}")
            answers = [vendor.read(line) for line in lines(raw)]
            if sorted(a.custom_id for a in answers) != sorted(
                f"{run}-{i}" for i in sent[number]["ids"]
            ):
                name(FOREIGN, f"the answers of batch {number}")
            for answer in answers:
                i = int(answer.custom_id.rpartition("-")[2])
                came.append(answer)
                paid += cost(answer.usage, sent[number]["price"], MODE)
                state[i] = SETTLED if answer.outcome in FINAL else None
                if answer.outcome in FINAL:
                    finals.setdefault(i, []).append(answer)
                    if answer.ran != vendor.priced:
                        name(PLACE, f"{i}, {answer.ran}")
                if answer.thought and settings.thinking == "off":
                    name(SWITCHED, i)

    counted = [answers[0] for answers in finals.values()]
    models = sorted({str(a.model) for a in counted})
    if len(models) > 1 or not all(
        is_model(m, settings.request["model"]) for m in models
    ):
        name(MODEL, ", ".join(models))
    replies = (folder / "replies.jsonl").read_bytes()
    claims = {r["id"]: r for r in lines(replies)}
    if len(claims) != len(lines(replies)):
        name(RECORD, "a question stands twice in the replies")
    for i in sorted(set(pinned) - (set(finals) & set(claims))):
        name(LEFT_OUT, i)
    for i, claim in claims.items():
        texts = ["" if a.outcome == REFUSED else a.text for a in finals.get(i, [])]
        if claim["text"] not in texts:
            name(OTHER, i)
        elif claim["text"] != texts[0]:
            name(LATER, i)
        else:
            answer, row = finals[i][0], pinned.get(i, {})
            finish = {CUT: "length", REFUSED: "refused"}.get(answer.outcome, "eos")
            u = answer.usage
            line = {
                "part": settings.part.name,
                "set": settings.set,
                "id": i,
                "form": settings.form,
                "hash": row.get(FORM_KEYS[settings.form]),
                "prompt_user": row.get("prompt_user")
                if settings.form == "no examples"
                else None,
                "text": texts[0],
                "tokens_in": u.input + u.cached + u.written,
                "tokens_out": u.output,
                "finish": finish,
            }
            if claim["finish"] != finish:
                name(FINISH, i)
            elif claim != line:
                name(RECORD, f"the reply to {i}")

    used = [a.usage for a in counted]
    price = list(sent.values())[-1]["price"]
    commits = list(dict.fromkeys(e["commit"] for e in sent.values()))
    outcomes = [a.outcome for a in came]
    stored = {
        "settings": {
            "model": settings.request["model"],
            "revision": " ".join(models),
            "sha256": first["settings_sha256"],
            "request": settings.request,
        },
        "commit": commits[-1],
        "commits": commits,
        "sessions": [{"start": first["at"], "end": events[-1].get("at")}],
        "questions": len(counted),
        "outcomes": {o: outcomes.count(o) for o in outcomes},
        "tokens": {
            "input": sum(u.input for u in used),
            "cached": sum(u.cached for u in used),
            "written": sum(u.written for u in used),
            "output": sum(u.output for u in used),
            "thinking": sum(u.thinking for u in used),
        },
        "thinking": {
            "setting": settings.thinking,
            "answers": sum(a.thought for a in counted),
        },
        "cost_usd": {
            "estimate": first["estimate_usd"],
            "paid": paid,
            "said_not_created_at_most": unsure,
            "per_thousand_batch": per_thousand(used, price, "batch"),
            "per_thousand_standard": per_thousand(used, price, "standard"),
            "price": price,
        },
        "batches": [
            {
                "batch": n,
                "id": created.get(n, {}).get("id"),
                "sent": e["at"],
                "questions": len(e["ids"]),
                "commit": e["commit"],
                "found_by_search": created.get(n, {}).get("found", False),
                "not_created_by": denied.get(n),
            }
            for n, e in sent.items()
        ],
        "ledger_sha256": sha256((folder / "ledger.jsonl").read_bytes()),
        "files_sha256": files_sha256(folder),
        "replies_sha256": sha256(replies),
    }
    record = json.loads((folder / "run.json").read_text("utf-8"))
    for key in sorted(stored.keys() | record.keys()):
        if not same(record.get(key), stored.get(key)):
            name(FIELDS.get(key, RECORD), key)
    return found
