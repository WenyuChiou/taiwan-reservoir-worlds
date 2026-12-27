"""One budget for question files and the optional HTTP adapter.

plan / budget                         read-only
claim QUESTION                        reserve & save BEFORE a manual dispatch
record QUESTION FILE                  import the minimal completion envelope
record-error QUESTION STATUS [CODE]   close a failed attempt, no repeat
check-key                             explicit integration check, not part of the demo

The first batch uses only question files. A detached ledger is for local tests.
"""
import datetime as dt
import hashlib
import http.client
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager

ROOT = pathlib.Path(__file__).resolve().parent.parent
DECISION_FORMAT = "decision_v3"
BUDGET = json.loads((ROOT / "config/ai_budget.json").read_text(encoding="utf-8"))


class Stop(Exception):
    """End this run and keep what is there. The next run goes on from the saved answers. Never catch it to try another model."""


class OverBudget(Stop):
    """All calls of this part are used. Only the owner of the project can raise the number."""


class DailyStop(Stop):
    """Enough for today. Go on after 00:00 UTC, 08:00 in Taipei."""


class Waiting(Stop):
    """The question lies in the outbox. Somebody who can reach the AI asks it, `record` stores the answer, then the run is started again."""


class CallFailed(Exception):
    """The model answered, but the answer cannot be used. This one decision counts as failed and the line goes on."""


def now():
    return dt.datetime.now(dt.timezone.utc)


def digest(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def validate(body):
    if body.get("model") != BUDGET["model"]:
        raise Stop("model does not match config/ai_budget.json")
    length = body.get("max_tokens")
    if type(length) is not int or not 0 < length <= BUDGET["max_output_tokens"]:
        raise Stop("invalid output token budget")
    if (BUDGET["stop_at_neurons_per_day"] > 5000 or BUDGET["calls_max"]["r1"] > 60
            or BUDGET["model"] != "@cf/openai/gpt-oss-120b"):
        raise Stop("unsupported budget or provider")


def neurons(usage):
    """Return None when usage cannot be trusted. Keep the reservation in that case."""
    if not isinstance(usage, dict):
        return None
    reported = usage.get("neurons")
    if reported is None:
        tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if not all(type(n) is int and 0 <= n <= 10**9 for n in tokens):
            return None
        prices = BUDGET["neurons_per_million_tokens"]
        reported = (tokens[0] * prices["input"] + tokens[1] * prices["output"]) / 1e6
    if type(reported) in (int, float) and 0 < reported <= 10**9 and math.isfinite(reported):
        return math.ceil(reported * 10000) / 10000
    return None


def worst_case(body):
    """Charge one token per UTF-8 byte including the schema, plus framing and all output."""
    prices = BUDGET["neurons_per_million_tokens"]
    size = len(json.dumps(body, ensure_ascii=False).encode("utf-8")) + 600
    return math.ceil((size * prices["input"] + body["max_tokens"] * prices["output"]) / 100) / 10000


def put_new(path, value):
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=1)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class Ledger:
    """A started attempt counts even after a crash. Completed entries are append-only."""

    def __init__(self, folder):
        self.dir = pathlib.Path(folder).resolve()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "ledger.jsonl"
        self._retired = None

    @property
    def shared(self):
        return (self.dir / ".git").exists()

    @contextmanager
    def exclusive(self):
        # OS lock released on process death. Never put the lock in a commit.
        base = self.dir / ".git"
        if base.is_dir():
            file = base / "reservoir.lock"
        elif base.exists():
            file = self.dir.parent / ("." + self.dir.name + ".lock")
        else:
            file = self.dir / ".lock"
        with file.open("a+b") as f:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def rows(self):
        last = {}
        if self.file.exists():
            for line in self.file.read_text("utf-8").splitlines():
                r = json.loads(line)
                n = r["neurons"]
                if type(n) not in (int, float) or not math.isfinite(n) or n < 0:
                    raise Stop("invalid accounting entry")
                prior = last.get(r["id"])
                if prior and (prior["status"] != "sent" or r["status"] == "sent" or any(
                        prior.get(k) != r.get(k) for k in ("key", "source", "at", "part", "decision_format"))):
                    raise Stop("inconsistent attempt history")
                last[r["id"]] = r
        return list(last.values())

    def write(self, row):
        with self.file.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def today(self, part=None):
        day = now().date().isoformat()
        return [r for r in self.rows() if part in (None, r["part"]) and
                (r["at"][:10] == day or r.get("received", "")[:10] == day or r["status"] == "sent")]

    def neurons_today(self):
        return math.fsum(r["neurons"] for r in self.today())

    def calls(self, part):
        month = now().isoformat()[:7]
        return sum(r["part"] == part and (not part.endswith("per_month") or
                   r["at"][:7] == month) for r in self.rows())

    def publisher(self):
        helper = pathlib.Path(os.environ.get("AI_LEDGER_SYNC", ""))
        if not helper.is_absolute() or helper.name != "safe_push.py" or not helper.is_file():
            raise Stop("missing approved ledger publisher")
        return helper

    def retired(self):
        """Permanently withdrawn drafts. They must be intact and can never be claimed."""
        if not self.shared:
            return frozenset()
        if self._retired is None:
            try:
                proc = subprocess.run([sys.executable, str(self.publisher()), "ledger", "--retired"],
                                      cwd=self.dir, capture_output=True, timeout=30)
                if proc.returncode:
                    raise Stop("cannot verify retired requests")
                policy = json.loads(proc.stdout)
                if (not isinstance(policy, dict) or policy.get("version") != 1
                        or not isinstance(policy.get("retired"), list)):
                    raise Stop("unrecognized retirement policy")
                ids = policy["retired"]
                if (not all(isinstance(i, str) and re.fullmatch("[0-9a-f]{64}", i) for i in ids)
                        or len(set(ids)) != len(ids) or len(ids) > BUDGET["calls_max"]["r1"]):
                    raise Stop("invalid retirement list")
                for i in ids:
                    self._read_question(i)
                if any(row.get("key") in ids for row in self.rows()):
                    raise Stop("attempt against a retired request")
            except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
                raise Stop("cannot read retired requests") from exc
            self._retired = frozenset(ids)
        return self._retired

    def remaining(self, part):
        """Attempts still possible, before reserving the dispatchable outbox."""
        if part == "r1":
            blocked = self.retired()
            if blocked and any(r.get("key") in blocked for r in self.rows()):
                raise Stop("attempt against a retired request")
        # Every started call counts, even a timeout or a missing receipt. An
        # archived draft cannot have a row and is never returned by open().
        return BUDGET["calls_max"][part] - self.calls(part)

    def question(self, key):
        if key in self.retired():
            raise Stop("request retired without dispatch")
        return self._read_question(key)

    def _read_question(self, key):
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise Stop("invalid question identifier")
        path = self.dir / "outbox" / (key + ".json")
        if not path.is_file() or path.is_symlink():
            raise Stop("question is not open")
        q = json.loads(path.read_text("utf-8"))
        if q.get("key") != key or digest(q["body"]) != key or q.get("part") != "r1":
            raise Stop("outbox entry does not match its request")
        validate(q["body"])
        return q

    def open(self):
        blocked = self.retired()
        entries = sorted((self.dir / "outbox").glob("*.json"))
        if not blocked.issubset(f.stem for f in entries):
            raise Stop("missing retired question")
        return [self.question(f.stem) for f in entries if f.stem not in blocked]

    def save(self):
        """The operator supplies the audited private-branch publisher, never a shell command."""
        if not self.shared:
            return
        helper = self.publisher()
        try:
            rc = subprocess.run([sys.executable, str(helper), "ledger", "--save"],
                                cwd=self.dir, capture_output=True, timeout=180).returncode
        except (OSError, subprocess.TimeoutExpired):
            rc = 1
        if rc:
            raise Stop("ledger was not confirmed remotely. Reconcile before dispatch")


def secrets(values=None):
    env = os.environ if values is None else values
    token, account = (env.get(k, "").strip() for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"))
    if not token or not account:
        raise Stop("missing: " + ", ".join(k for k, v in (("CLOUDFLARE_API_TOKEN", token), ("CLOUDFLARE_ACCOUNT_ID", account)) if not v) + ". Check the names of the two secrets")
    if not re.fullmatch(r"[0-9a-f]{32}", account):
        raise Stop("CLOUDFLARE_ACCOUNT_ID does not look like an account id (32 characters, 0-9 and a-f). Copy it again")
    if not re.fullmatch(r"[-A-Za-z0-9_=.]{1,512}", token):
        raise Stop("invalid token format")
    return token, account


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send_to_cloudflare(body, *, credentials=None):
    token, account = secrets(credentials)
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({})).open(req, timeout=120) as r:
            raw = r.read(1_000_001)
            if len(raw) > 1_000_000:
                return 0, {"error_codes": ["response_too_large"]}
            data = json.loads(raw)
            # Never retain a response reflecting an account field, even in JSON inside JSON.
            text = json.dumps(data, ensure_ascii=False)
            if isinstance(data, dict):
                for item in data.get("choices") or ():
                    if isinstance(item, dict) and isinstance(item.get("message"), dict):
                        answer = answer_only(item["message"].get("content"), body)
                        text += answer or ""
            if token in text or account in text:
                return 0, {"error_codes": ["unexpected_echo"]}
            return r.status, data
    except urllib.error.HTTPError as e:
        try:
            with e:
                codes = [x["code"] for x in json.loads(e.read(100_000)).get("errors", [])
                         if isinstance(x, dict) and type(x.get("code")) is int]
        except (OSError, http.client.HTTPException, ValueError, TypeError, AttributeError, RecursionError):
            codes = []
        return e.code, {"error_codes": codes}       # the address holds the account id, so it is never repeated in a message
    except (OSError, http.client.HTTPException, ValueError, RecursionError, TypeError) as e:
        return 0, {"error_codes": [type(e).__name__]}


def outbox(body):
    """Pass this as send= to ask without a key: nothing is sent, the question is laid out as a file."""
    raise AssertionError("ask() handles this one")


def clear_outbox(ledger):
    """Compatibility check. Never delete unanswered questions."""
    return ledger.open()


def check_truncations(rows):
    """Prior series and non-decision tasks still cost calls but have separate formats."""
    if sum(row["part"] == "r1" and row.get("decision_format") == DECISION_FORMAT
           and row.get("finish") == "length" for row in rows) >= 2:
        raise Stop("two truncated flat decisions. Stop this batch")


def check_budget(part, body, ledger, key, *, reserve_queue=True):
    rows = ledger.rows()
    if part == "r1":
        check_truncations(rows)
    if any(r["status"] == "wrong_model" for r in rows):
        raise Stop("the requested and returned models differ. Review the ledger")
    if any(r.get("allocation") for r in ledger.today()):
        raise DailyStop("the provider reported no free allocation left")
    if any(r["status"] == "sent" for r in rows):
        raise Stop("unfinished attempt. Import its answer or close it as a failure first")
    if part == "key":
        if len(ledger.today("key")) >= BUDGET["key_checks_per_day"]:
            raise DailyStop("enough key checks for today")
    elif ledger.remaining(part) <= 0:
        raise OverBudget(f"{part}: all calls used")
    cost = ledger.neurons_today() + worst_case(body)
    if cost > BUDGET["stop_at_neurons_per_day"]:
        raise DailyStop("daily stop. Resume after 00:00 UTC")
    if reserve_queue:
        others = [q for q in ledger.open() if q["key"] != key]
        if others and (
            (part != "key" and sum(q["part"] == part for q in others) >= ledger.remaining(part))
            or cost + math.fsum(worst_case(q["body"]) for q in others)
            > BUDGET["stop_at_neurons_per_day"]
        ):
            raise Waiting("open reservations use the remaining budget")


def begin(body, key, part, ledger, source):
    row = dict(id=f"{key[:12]}-{time.time_ns()}", key=key, part=part,
               at=now().isoformat(), status="sent", source=source,
               neurons=worst_case(body), test_only=source == "mock" or not ledger.shared)
    if part == "r1" and body.get("response_format", {}).get("json_schema", {}).get("name") == DECISION_FORMAT:
        row["decision_format"] = DECISION_FORMAT
    ledger.write(row)
    ledger.save()
    return row


def _claim(key, ledger):
    q = ledger.question(key)
    if any(r.get("key") == key for r in ledger.rows()):
        raise Stop("already claimed. Do not dispatch it again")
    check_budget(q["part"], q["body"], ledger, key, reserve_queue=False)
    return begin(q["body"], key, q["part"], ledger, "outbox")


def claim(key, ledger):
    """Only a successful, remotely confirmed claim permits one manual dispatch."""
    with ledger.exclusive():
        return _claim(key, ledger)


def matches(value, spec):
    """The exact JSON Schema subset used by the three request types."""
    kind = spec["type"]
    if isinstance(kind, list):
        return any(matches(value, {**spec, "type": t}) for t in kind)
    if kind == "object":
        return (isinstance(value, dict) and value.keys() == set(spec["required"])
                and all(matches(v, spec["properties"][k]) for k, v in value.items()))
    if kind == "array":
        return isinstance(value, list) and all(matches(x, spec["items"]) for x in value)
    if kind == "string":
        return (isinstance(value, str) and ("enum" not in spec or value in spec["enum"])
                and not re.search(r'(?i)</?(?:think|analysis|reasoning|scratchpad)|<\||'
                                  r'"(?:reasoning(?:_content)?|analysis|chain_of_thought)"\s*:', value))
    if kind == "number":
        return type(value) in (int, float) and math.isfinite(value)
    if kind == "null":
        return value is None
    return False


def answer_only(text, body):
    """Re-encode only schema fields. Neither malformed text nor auxiliary fields go to disk."""
    if not isinstance(text, str) or len(text) > 32000:
        return None
    fmt = body.get("response_format")
    if not fmt:
        return "OK" if text.strip() == "OK" else None
    try:
        value = json.loads(text)
        if matches(value, fmt["json_schema"]["schema"]):
            clean = json.dumps(value, allow_nan=False, ensure_ascii=False)
            clean.encode("utf-8")
            return clean
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        pass
    return None


def finish(row, data, status, body, ledger, *, elapsed=None, retry=False):
    """Close one attempt with a minimal allowlisted receipt, including on errors."""
    key = row["key"]
    row = dict(row, received=now().isoformat())
    if elapsed is not None:
        row["seconds"] = round(elapsed, 3)
    failed, content = "no complete answer", None
    data = data if isinstance(data, dict) else {}
    if status == 200:
        choices = data.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = choice.get("message")
        model = data.get("model")
        row["model_returned"] = model if isinstance(model, str) and re.fullmatch(
            r"[@A-Za-z0-9./_-]{1,100}", model) else None
        cost = neurons(data.get("usage"))
        row["usage_verified"] = cost is not None
        if cost is not None:
            row["neurons"] = cost
        if model != body["model"]:
            row["status"] = "wrong_model"
            ledger.write(row)
            ledger.save()
            raise Stop("the provider returned a different model")
        why = choice.get("finish_reason")
        row["finish"] = why if why in ("stop", "length", "content_filter", "refusal") else "other"
        invalid = False
        if isinstance(message, dict) and why == "stop" and not message.get("refusal"):
            content = answer_only(message.get("content"), body)
            invalid = content is None and bool(message.get("content"))
        if invalid:
            failed = "invalid format"
        elif row["finish"] in ("refusal", "content_filter"):
            failed = "refused"
        row["status"] = "ok" if content else "failed"
    else:
        codes = data.get("error_codes", [])
        row["status"] = f"http {status}"
        row["allocation"] = isinstance(codes, list) and 3036 in codes
        failed = "timeout" if status in (0, 408) else row["status"]
    result = {"content": content} if content else {"failed": failed}
    row["payload_sha256"] = digest(result)
    ledger.write(row)
    if not retry and (status == 200 or row["source"] != "mock"):
        put_new(ledger.dir / "answers" / (key + ".json"), {**row, **result})
        if row["source"] == "outbox":
            (ledger.dir / "outbox" / (key + ".json")).unlink()
    ledger.save()
    if row.get("allocation"):
        raise DailyStop("the provider reported no free allocation left")
    if failed == "invalid format":
        return "{}", dict(row, cached=False)
    if content:
        return content, dict(row, cached=False)
    if retry:
        return None
    if status != 200 and row["source"] != "outbox":
        raise Stop(f"transport failed ({status})")
    raise CallFailed(failed)


def record(key, data, ledger, *, status=200):
    """Only detached offline tests can import an answer without a prior claim."""
    if status == 200 and (not isinstance(data, dict) or not data.get("choices")):
        raise Stop("missing completion. Use record-error for a failed attempt")
    if type(status) is not int or status not in (0, 200) and not 400 <= status <= 599:
        raise Stop("invalid service status")
    with ledger.exclusive():
        q = ledger.question(key)
        row = next((r for r in ledger.rows() if r.get("key") == key), None)
        if row is None and not ledger.shared:
            row = _claim(key, ledger)
        if not row or row["status"] != "sent" or row["source"] != "outbox":
            raise Stop("no matching open claim")
        try:
            finish(row, data, status, q["body"], ledger)
        except CallFailed:
            pass
        # Save the terminal receipt first. A stop is never a reason to resend it.
        check_truncations(ledger.rows())


def cached(body, ledger):
    key = digest(body)
    path = ledger.dir / "answers" / (key + ".json")
    if not path.is_file():
        return None
    saved = json.loads(path.read_text("utf-8"))
    row = next((r for r in ledger.rows() if r.get("key") == key and r["id"] == saved.get("id")), None)
    payload = {k: saved[k] for k in ("content", "failed") if k in saved}
    if (not row or row.get("payload_sha256") != digest(payload) or row["status"] == "sent" or any(saved.get(k) != v for k, v in row.items())
            or (ledger.shared and (saved.get("test_only") is not False or saved.get("source") != "outbox"))):
        raise Stop("answer does not match a finished attempt")
    if saved.get("failed") == "invalid format":
        return "{}", dict(row, cached=True)
    if "content" not in saved:
        raise CallFailed(saved["failed"])
    return saved["content"], dict(row, cached=True)


def ask(body, part, ledger, send=send_to_cloudflare, sleep=time.sleep,
        attempts=BUDGET["attempts_per_question"], source=None, *, credentials=None):
    validate(body)
    route = "key" if send is send_to_cloudflare else "outbox" if send is outbox else "mock"
    if source not in (None, route) or (ledger.shared and route != "outbox"):
        raise Stop("shared ledgers accept only the outbox route")
    if credentials is not None and (part != "r2_per_month" or route != "key" or ledger.shared):
        raise Stop("explicit credentials are only for a detached personal trial")
    if part == "r1" and route == "key":
        raise Stop("first batch is outbox only")
    if route == "outbox" and part != "r1":
        raise Stop("unsupported outbox batch")
    key = digest(body)
    with ledger.exclusive():
        if key in ledger.retired():
            raise Stop("request retired without dispatch")
        answer = cached(body, ledger)
        if answer:
            return answer
        if route == "outbox" and any(r.get("key") == key for r in ledger.rows()):
            raise Stop("already dispatched. Reconcile before continuing")
        if route == "outbox":
            path = ledger.dir / "outbox" / (key + ".json")
            if path.exists():
                ledger.question(key)
            else:
                check_budget(part, body, ledger, key)
                put_new(path, dict(key=key, part=part, body=body))
            raise Waiting("question is in the outbox")
        if route == "key":
            if any(r.get("key") == key for r in ledger.rows()):
                raise Stop("previous transport attempt, do not repeat")
            secrets(credentials)
        # Only detached test doubles simulate transport retries.
        limit = min(BUDGET["attempts_per_question"], attempts) if route == "mock" else 1
        for attempt in range(limit):
            check_budget(part, body, ledger, key)
            row = begin(body, key, part, ledger, route)
            start = time.monotonic()
            status, data = (send(body, credentials=credentials) if credentials is not None else send(body))
            retry = attempt + 1 < limit and status in (0, 408, 429, 500, 502, 503, 504)
            retry = retry and 3036 not in data.get("error_codes", [])
            result = finish(row, data, status, body, ledger,
                            elapsed=time.monotonic() - start, retry=retry)
            if result:
                sleep(BUDGET["seconds_between_calls"])
                return result
            sleep(20)
    raise Stop("no attempts permitted")


def main(argv):
    what = argv[1] if len(argv) > 1 else "help"
    ledger = Ledger(os.environ.get("AI_LEDGER_DIR", ROOT / "data/ai"))
    if what in ("claim", "record", "record-error") and not ledger.shared:
        raise Stop("the CLI requires a shared ledger. No dispatch is authorized")
    if what == "check-key":
        body = {"model": BUDGET["model"], "messages": [{"role": "user", "content": "Answer with the single word OK."}], "max_tokens": 200, "reasoning_effort": "low"}
        body["messages"][0]["content"] += f" Check of {now().isoformat(timespec='seconds')}."
        try:
            _, meta = ask(body, "key", ledger)
        except (CallFailed, Stop) as e:
            print("FAILED:", e)
            return 1
        print(f"OK: the key works. Model {meta['model_returned']}, {meta['neurons']} neurons, {meta['seconds']} s. Free every day: {BUDGET['free_neurons_per_day']}. We stop at {BUDGET['stop_at_neurons_per_day']}.")
        return 0
    if what == "plan":
        from drought import plan_text
        print(plan_text())
        return 0
    if what == "claim":
        claim(argv[2], ledger)
        print("Recorded. Send this request only once.")
        return 0
    if what == "record-error":
        if int(argv[3]) == 200:
            raise Stop("use record for a completion")
        record(argv[2], {"error_codes": [int(n) for n in argv[4:]]}, ledger, status=int(argv[3]))
        return 0
    if what == "record":
        record(argv[2], json.loads(pathlib.Path(argv[3]).read_text(encoding="utf-8")), ledger)
        return 0
    if what == "budget":
        print(f"today {ledger.neurons_today():.0f} of {BUDGET['stop_at_neurons_per_day']} neurons")
        if ledger.shared:
            print(f"withdrawn, never dispatchable: {len(ledger.retired())} drafts, zero attempts")
        for part, cap in BUDGET["calls_max"].items():
            print(f"{part}: {ledger.calls(part)} of {cap} calls")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (Stop, CallFailed) as error:
        sys.exit(f"STOP: {error}")
    except (OSError, ValueError, IndexError, KeyError):
        sys.exit("STOP: check the input and ledger files")
