"""The one place that calls a provider. One HTTPS request for one question, with the standard library, under a cap.

Before each request the worst it could cost is added to what was spent, and a request that could pass the cap is not sent.
The worst case counts one token for every byte sent, which is more than a request can hold, and the most tokens it may
answer with. Thinking is asked off. Cached tokens are never used here, and a response that reports any stops the run.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

URL = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"
MOST_OUT = 200                                 # tokens an answer may take. The form asked for needs far fewer
TRIES = 3                                      # one request and two more, for a fault that is the network's or the provider's
AGAIN = (408, 429, 500, 502, 503, 504, 529)
PRICES = json.loads((Path(__file__).resolve().parent / "prices.json").read_text(encoding="utf-8"))


class Stop(RuntimeError):
    """Why a run goes no further. Nothing is sent after it."""


def post(url: str, headers: dict, body: bytes, timeout: int) -> tuple[int, dict, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()
    except (urllib.error.URLError, TimeoutError) as error:
        return 0, {}, str(error).encode()


def rates(model: str, day: str) -> dict:
    """The prices of a model on a day, or a stop. A model that is not in the price file is never called."""
    found = PRICES["models"].get(model)
    if not found:
        raise Stop(f"{model} is not in the price file, so its cost cannot be capped")
    if day < found["valid_from"]:
        raise Stop(f"the price of {model} is not known for {day}")
    return found


@dataclass
class Client:
    model: str
    key: str
    cap: float                                 # USD for the whole run
    day: str
    most_calls: int
    send: object = post                        # (url, headers, body, timeout) -> (status, headers, body). A test passes its own
    timeout: int = 60
    spent: float = 0.0
    calls: int = 0
    reported: set = field(default_factory=set)
    last: dict = field(default_factory=dict)   # tokens, cost and the provider's id of the last request

    def worst(self, body: bytes) -> float:
        rate = rates(self.model, self.day)
        return (len(body) * rate["input"] + MOST_OUT * rate["output"]) / 1_000_000

    def __call__(self, instructions: str, request: str) -> str:
        rate = rates(self.model, self.day)
        body = json.dumps({"model": self.model, "max_tokens": MOST_OUT, "system": instructions, "thinking": {"type": "disabled"},
                           "messages": [{"role": "user", "content": request}]}, ensure_ascii=False).encode()
        if len(body) > rate.get("most_prompt_tokens", 10**9):
            raise Stop("the request is longer than the prices in the file cover")
        headers = {"x-api-key": self.key, "anthropic-version": VERSION, "content-type": "application/json"}
        for attempt in range(TRIES):
            if self.calls >= self.most_calls:
                raise Stop(f"the run has made its {self.most_calls} requests")
            if self.spent + self.worst(body) > self.cap:
                raise Stop(f"the next request could pass the cap of {self.cap:.2f} USD")
            self.calls += 1
            status, _, raw = self.send(URL, headers, body, self.timeout)
            if status == 200:
                break
            if status not in AGAIN and status != 0:
                raise Stop(f"the provider answered {status}: {raw[:200].decode('utf-8', 'replace')}")
            self.spent += self.worst(body)                      # what a failed request cost is not known, so the worst is counted
        else:
            raise Stop(f"no answer after {TRIES} requests, the last one {status}")
        got = json.loads(raw)
        usage = got.get("usage", {})
        if usage.get("cache_creation_input_tokens") or usage.get("cache_read_input_tokens"):
            raise Stop("the provider reports cached tokens, which this run has no price for")
        tokens_in, tokens_out = int(usage["input_tokens"]), int(usage["output_tokens"])
        cost = (tokens_in * rate["input"] + tokens_out * rate["output"]) / 1_000_000
        self.spent += cost
        self.reported.add(str(got.get("model", "")))
        self.last = {"tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": round(cost, 6), "request_id": str(got.get("id", "")),
                     "stop_reason": str(got.get("stop_reason", "")), "tries": attempt + 1}
        if got.get("stop_reason") not in ("end_turn", "stop_sequence"):
            return ""                                           # cut short or refused: nothing to read, and the entry says why
        return "".join(part.get("text", "") for part in got.get("content", []) if part.get("type") == "text")
