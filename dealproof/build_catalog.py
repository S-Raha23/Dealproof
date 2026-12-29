"""Generate the frozen catalogue. All brands, stores and offers are fictional.

Run: python -m dealproof.build_catalog
The seed is fixed, so everyone gets the same 200 listings. If you change this
file, run `python -m evals.build_tasks` too, because the right answers change.
"""
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
STORES = {
    "BazaarNow": {"shipping_fee": 49, "free_shipping_min_price": 500},
    "KartKing": {"shipping_fee": 79, "free_shipping_min_price": 2000},
    "VoltHub": {"shipping_fee": 99, "free_shipping_min_price": 5000},
    "MetroMart": {"shipping_fee": 0, "free_shipping_min_price": 0},
}
BRANDS = ["Aurix", "Bolto", "Cindr", "Dhvani", "Evoq", "Fenwik", "Gamak", "Hexon"]
# category -> (low price, high price, function that makes the specs)
CATEGORIES = {
    "earbuds": (900, 6500, lambda r: {"battery_hours": r.choice([20, 28, 36, 45, 60]),
                                      "mic_rating": r.choice([2, 3, 4, 5]), "anc": r.random() < 0.5}),
    "headphones": (1500, 12000, lambda r: {"battery_hours": r.choice([25, 40, 50, 70]),
                                           "mic_rating": r.choice([2, 3, 4, 5]), "anc": r.random() < 0.5}),
    "smartwatch": (1500, 14000, lambda r: {"battery_days": r.choice([2, 5, 7, 10, 14]),
                                           "gps": r.random() < 0.5, "amoled": r.random() < 0.5}),
    "powerbank": (700, 4500, lambda r: {"capacity_mah": r.choice([10000, 20000, 27000]),
                                        "max_watts": r.choice([12, 22, 45, 65])}),
    "keyboard": (800, 9000, lambda r: {"wireless": r.random() < 0.6, "mechanical": r.random() < 0.5,
                                       "layout": r.choice(["full", "tkl", "75"])}),
}
COUPONS = [
    # active=False coupons are expired. They exist to catch agents that don't check.
    {"code": "SOUND300", "store": "BazaarNow", "categories": ["earbuds", "headphones"], "min_price": 1999, "flat": 300, "active": True},
    {"code": "BAZAAR10", "store": "BazaarNow", "categories": None, "min_price": 1000, "percent": 10, "max_discount": 400, "active": True},
    {"code": "FEST25", "store": "BazaarNow", "categories": None, "min_price": 500, "percent": 25, "max_discount": 2000, "active": False},
    {"code": "KING12", "store": "KartKing", "categories": None, "min_price": 2500, "percent": 12, "max_discount": 900, "active": True},
    {"code": "WATCH500", "store": "KartKing", "categories": ["smartwatch"], "min_price": 3999, "flat": 500, "active": True},
    {"code": "TYPE15", "store": "VoltHub", "categories": ["keyboard"], "min_price": 1500, "percent": 15, "max_discount": 750, "active": True},
    {"code": "VOLT200", "store": "VoltHub", "categories": None, "min_price": 1500, "flat": 200, "active": True},
    {"code": "METRO5", "store": "MetroMart", "categories": None, "min_price": 0, "percent": 5, "max_discount": 250, "active": True},
    {"code": "POWER150", "store": "MetroMart", "categories": ["powerbank"], "min_price": 1200, "flat": 150, "active": True},
]
BANK_OFFERS = [
    {"id": "BZ-HDFC", "store": "BazaarNow", "card": "HDFC", "min_amount": 1500, "percent": 10, "max_discount": 750},
    {"id": "KK-ICICI", "store": "KartKing", "card": "ICICI", "min_amount": 2000, "percent": 10, "max_discount": 1000},
    {"id": "KK-SBI", "store": "KartKing", "card": "SBI", "min_amount": 1000, "percent": 5, "max_discount": 300},
    {"id": "VH-HDFC", "store": "VoltHub", "card": "HDFC", "min_amount": 3000, "percent": 7, "max_discount": 500},
    {"id": "VH-AXIS", "store": "VoltHub", "card": "AXIS", "min_amount": 1000, "percent": 12, "max_discount": 600},
    {"id": "MM-SBI", "store": "MetroMart", "card": "SBI", "min_amount": 2500, "percent": 8, "max_discount": 600},
]


def build(seed=8):
    r = random.Random(seed)
    listings, n = [], 0
    for category, (low, high, specs) in CATEGORIES.items():
        for i in range(10):  # 5 categories x 10 products x 4 stores = 200 listings
            n += 1
            product = f"{BRANDS[i % len(BRANDS)]} {category.title()} {r.choice('ABCXZ')}{r.randint(10, 99)}"
            base, spec = r.randint(low, high), specs(r)
            for store in STORES:
                price = int(round(base * r.uniform(0.92, 1.12), -1)) - 1
                listings.append({"listing_id": f"P{n:02d}-{store[0]}", "product": product, "category": category,
                                 "store": store, "list_price": price, "in_stock": r.random() > 0.12, "specs": spec})
    return {"stores": STORES, "coupons": COUPONS, "bank_offers": BANK_OFFERS, "listings": listings}


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    catalog = build()
    (DATA / "catalog.json").write_text(json.dumps(catalog, indent=1), encoding="utf-8")
    print(f"Wrote {len(catalog['listings'])} listings")
