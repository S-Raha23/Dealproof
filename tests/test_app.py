import json

from streamlit.testing.v1 import AppTest

import dealproof.llm as llm_mod


def run_app(monkeypatch, answer, specs=None, max_price=None):
    seen = []

    class FakeLLM:
        def __init__(self, **kw):
            self.spent = 0.0

        def chat(self, messages, tools):
            self.spent += 0.001
            seen.append(messages[1]["content"])
            name, args = ("search_listings", {"category": "earbuds", "specs": specs or {}}) if len(seen) == 1 else ("recommend", answer)
            return {"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": {
                "name": name, "arguments": json.dumps(args)}}]}, {}
    monkeypatch.setattr(llm_mod, "LLM", FakeLLM)
    app = AppTest.from_file("../app.py", default_timeout=20).run()
    app.selectbox[1].select("HDFC")
    if max_price is not None:
        app.number_input[0].set_value(max_price)
    app.button[0].click().run()
    assert not app.exception
    assert ("Maximum final price" in seen[0]) == (max_price is not None)
    return app


GOOD = {"listing_id": "P10-B", "coupon_code": "SOUND300", "bank_offer_id": "BZ-HDFC", "final_price": 1719, "reason": "Cheapest."}


def test_good_answer(monkeypatch):
    app = run_app(monkeypatch, GOOD)
    assert app.metric[0].value == "₹1,719" and "Price checked" in app.success[0].value


def test_wrong_price_is_corrected(monkeypatch):
    app = run_app(monkeypatch, {**GOOD, "final_price": 999})
    assert app.metric[0].value == "₹1,719" and "Corrected" in app.warning[0].value


def test_fake_coupon_is_rejected(monkeypatch):
    app = run_app(monkeypatch, {**GOOD, "coupon_code": "SAVE50"})
    assert not app.metric and "does not exist" in app.error[0].value


def test_budget_is_enforced(monkeypatch):
    app = run_app(monkeypatch, GOOD, max_price=1718)
    assert not app.metric and "over the ₹1,718 maximum" in app.error[0].value


def test_exact_budget_is_allowed(monkeypatch):
    assert run_app(monkeypatch, GOOD, max_price=1719).metric[0].value == "₹1,719"


def test_missing_spec_is_rejected(monkeypatch):
    app = run_app(monkeypatch, GOOD, specs={"battery_hours": 60})  # P10-B has 36
    assert not app.metric and "every spec" in app.error[0].value


def test_nothing_fits(monkeypatch):
    app = run_app(monkeypatch, {"reason": "Nothing fits."})
    assert app.info[0].value == "Nothing fits."
