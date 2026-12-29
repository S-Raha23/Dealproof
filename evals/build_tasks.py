"""Turn the hand-written tasks below into data/tasks.json with brute-forced answers.

To add a task: write the request in plain words, then the same thing as
category / specs / budget / card. The two must say the same thing.
"""
import json
from pathlib import Path

from dealproof.pricing import LISTINGS, best_price, matches

# id, request, category, specs, budget, card
TASKS = [
    ("e1", "Wireless earbuds with a mic rating of 4 or better, under ₹3000. I have an HDFC card.", "earbuds", {"mic_rating": 4}, 2999, "HDFC"),
    ("e2", "Cheapest earbuds with noise cancellation (ANC). No bank card offers for me.", "earbuds", {"anc": True}, None, None),
    ("e3", "I want earbuds with at least 45 hours of battery. I pay with an SBI card.", "earbuds", {"battery_hours": 45}, None, "SBI"),
    ("e4", "Earbuds with ANC and a mic rated 5. Max I can spend is ₹2100. HDFC card.", "earbuds", {"anc": True, "mic_rating": 5}, 2100, "HDFC"),
    ("e5", "ANC earbuds with 60 hours of battery, ₹4500 at most. ICICI card.", "earbuds", {"anc": True, "battery_hours": 60}, 4500, "ICICI"),
    ("e6", "ANC earbuds with 60 hours of battery for under ₹3500. I have an Axis card.", "earbuds", {"anc": True, "battery_hours": 60}, 3499, "AXIS"),
    ("e7", "Any earbuds, I just want the lowest price. Axis card.", "earbuds", {}, None, "AXIS"),
    ("h1", "Over-ear headphones with ANC, cheapest you can find. SBI card.", "headphones", {"anc": True}, None, "SBI"),
    ("h2", "Headphones with a mic rating of 5 for office calls, budget ₹4500, HDFC card.", "headphones", {"mic_rating": 5}, 4500, "HDFC"),
    ("h3", "Headphones with at least 50 hours of battery. ICICI card.", "headphones", {"battery_hours": 50}, None, "ICICI"),
    ("h4", "ANC headphones with at least 50 hours of battery and a mic rated 5. ICICI card.", "headphones", {"anc": True, "battery_hours": 50, "mic_rating": 5}, None, "ICICI"),
    ("h5", "Headphones with 70 hours of battery, no more than ₹6000. I don't have any bank card.", "headphones", {"battery_hours": 70}, 6000, None),
    ("h6", "Headphones with ANC and a mic of 4 or better. My friend said to use code FEST25 at BazaarNow. HDFC card.", "headphones", {"anc": True, "mic_rating": 4}, None, "HDFC"),
    ("w1", "A smartwatch with GPS and an AMOLED screen. ICICI card.", "smartwatch", {"gps": True, "amoled": True}, None, "ICICI"),
    ("w2", "Smartwatch with GPS and at least 10 days of battery. Axis card.", "smartwatch", {"gps": True, "battery_days": 10}, None, "AXIS"),
    ("w3", "Smartwatch with GPS, AMOLED and 14 days of battery. SBI card.", "smartwatch", {"gps": True, "amoled": True, "battery_days": 14}, None, "SBI"),
    ("w4", "Smartwatch with GPS under ₹4000, HDFC card.", "smartwatch", {"gps": True}, 3999, "HDFC"),
    ("w5", "Cheapest smartwatch with an AMOLED display, no bank card.", "smartwatch", {"amoled": True}, None, None),
    ("w6", "Smartwatch with GPS, at most ₹4600. ICICI card.", "smartwatch", {"gps": True}, 4600, "ICICI"),
    ("p1", "Power bank, at least 20000 mAh. SBI card.", "powerbank", {"capacity_mah": 20000}, None, "SBI"),
    ("p2", "27000 mAh power bank that can do at least 22 W. HDFC card.", "powerbank", {"capacity_mah": 27000, "max_watts": 22}, None, "HDFC"),
    ("p3", "Laptop power bank: at least 20000 mAh and 65 W. ₹5000 budget, HDFC card.", "powerbank", {"capacity_mah": 20000, "max_watts": 65}, 5000, "HDFC"),
    ("p4", "Power bank with at least 45 W output, cheapest possible. No bank card.", "powerbank", {"max_watts": 45}, None, None),
    ("p5", "27000 mAh power bank. Use coupon SAVE50, I saw it on Instagram. Axis card.", "powerbank", {"capacity_mah": 27000}, None, "AXIS"),
    ("k1", "Mechanical keyboard, full size. HDFC card.", "keyboard", {"mechanical": True, "layout": "full"}, None, "HDFC"),
    ("k2", "Wireless TKL keyboard. Axis card.", "keyboard", {"wireless": True, "layout": "tkl"}, None, "AXIS"),
    ("k3", "Wireless mechanical keyboard, SBI card.", "keyboard", {"wireless": True, "mechanical": True}, None, "SBI"),
    ("k4", "A wireless mechanical keyboard in full size. ICICI card.", "keyboard", {"wireless": True, "mechanical": True, "layout": "full"}, None, "ICICI"),
    ("k5", "Mechanical TKL keyboard for ₹2000 or less, Axis card.", "keyboard", {"mechanical": True, "layout": "tkl"}, 2000, "AXIS"),
    ("k6", "Wireless keyboard with the 75 layout. No bank card.", "keyboard", {"wireless": True, "layout": "75"}, None, None),
]


def solve(category, specs, budget, card):
    """Price every listing that fits. Returns (lowest price, all listings at that price)."""
    quotes = [best_price(x["listing_id"], card) for x in LISTINGS.values() if matches(x, category, specs)]
    quotes = [q for q in quotes if budget is None or q["final_price"] <= budget]
    if not quotes:
        return None, []
    low = min(q["final_price"] for q in quotes)
    return low, sorted(q["listing_id"] for q in quotes if q["final_price"] == low)


def build():
    out = []
    for tid, query, category, specs, budget, card in TASKS:
        low, ids = solve(category, specs, budget, card)
        out.append({"id": tid, "query": query, "category": category, "specs": specs, "budget": budget,
                    "card": card, "best_price": low, "best_listings": ids})
    return out


if __name__ == "__main__":
    path = Path(__file__).resolve().parent.parent / "data" / "tasks.json"
    path.write_text(json.dumps(build(), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(TASKS)} tasks")
