"""The only place that decides what something costs.

Rules, in order: list price, minus at most one coupon, minus at most one bank
offer (worked out on the price after the coupon), plus shipping. Shipping is
waived when the LIST price reaches the store's minimum. Whole rupees; percentage
discounts round down.
"""
import json
from pathlib import Path

CATALOG = json.loads((Path(__file__).resolve().parent.parent / "data" / "catalog.json").read_text(encoding="utf-8"))
LISTINGS = {x["listing_id"]: x for x in CATALOG["listings"]}
COUPONS = {x["code"]: x for x in CATALOG["coupons"]}
BANK_OFFERS = {x["id"]: x for x in CATALOG["bank_offers"]}


class OfferError(ValueError):
    """The offer doesn't exist or can't be used on this purchase."""


def _discount(offer, amount):
    if "flat" in offer:
        return min(offer["flat"], amount)
    return min(amount * offer["percent"] // 100, offer["max_discount"])


def price(listing_id, coupon=None, bank_offer=None, card=None):
    """Exact price for one listing with the named offers. Raises OfferError if one is invalid."""
    if listing_id not in LISTINGS:
        raise OfferError(f"no listing {listing_id}")
    item = LISTINGS[listing_id]
    store, amount = CATALOG["stores"][item["store"]], item["list_price"]
    coupon_off = bank_off = 0
    if coupon:
        c = COUPONS.get(coupon)
        if not c:
            raise OfferError(f"coupon {coupon} does not exist")
        if not c["active"]:
            raise OfferError(f"coupon {coupon} has expired")
        if c["store"] != item["store"] or (c["categories"] and item["category"] not in c["categories"]):
            raise OfferError(f"coupon {coupon} does not apply to {listing_id}")
        if amount < c["min_price"]:
            raise OfferError(f"coupon {coupon} needs a price of at least {c['min_price']}")
        coupon_off = _discount(c, amount)
        amount -= coupon_off
    if bank_offer:
        b = BANK_OFFERS.get(bank_offer)
        if not b:
            raise OfferError(f"bank offer {bank_offer} does not exist")
        if b["store"] != item["store"]:
            raise OfferError(f"bank offer {bank_offer} does not apply to {listing_id}")
        if not card or b["card"] != card.upper():
            raise OfferError(f"bank offer {bank_offer} needs a {b['card']} card")
        if amount < b["min_amount"]:
            raise OfferError(f"bank offer {bank_offer} needs at least {b['min_amount']} after the coupon")
        bank_off = _discount(b, amount)
        amount -= bank_off
    shipping = 0 if item["list_price"] >= store["free_shipping_min_price"] else store["shipping_fee"]
    return {"listing_id": listing_id, "list_price": item["list_price"], "coupon_code": coupon,
            "coupon_discount": coupon_off, "bank_offer_id": bank_offer, "bank_discount": bank_off,
            "shipping": shipping, "final_price": amount + shipping}


def best_price(listing_id, card=None):
    """Try every combination of offers and return the cheapest valid one."""
    quotes = []
    for coupon in [None, *COUPONS]:
        for bank in [None, *BANK_OFFERS]:
            try:
                quotes.append(price(listing_id, coupon, bank, card))
            except OfferError:
                continue
    return min(quotes, key=lambda q: q["final_price"])


def matches(item, category, specs):
    """Numbers are minimums; booleans and text must be equal."""
    if item["category"] != category or not item["in_stock"]:
        return False
    for key, want in (specs or {}).items():
        have = item["specs"].get(key)
        if have is None:
            return False
        if isinstance(want, bool) or isinstance(want, str):
            if have != want:
                return False
        elif have < want:
            return False
    return True
