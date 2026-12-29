"""Tools the model can call. Bad arguments come back as {"error": ...} so it can recover."""
from .pricing import BANK_OFFERS, CATALOG, COUPONS, LISTINGS, OfferError, best_price, matches

PAGE = 8


def _fn(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": required}}}


SEARCH = _fn("search_listings",
    f"Find in-stock listings, cheapest LIST price first, {PAGE} per page. List price is before offers and shipping.",
    {"category": {"type": "string", "enum": sorted({x["category"] for x in LISTINGS.values()})},
     "specs": {"type": "object", "description": "Only specs the shopper asked for. Numbers are minimums. Keys: "
               "earbuds/headphones: battery_hours, mic_rating (1-5), anc; smartwatch: battery_days, gps, amoled; "
               "powerbank: capacity_mah, max_watts; keyboard: wireless, mechanical, layout (full|tkl|75).",
               "properties": {"battery_hours": {"type": "number"}, "mic_rating": {"type": "number"}, "anc": {"type": "boolean"},
                              "battery_days": {"type": "number"}, "gps": {"type": "boolean"}, "amoled": {"type": "boolean"},
                              "capacity_mah": {"type": "number"}, "max_watts": {"type": "number"},
                              "wireless": {"type": "boolean"}, "mechanical": {"type": "boolean"},
                              "layout": {"type": "string", "enum": ["full", "tkl", "75"]}}},
     "page": {"type": "integer", "description": "Starts at 1"}}, ["category"])
OFFERS = _fn("get_offers", "All coupons, bank offers and shipping rules for one store.",
    {"store": {"type": "string", "enum": list(CATALOG["stores"])}}, ["store"])
QUOTE = _fn("quote_prices",
    "Exact cheapest final price for up to 10 listings, with the best valid coupon and bank offer already applied.",
    {"listing_ids": {"type": "array", "items": {"type": "string"}},
     "card": {"type": "string", "description": "Shopper's bank, e.g. HDFC. Leave out if they didn't name one."}}, ["listing_ids"])
RECOMMEND = _fn("recommend", "Give the final answer and finish. Leave listing_id out if nothing fits.",
    {"listing_id": {"type": "string"}, "coupon_code": {"type": "string"}, "bank_offer_id": {"type": "string"},
     "final_price": {"type": "integer", "description": "Rupees, after offers and shipping"},
     "reason": {"type": "string", "description": "Two short sentences for the shopper"}}, ["reason"])

# The experiment: the same agent with and without a pricing tool.
VARIANTS = {"calculator": [SEARCH, OFFERS, QUOTE, RECOMMEND], "llm_math": [SEARCH, OFFERS, RECOMMEND]}


def search_listings(category, specs=None, page=1):
    found = sorted((x for x in LISTINGS.values() if matches(x, category, specs)),
                   key=lambda x: (x["list_price"], x["listing_id"]))
    page = max(1, int(page))
    return {"total": len(found), "page": page, "pages": -(-len(found) // PAGE),
            "listings": [{k: x[k] for k in ("listing_id", "product", "store", "list_price", "specs")}
                         for x in found[(page - 1) * PAGE:page * PAGE]]}


def get_offers(store):
    if store not in CATALOG["stores"]:
        return {"error": f"unknown store {store}"}
    return {"shipping": CATALOG["stores"][store],
            "coupons": [c for c in COUPONS.values() if c["store"] == store],
            "bank_offers": [b for b in BANK_OFFERS.values() if b["store"] == store]}


def quote_prices(listing_ids, card=None):
    if len(listing_ids) > 10:
        return {"error": "at most 10 listings per call"}
    out = []
    for lid in listing_ids:
        try:
            out.append(best_price(lid, card) if lid in LISTINGS else {"listing_id": lid, "error": "no such listing"})
        except OfferError as e:
            out.append({"listing_id": lid, "error": str(e)})
    return {"quotes": out}


FUNCTIONS = {"search_listings": search_listings, "get_offers": get_offers, "quote_prices": quote_prices}


def run_tool(name, args, variant):
    allowed = {t["function"]["name"] for t in VARIANTS[variant]}
    if name not in allowed or name not in FUNCTIONS:
        return {"error": f"unknown tool {name}"}
    try:
        return FUNCTIONS[name](**args)
    except (TypeError, ValueError, AttributeError) as e:
        return {"error": f"bad arguments: {e}"}
