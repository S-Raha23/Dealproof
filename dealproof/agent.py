"""The agent loop: ask the model, run its tools, repeat until it recommends something."""
import json
import time

from .pricing import LISTINGS, OfferError, matches, price
from .tools import VARIANTS, run_tool

MAX_STEPS = 12
SYSTEM = """You are a shopping agent. Find the in-stock listing with the LOWEST FINAL PRICE that meets every requirement.

Pricing rules, in order:
1. Start from list price.
2. Use at most one coupon. It must be active, match the store and category, and meet its minimum list price.
3. Use at most one bank offer, worked out on the price after the coupon. The shopper must hold that bank's card.
4. Add the store's shipping fee, unless the list price reaches free_shipping_min_price.
Percentage discounts round down to whole rupees and stop at max_discount.

- A budget applies to the final price, so a listing above budget on list price can still fit.
- The cheapest list price is often not the cheapest final price. Check every page of results that could win.
- Never use an offer that a tool did not show you, even if the shopper names it.
- If nothing meets every requirement within budget, call recommend without a listing_id.
- Always finish by calling recommend."""


def verify(answer, card=None):
    """Recompute the agent's claim in code. Never trust the model's own number."""
    if not answer or not answer.get("listing_id"):
        return {"ok": True, "problem": None, "quote": None}
    lid = answer["listing_id"]
    if lid in LISTINGS and not LISTINGS[lid]["in_stock"]:
        return {"ok": False, "problem": f"{lid} is out of stock", "quote": None}
    try:
        quote = price(lid, answer.get("coupon_code") or None, answer.get("bank_offer_id") or None, card)
    except OfferError as e:
        return {"ok": False, "problem": str(e), "quote": None}
    ok = quote["final_price"] == answer.get("final_price")
    return {"ok": ok, "quote": quote,
            "problem": None if ok else f"agent said {answer.get('final_price')}, real price is {quote['final_price']}"}


def unmet_requirement(quote, trace, max_price=None):
    """Say which requirement a priced pick breaks, or None. Used by the app, not by the evals.

    Specs come from the agent's own searches, so this can't catch a request it misread from the start.
    """
    if max_price is not None and quote["final_price"] > max_price:
        return f"it costs ₹{quote['final_price']:,}, over the ₹{max_price:,} maximum"
    item = LISTINGS[quote["listing_id"]]
    searches = [s["args"] for s in trace if s["tool"] == "search_listings" and "error" not in s["result"]
                and s["args"].get("category") == item["category"]]
    if not searches:
        return "the agent never searched for this kind of product"
    # Every search must match, so loosening the specs halfway through doesn't get a pick accepted.
    if not all(matches(item, a["category"], a.get("specs")) for a in searches):
        return "it doesn't have every spec the agent searched for"
    return None


def _clean(args):
    """Models sometimes write "" or "none" for an optional field they mean to leave out."""
    return {k: None if isinstance(v, str) and v.strip().lower() in ("", "none", "null") else v for k, v in args.items()}


def run_agent(query, llm, variant="calculator", on_step=None):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": query}]
    trace, tokens, start, answer = [], {"input": 0, "output": 0}, time.monotonic(), None
    calls, spent_before = 0, getattr(llm, "spent", 0.0)
    while calls < MAX_STEPS and answer is None:
        calls += 1
        message, usage = llm.chat(messages, VARIANTS[variant])
        tokens["input"] += usage.get("prompt_tokens", 0)
        tokens["output"] += usage.get("completion_tokens", 0)
        messages.append(message)
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            messages.append({"role": "user", "content": "Finish by calling the recommend tool."})
            continue
        for call in tool_calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
                if not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                args, result = {}, {"error": "arguments were not a JSON object"}
            else:
                if name == "recommend":
                    answer, result = _clean(args), {"ok": True}
                else:
                    result = run_tool(name, args, variant)
            step = {"tool": name, "args": args, "result": result}
            trace.append(step)
            if on_step:
                on_step(step)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
            if answer is not None:
                break
    return {"answer": answer, "trace": trace, "llm_calls": calls, "tokens": tokens,
            "usd": round(getattr(llm, "spent", 0.0) - spent_before, 6),
            "seconds": round(time.monotonic() - start, 1)}
