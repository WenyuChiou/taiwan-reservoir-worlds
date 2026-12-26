"""Three independent prompts on the same fictional morning, with an isolated ledger."""
from __future__ import annotations

import json
from math import isfinite
from pathlib import Path
from time import sleep as pause

from pipeline.llm.example import example_answer
from pipeline.llm.rounds import api, prompt
from . import DecisionProvider, Response

ARMS = ("none", "reference", "must")
LIMIT = "r2_per_month"
SETTINGS = {"CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "WORKERS_FREE_ONLY"}


def scenario():
    return json.loads((prompt.ROOT / "starter/test_states.json").read_text("utf-8"))["dry_week"]


def requests():
    day = scenario()
    return [prompt.body(prompt.messages(day["state"], arm, day["rule"]), api.BUDGET) for arm in ARMS]


def settings(path):
    """No shell, ambient credentials, variable substitution, URLs or other settings."""
    values = {}
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4096:
        raise api.Stop("missing settings")
    for line in path.read_text("utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, sep, value = line.partition("=")
        if not sep or name not in SETTINGS or name in values:
            raise api.Stop("invalid settings")
        values[name] = value.strip()
    if values.keys() != SETTINGS or values["WORKERS_FREE_ONLY"] != "yes":
        raise api.Stop("requires a dedicated free account")
    api.secrets(values)
    return values


def sample(body):
    return 200, dict(model=body["model"], usage={"neurons": 1}, choices=[
        {"finish_reason": "stop", "message": {"content": json.dumps(example_answer(body))}}
    ])


class Trial:
    """All calls, including fake ones, pass through the existing reservation mechanism."""

    def __init__(self, ledger, credentials=None):
        self.ledger = ledger
        self._credentials = credentials
        self.id = "mock" if credentials is None else "openai_compatible"

    def decide(self, request):
        fake = self._credentials is None
        try:
            content, row = api.ask(request, LIMIT, self.ledger,
                                   send=sample if fake else api.send_to_cloudflare,
                                   credentials=self._credentials, attempts=1,
                                   sleep=(lambda _: None) if fake else pause)
        except api.CallFailed:
            row = next(r for r in self.ledger.rows() if r["key"] == api.digest(request))
            stop = {"length": "truncated", "refusal": "refused", "content_filter": "refused"}
            return Response(row.get("model_returned") or "", stop.get(row.get("finish"), "error"))
        if (row["source"] != ("mock" if fake else "key") or row["part"] != LIMIT
                or row.get("test_only") is not True or not row.get("usage_verified")
                or row.get("model_returned") != request["model"]):
            raise api.Stop("unverified local result")
        if row["status"] != "ok" or not api.answer_only(content, request):
            return Response(request["model"], "schema_failed")
        return Response(row["model_returned"], "complete", content, row["neurons"],
                        round(row["seconds"] * 1000), row["cached"])


def bind(ledger, questions):
    """Pin the complete set before the first call. A changed prompt cannot start another run."""
    frozen = ledger.dir / "questions.json"
    with ledger.exclusive():
        if not frozen.exists():
            if ledger.rows() or (ledger.dir / "answers").exists():
                raise api.Stop("missing questions")
            api.put_new(frozen, questions)
        if json.loads(frozen.read_text("utf-8")) != questions:
            raise api.Stop("questions changed")


def play(provider: DecisionProvider, questions):
    state = scenario()["state"]
    for arm, request in zip(ARMS, questions):
        response = provider.decide(request)
        if (not response.ok or response.model_returned != request["model"]
                or type(response.neurons) not in (int, float) or not isfinite(response.neurons)
                or response.neurons < 0 or type(response.latency_ms) is not int or response.latency_ms < 0):
            raise api.Stop("incomplete answer")
        answer, volume, problem = prompt.read_answer(response.content, state)
        if problem or not answer:
            raise api.Stop("invalid choice")
        label = "cached" if response.cached else "new"
        print(f"{arm:10} {answer['chosen']:5} {volume:g} units/day ({label})")


def check(provider: DecisionProvider, *, model: str | None = None):
    """Shared success-path contract for an offline adapter with a known working fixture."""
    if not isinstance(provider.id, str) or not provider.id.strip():
        raise api.Stop("missing provider id")
    batch = requests()
    if model is not None:
        if not isinstance(model, str) or not model.strip() or isinstance(provider, Trial):
            raise api.Stop("use an independent offline adapter for a named fixture")
        batch = [dict(body, model=model) for body in batch]
    play(provider, batch)


def compare(root: Path, count: int, offline: bool):
    if type(count) is not int or not 1 <= count <= len(ARMS):
        raise SystemExit("Choose 1, 2 or 3 decisions")
    try:
        # Resolve the checkout first. Its parent may have a Windows short name.
        # Nothing below this root may redirect the personal ledger elsewhere.
        root = root.resolve(strict=True)
        folder = root / ".ledger" / ("sample" if offline else "personal")
        if folder.resolve() != folder or (folder / ".git").exists():
            raise api.Stop("local folder only")
        ledger = api.Ledger(folder)
        if any(f.is_symlink() for f in folder.rglob("*")):
            raise api.Stop("invalid local folder")
        try:
            credentials = None if offline else settings(root / ".env")
        except (api.Stop, OSError, ValueError):
            raise SystemExit("A private trial requires a valid local .env and a confirmed free account. "
                             "See docs/add-a-model.md or run with --offline.") from None
        questions = requests()
        bind(ledger, questions)
        print("Fictional dry week / " + ("offline sample" if offline else "private experiment"))
        play(Trial(ledger, credentials), questions[:count])
    except (api.Stop, OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, RecursionError):
        raise SystemExit("Stopped. Check the private ledger, limits and settings. "
                         "Do not remove entries or retry a submitted request.") from None
