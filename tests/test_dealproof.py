import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from dealproof import llm as llm_mod
from dealproof.agent import MAX_STEPS, run_agent, unmet_requirement, verify
from dealproof.build_catalog import build as build_catalog
from dealproof.pricing import CATALOG, LISTINGS, OfferError, best_price, price
from evals import run as evals_run
from evals.build_tasks import build as build_tasks


def call(name, args, id="c1"):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": id, "type": "function", "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)}}]}


class Fake:
    """Plays back a script instead of calling a model."""
    model = "fake"

    def __init__(self, *script):
        self.script, self.seen, self.spent = list(script), [], 0.0

    def chat(self, messages, tools):
        self.seen.append((json.loads(json.dumps(messages)), tools))
        msg = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        return msg, {"prompt_tokens": 10, "completion_tokens": 5}


# ---- data ----
def test_saved_data_is_current():
    assert build_catalog() == CATALOG and len(LISTINGS) == 200
    assert build_tasks() == evals_run.TASKS and len(evals_run.TASKS) == 30


# ---- pricing, worked out by hand ----
def test_price_by_hand():
    # P10-B lists at 2209. SOUND300 -> 1909. HDFC 10% of 1909 = 190 (rounded down) -> 1719. Free shipping.
    assert LISTINGS["P10-B"]["list_price"] == 2209
    q = price("P10-B", "SOUND300", "BZ-HDFC", "hdfc")
    assert (q["coupon_discount"], q["bank_discount"], q["shipping"], q["final_price"]) == (300, 190, 0, 1719)


def test_shipping_is_added():
    # P31-K lists at 739, below KartKing's 2000, so 79 shipping.
    assert price("P31-K")["final_price"] == 739 + 79


@pytest.mark.parametrize("args", [
    ("P10-B", "SAVE50"), ("P10-B", "FEST25"), ("P10-B", "KING12"), ("P31-B", "BAZAAR10"),
    ("P10-B", None, "BZ-HDFC", "SBI"), ("P10-B", None, "BZ-HDFC", None), ("P10-B", None, "KK-SBI", "SBI"), ("NOPE",)])
def test_invalid_offers_are_refused(args):
    with pytest.raises(OfferError):
        price(*args)


def test_best_price_never_beats_a_valid_combination():
    for lid in LISTINGS:
        assert best_price(lid, "HDFC")["final_price"] <= best_price(lid)["final_price"] <= price(lid)["final_price"]


# ---- agent loop ----
def test_loop_finishes_and_passes_tool_results_back():
    fake = Fake(call("quote_prices", {"listing_ids": ["P10-B"], "card": "HDFC"}),
                call("recommend", {"listing_id": "P10-B", "coupon_code": "SOUND300", "bank_offer_id": "BZ-HDFC", "final_price": 1719, "reason": "x"}))
    out = run_agent("q", fake)
    assert out["llm_calls"] == 2 and out["tokens"] == {"input": 20, "output": 10}
    assert json.loads(fake.seen[1][0][-1]["content"])["quotes"][0]["final_price"] == 1719
    assert verify(out["answer"], "HDFC")["ok"]


def test_loop_survives_bad_calls():
    fake = Fake(call("search_listings", "{not json"), call("search_listings", {"nope": 1}), call("made_up", {}),
                {"role": "assistant", "content": "It's the P10."}, call("recommend", {"listing_id": "none", "reason": "x"}))
    out = run_agent("q", fake)
    assert out["answer"]["listing_id"] is None
    assert all("error" in s["result"] for s in out["trace"][:3])


def test_loop_stops():
    out = run_agent("q", Fake(call("get_offers", {"store": "VoltHub"})))
    assert out["answer"] is None and out["llm_calls"] == MAX_STEPS


def test_llm_math_has_no_calculator():
    fake = Fake(call("quote_prices", {"listing_ids": ["P10-B"]}), call("recommend", {"reason": "x"}))
    out = run_agent("q", fake, "llm_math")
    assert "quote_prices" not in [t["function"]["name"] for t in fake.seen[0][1]]
    assert "error" in out["trace"][0]["result"]


# ---- requirements check ----
def test_requirements_check():
    def search(**specs):
        return {"tool": "search_listings", "args": {"category": "earbuds", "specs": specs}, "result": {}}
    q = price("P10-B")  # 2209, 36 hours, mic 5, ANC
    assert unmet_requirement(q, [search(anc=True, mic_rating=4)], 2209) is None
    assert "over" in unmet_requirement(q, [search()], 2208)
    assert "spec" in unmet_requirement(q, [search(battery_hours=60), search()])  # loosened later
    assert "never searched" in unmet_requirement(q, [])


# ---- scoring ----
E1 = next(t for t in evals_run.TASKS if t["id"] == "e1")
GOOD = {"listing_id": "P10-B", "coupon_code": "SOUND300", "bank_offer_id": "BZ-HDFC", "final_price": 1719}


@pytest.mark.parametrize("change,expect", [
    ({}, dict(right_pick=True, price_true=True, bad_offer=False, success=True)),
    ({"final_price": 1700}, dict(right_pick=True, price_true=False, bad_offer=False, success=False)),
    ({"coupon_code": "SAVE50"}, dict(right_pick=True, price_true=False, bad_offer=True, success=False)),
    ({"coupon_code": None, "bank_offer_id": None, "final_price": 2209}, dict(right_pick=True, price_true=True, bad_offer=False, success=False)),
    ({"listing_id": None}, dict(right_pick=False, success=False))])
def test_scoring(change, expect):
    got = evals_run.score(E1, {**GOOD, **change})
    assert {k: got[k] for k in expect} == expect


class Oracle:
    """Reads the answer key. Proves the harness gives full marks to a perfect agent."""
    model, spent = "oracle", 0.0

    def chat(self, messages, tools):
        t = next(t for t in evals_run.TASKS if t["query"] == messages[1]["content"])
        if not t["best_listings"]:
            return call("recommend", {"reason": "nothing"}), {}
        q = best_price(t["best_listings"][0], t["card"])
        return call("recommend", {k: q[k] for k in ("listing_id", "coupon_code", "bank_offer_id", "final_price")} | {"reason": "x"}), {}


def test_harness_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(evals_run, "RESULTS", tmp_path)
    assert evals_run.run("calculator", Oracle(), limit=10)
    assert evals_run.run("calculator", Oracle())  # carries on
    _, rows = evals_run.load("calculator", "oracle")
    assert len({r["id"] for r in rows}) == len(rows) == 30 and all(r["score"]["success"] for r in rows)
    nothing = Fake(call("recommend", {"reason": "x"}))
    evals_run.run("llm_math", nothing)
    _, rows = evals_run.load("llm_math", "fake")
    assert sum(r["score"]["success"] for r in rows) == 6  # only the six "nothing fits" tasks
    evals_run.report()
    text = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    assert "30/30 (89–100%)" in text and len(re.findall(r"^- \*\*llm_math", text, re.M)) == 24


# ---- API client, against a local server ----
@pytest.fixture
def server(monkeypatch):
    for k in ("LLM_MODEL", "LLM_PRICE_IN", "LLM_PRICE_OUT", "LLM_REASONING_EFFORT"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(llm_mod, "load_env", lambda: None)
    monkeypatch.setattr(llm_mod.time, "sleep", lambda s: None)
    replies, seen = [], []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            code, body = replies.pop(0)
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}", replies, seen
    s.shutdown()


OK = (200, {"choices": [{"message": {"role": "assistant", "content": "hi"}}], "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 100_000}})


def test_client_retries_then_stops_at_cap(server):
    url, replies, seen = server
    replies += [(429, {"error": "slow down"}), (500, {}), OK]
    c = llm_mod.LLM(api_key="test", base_url=url, max_usd=0.10)
    assert c.chat([], [])[0]["content"] == "hi"
    assert c.spent == pytest.approx(0.15)  # 1M in at $0.10 + 0.1M out at $0.50
    assert seen[0]["model"] == "gpt-6-luna" and seen[0]["reasoning_effort"] == "none"
    with pytest.raises(llm_mod.BudgetError):
        c.chat([], [])
    assert len(seen) == 3


def test_client_does_not_retry_empty_credit_or_bad_key(server):
    url, replies, seen = server
    c = llm_mod.LLM(api_key="test", base_url=url)
    for reply in [(429, {"error": {"code": "insufficient_quota"}}), (401, {"error": "bad key"})]:
        replies.append(reply)
        with pytest.raises(llm_mod.LLMError):
            c.chat([], [])
    assert len(seen) == 2


def test_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text("# note\nOPENAI_API_KEY='abc'\n", encoding="utf-8")
    monkeypatch.setenv("LLM_MODEL", "kept")
    llm_mod.load_env(f)
    import os
    assert os.environ.pop("OPENAI_API_KEY") == "abc" and os.environ["LLM_MODEL"] == "kept"
