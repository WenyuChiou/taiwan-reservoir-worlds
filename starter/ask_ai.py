"""The only door to a real AI in this project. It asks Cloudflare Workers AI and refuses to go over the budget.

  python starter/ask_ai.py check-key      one tiny real call: does the key work, what did it cost
  python starter/ask_ai.py plan           how many calls release 1 needs, no call is made
  python starter/ask_ai.py record KEY FILE    store the answer to a question from the outbox
  python starter/ask_ai.py budget         what the ledger says was used today and in each release

Two roads. Without a key: pass send=outbox, the questions become files, somebody who can reach the model asks them, `record` stores the answers.
With a key: two environment variables, on a GitHub runner only, CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID. They are never printed or written to a file. Standard library only.
"""
import datetime as dt, hashlib, http.client, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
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


def neurons(usage):
    """Cloudflare sends the number itself. If it ever stops, count it from the tokens."""
    if usage.get("neurons") is not None:
        return float(usage["neurons"])
    p = BUDGET["neurons_per_million_tokens"]
    return (usage.get("prompt_tokens", 0) * p["input"] + usage.get("completion_tokens", 0) * p["output"]) / 1e6


def worst_case(body):
    """Neurons if the answer uses every token it may use. One character is counted as one token, which is too much on purpose."""
    p = BUDGET["neurons_per_million_tokens"]
    size = sum(len(m["content"]) for m in body["messages"]) + 600
    return (size * p["input"] + body["max_tokens"] * p["output"]) / 1e6


class Ledger:
    """One line for each attempt, written BEFORE the call and closed after it. A crash can therefore only over-count."""

    def __init__(self, folder):
        self.dir = pathlib.Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "ledger.jsonl"

    def rows(self):
        last = {}
        if self.file.exists():
            for line in self.file.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                last[r["id"]] = r
        return list(last.values())

    def write(self, row):
        with self.file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def today(self, part=None):
        d = now().date().isoformat()
        return [r for r in self.rows() if r["at"][:10] == d and part in (None, r["part"])]

    def neurons_today(self):
        return sum(r["neurons"] for r in self.today())

    def calls(self, part):
        month = now().isoformat()[:7]
        return sum(r["part"] == part and (not part.endswith("per_month") or r["at"][:7] == month) for r in self.rows())

    def save(self):
        """On a runner the folder is a clone of the branch ai-ledger. Push after every call, so that the limits hold across runs."""
        if not (self.dir / ".git").exists():
            return
        git = ["git", "-C", str(self.dir), "-c", "user.name=ai-ledger", "-c", "user.email=ai-ledger@users.noreply.github.com"]
        for cmd in (["add", "-A"], ["commit", "-qm", "ledger"], ["push", "-q", "origin", "HEAD:ai-ledger"]):
            if cmd[0] == "commit" and not subprocess.run(git + ["diff", "--cached", "--quiet"], capture_output=True).returncode:
                continue                                           # nothing new to commit
            if subprocess.run(git + cmd, capture_output=True).returncode:
                raise Stop(f"the ledger could not be saved (git {cmd[0]}), so no further call is made")


def secrets():
    token, account = (os.environ.get(k, "").strip() for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"))
    if not token or not account:
        raise Stop("missing: " + ", ".join(k for k, v in (("CLOUDFLARE_API_TOKEN", token), ("CLOUDFLARE_ACCOUNT_ID", account)) if not v) + ". Check the names of the two secrets")
    if not re.fullmatch(r"[0-9a-f]{32}", account):
        raise Stop("CLOUDFLARE_ACCOUNT_ID does not look like an account id (32 characters, 0-9 and a-f). Copy it again")
    return token, account


def send_to_cloudflare(body):
    token, account = secrets()
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            codes = [x.get("code") for x in json.loads(e.read()).get("errors", [])]
        except (ValueError, AttributeError):
            codes = []
        return e.code, {"error_codes": codes}       # the address holds the account id, so it is never repeated in a message
    except (OSError, http.client.HTTPException, ValueError) as e:
        return 0, {"error_codes": [type(e).__name__]}


def outbox(body):
    """Pass this as send= to ask without a key: nothing is sent, the question is laid out as a file."""
    raise AssertionError("ask() handles this one")


def record(key, data, ledger):
    """Stores an answer that came back by the outbox road, in the same ledger. The limits were checked when the question was laid out, and the answer is already used up, so it is always kept."""
    if not isinstance(data, dict) or not data.get("choices"):
        raise Stop("this is an error, not an answer: nothing is recorded and the question stays open. On code 3036 stop until 00:00 UTC")
    f = ledger.dir / "outbox" / f"{key}.json"
    q = json.loads(f.read_text(encoding="utf-8"))
    try:
        ask(q["body"], q["part"], ledger, send=lambda b: (200, data), sleep=lambda s: None, attempts=1, source="outbox")
    except CallFailed:
        pass                                                       # kept as a failed decision
    f.unlink()
    ledger.save()


def clear_outbox(ledger):
    """At the start of every round: a question that is no longer asked must not stay open."""
    for f in (ledger.dir / "outbox").glob("*.json"):
        f.unlink()


def ask(body, part, ledger, send=send_to_cloudflare, sleep=time.sleep, attempts=BUDGET["attempts_per_question"], source=None):
    """Returns (content, meta). The same question is never paid for twice, also not after a restart."""
    if body["model"] != BUDGET["model"]:
        raise Stop("this model is not in config/ai_budget.json")
    source = source or ("key" if send is send_to_cloudflare else "outbox" if send is outbox else "mock")
    if source == "mock" and (ledger.dir / ".git").exists():
        raise Stop("a made-up answer may not go into the real ledger. Use a temporary folder for AI_LEDGER_DIR")
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    saved = ledger.dir / "answers" / f"{key}.json"
    if saved.exists():
        a = json.loads(saved.read_text(encoding="utf-8"))
        if "content" not in a:
            raise CallFailed(a["failed"])
        return a["content"], {"cached": True, "key": key}

    def keep(what, row):
        saved.parent.mkdir(exist_ok=True)
        saved.write_text(json.dumps({**what, **{k: row[k] for k in ("at", "model_returned", "neurons", "seconds", "source")}}, ensure_ascii=False), encoding="utf-8")
        ledger.save()

    if send is send_to_cloudflare:
        secrets()                                                  # a missing key is not a call
    here = ledger.dir / "outbox"
    others = [f for f in here.glob("*.json") if f.stem != key] if send is outbox else []
    paid = source == "outbox" and send is not outbox               # record(): laid out inside the limits, already answered
    for attempt in range(1, attempts + 1):
        if paid:
            pass
        elif part == "key":
            if len(ledger.today("key")) >= BUDGET["key_checks_per_day"]:
                raise DailyStop("enough key checks for today")
        elif ledger.calls(part) >= BUDGET["calls_max"][part]:
            raise OverBudget(f"{part}: all {BUDGET['calls_max'][part]} calls are used")
        elif others and (ledger.calls(part) + len(others) >= BUDGET["calls_max"][part] or ledger.neurons_today() + worst_case(body) * (len(others) + 1) > BUDGET["stop_at_neurons_per_day"]):
            raise Waiting("as many questions lie in the outbox as may still be asked")
        if not paid and ledger.neurons_today() + worst_case(body) > BUDGET["stop_at_neurons_per_day"]:
            raise DailyStop("the daily stop is reached, go on after 00:00 UTC (08:00 in Taipei)")
        if send is outbox:
            here.mkdir(exist_ok=True)
            (here / f"{key}.json").write_text(json.dumps({"key": key, "part": part, "body": body}, ensure_ascii=False, indent=1), encoding="utf-8")
            raise Waiting("the question is in the outbox")
        row = {"id": f"{key[:12]}-{attempt}-{time.time_ns()}", "part": part, "at": now().isoformat(timespec="seconds"), "status": "sent", "source": source, "neurons": round(worst_case(body), 2)}
        ledger.write(row)
        start = time.monotonic()
        status, data = send(body)
        row["seconds"] = round(time.monotonic() - start, 1)
        last = attempt == attempts
        if status == 200:
            choice = (data.get("choices") or [{}])[0]
            row.update(status="ok", neurons=round(neurons(data.get("usage") or {}), 2) or row["neurons"], model_returned=data.get("model"), finish=choice.get("finish_reason"))
            ledger.write(row)
            if row["model_returned"] != body["model"]:
                ledger.save()
                raise Stop(f"the host answered with another model: {row['model_returned']}. The answer is not used. The owner decides what happens next")
            content = (choice.get("message") or {}).get("content") or ""      # raw reasoning also comes back: dropped here, never stored
            if choice.get("finish_reason") == "stop" and content:
                keep({"content": content}, row)
                sleep(BUDGET["seconds_between_calls"])
                return content, {"cached": False, "key": key, **row}
            if last:
                keep({"failed": "no complete answer"}, row)
                raise CallFailed("no complete answer")
            ledger.save()
        else:
            codes = data.get("error_codes", [])
            row.update(status=f"http {status} {codes}")
            if 400 <= status < 500 and status != 408:
                row["neurons"] = 0
            ledger.write(row)
            ledger.save()
            if 3036 in codes:
                raise DailyStop("Cloudflare says that the free allocation of today is used up")
            if status in (401, 403):
                raise Stop(f"Cloudflare does not accept the key ({status} {codes}). Make a new one")
            if status in (400, 404, 410, 413):
                raise Stop(f"Cloudflare answered {status} {codes}. Asking again would not help")
            if last:
                raise Stop(f"Cloudflare is not answering ({status} {codes}). Start this workflow again later, it goes on from here")
        sleep(20)


def main(argv):
    what = argv[1] if len(argv) > 1 else "help"
    ledger = Ledger(os.environ.get("AI_LEDGER_DIR", ROOT / "data/ai"))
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
    if what == "record":
        record(argv[2], json.loads(pathlib.Path(argv[3]).read_text(encoding="utf-8")), ledger)
        return 0
    if what == "budget":
        print(f"today {ledger.neurons_today():.0f} of {BUDGET['stop_at_neurons_per_day']} neurons")
        for part, cap in BUDGET["calls_max"].items():
            print(f"{part}: {ledger.calls(part)} of {cap} calls")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
