"""Web app. Run locally with: streamlit run app.py"""
import datetime
import os
from pathlib import Path

import streamlit as st

from dealproof.agent import run_agent, unmet_requirement, verify
from dealproof.llm import LLM, LLMError
from dealproof.pricing import LISTINGS

DAILY_USD, PER_SEARCH_USD, PER_SESSION = 0.10, 0.02, 5
CARDS = ["No bank card", "HDFC", "ICICI", "SBI", "AXIS"]
EXAMPLES = ["Earbuds with ANC and a mic rated 5, under ₹2100", "Smartwatch with GPS, at most ₹4600",
            "27000 mAh power bank. Use coupon SAVE50, I saw it on Instagram"]
LABELS = {"search_listings": "Searched listings", "get_offers": "Read store offers",
          "quote_prices": "Priced listings", "recommend": "Decided"}

st.set_page_config(page_title="DealProof", page_icon="🧾")
try:  # Streamlit Cloud keeps the key in its secrets
    for k in ("OPENAI_API_KEY", "LLM_MODEL", "LLM_PRICE_IN", "LLM_PRICE_OUT"):
        if k in st.secrets:
            os.environ[k] = str(st.secrets[k])
except FileNotFoundError:
    pass


@st.cache_resource
def meter():
    """Shared by all visitors. It resets if the app restarts, so also set a limit in your OpenAI account."""
    return {"day": None, "usd": 0.0}


st.title("DealProof")
st.write("A shopping agent that finds the lowest price after coupons, bank offers and shipping. "
         "Code then rechecks its answer.")
st.caption("Demo data: 200 listings with made-up brands, stores and offers.")
agent_tab, eval_tab = st.tabs(["Try it", "Eval results"])

with agent_tab:
    example = st.selectbox("Start from an example", EXAMPLES)
    with st.form("search"):
        query = st.text_area("What are you looking for?", example, max_chars=300)
        card = st.selectbox("Your bank card", CARDS)
        max_price = st.number_input("Maximum price in ₹, after offers and shipping (optional)", min_value=1, value=None, step=100,
                                    help="Code enforces a limit entered here. It can't enforce one typed only in the message.")
        go = st.form_submit_button("Find the best price", type="primary")
    if go and query.strip():
        m, today = meter(), datetime.date.today()
        if m["day"] != today:
            m.update(day=today, usd=0.0)
        used = st.session_state.get("used", 0)
        if m["usd"] >= DAILY_USD:
            st.warning("The demo has reached today's budget. The eval results are in the next tab.")
        elif used >= PER_SESSION:
            st.warning(f"The demo allows {PER_SESSION} searches per visit.")
        else:
            st.session_state["used"] = used + 1
            held = None if card == CARDS[0] else card
            llm, out = None, None
            with st.status("Working on it", expanded=True) as status:
                def show(step):
                    st.write(f"**{LABELS.get(step['tool'], step['tool'])}**")
                    if step["tool"] != "recommend":
                        st.json({"asked": step["args"], "got": step["result"]}, expanded=False)
                try:
                    llm = LLM(max_usd=PER_SEARCH_USD, retries=1)
                    request = f"{query.strip()}\nCard: {held or 'none, no bank offers'}"
                    if max_price is not None:
                        request += f"\nMaximum final price: ₹{max_price}"
                    out = run_agent(request, llm, on_step=show)
                    status.update(label="Finished", state="complete", expanded=False)
                except LLMError as e:
                    print("LLM error:", e)  # details go to the server log, not to visitors
                    status.update(label="Stopped", state="error")
                    st.error("The search couldn't finish. Please try again in a minute.")
                finally:
                    m["usd"] += llm.spent if llm else 0.0
            if out:
                answer, check = out["answer"], verify(out["answer"], held)
                unmet = unmet_requirement(check["quote"], out["trace"], max_price) if check["quote"] else None
                if answer is None:
                    st.warning("The agent ran out of steps without an answer.")
                elif not answer.get("listing_id"):
                    st.info(answer.get("reason") or "Nothing fits.")
                elif check["quote"] is None:
                    st.error(f"Rejected by the price check: {check['problem']}.")
                elif unmet:
                    st.error(f"Rejected by the requirements check: {unmet}.")
                else:
                    q, item = check["quote"], LISTINGS[answer["listing_id"]]
                    st.subheader(f"{item['product']} at {item['store']}")
                    st.metric("You pay", f"₹{q['final_price']:,}")
                    if check["ok"]:
                        st.success("Price checked by code.")
                    else:
                        st.warning(f"Corrected by the price check: {check['problem']}.")
                    st.caption("Code also checked it against the specs the agent searched for"
                               + (" and your maximum price." if max_price is not None else "."))
                    rows = [("List price", q["list_price"]), (f"Coupon {q['coupon_code'] or ''}", -q["coupon_discount"]),
                            (f"Bank offer {q['bank_offer_id'] or ''}", -q["bank_discount"]), ("Shipping", q["shipping"])]
                    st.table({"Item": [a for a, _ in rows], "₹": [f"{b:,}" for _, b in rows]})
                    st.write(answer.get("reason") or "")
                st.caption(f"{out['llm_calls']} model calls, {out['seconds']} s, about ${out['usd']:.4f}")

with eval_tab:
    report = Path(__file__).parent / "results" / "REPORT.md"
    if report.exists():
        st.markdown(report.read_text(encoding="utf-8").replace("$", "\\$"))
    else:
        st.info("No eval results yet.")
