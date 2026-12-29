import importlib.util
import sys
import threading
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bantam_data.fetch import fetch_file
from bantam_data.sources import File

COMMIT = "1c49a375e76c471e218564da3f4617513d33e371"
RAW = f"https://raw.githubusercontent.com/bird-bench/mini_dev/{COMMIT}/evaluation/"
FILES = {
    "evaluation_utils": File(
        "bird_evaluation_utils.py",
        RAW + "evaluation_utils.py",
        "f6943d249caac5aeaef9bce21d43dbf29dcef85a0c965a76df032a9542f308bf",
        4314,
    ),
    "evaluation_ex": File(
        "bird_evaluation_ex.py",
        RAW + "evaluation_ex.py",
        "da1bbcd4530be83692d7c650c814ea9704bb710d0c953eb75d02ccb38233cf89",
        4779,
    ),
    "evaluation_f1": File(
        "bird_evaluation_f1.py",
        RAW + "evaluation_f1.py",
        "ba2700ee09b0c34d7e203788544757e6e6d6c99c0425bb92b3daa3927eee29bf",
        7829,
    ),
}


class FunctionTimedOut(Exception):
    pass


def func_timeout(
    timeout: float,
    func: Callable[..., Any],
    args: tuple[Any, ...] = (),
    kwargs: Any = None,
) -> Any:
    box: dict[str, Any] = {}

    def target() -> None:
        try:
            box["value"] = func(*args, **(kwargs or {}))
        except BaseException as error:
            box["error"] = error

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise FunctionTimedOut
    if "error" in box:
        raise box["error"]
    return box["value"]


def stand_ins() -> None:
    timing = types.ModuleType("func_timeout")
    vars(timing).update(func_timeout=func_timeout, FunctionTimedOut=FunctionTimedOut)
    sys.modules.setdefault("func_timeout", timing)
    for name in ("psycopg2", "pymysql"):
        sys.modules.setdefault(name, types.ModuleType(name))


def load(root: Path) -> dict[str, types.ModuleType]:
    stand_ins()
    modules = {}
    for name, pin in FILES.items():
        path = fetch_file(pin, root / "bird-evaluation")
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(name)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        modules[name] = module
    return modules
