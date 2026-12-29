"""Compare an invoice with its purchase order and shipping order.

Run it on your own file: python rules.py examples/overcharge.json
"""
import json
import re
import sys
from decimal import Decimal

ROUNDING = Decimal("0.01")


def amount(value):
    """'$2,758.00' -> Decimal('2758.00'). Anything that is not one plain number -> None."""
    text = str(value if value is not None else "").strip().removeprefix("$").strip()
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", text, re.ASCII):
        text = text.replace(",", "")
    return Decimal(text) if re.fullmatch(r"\d+(\.\d+)?", text, re.ASCII) else None


def tidy(value):
    """Ignore capital letters and extra spaces when comparing names and numbers."""
    return " ".join(str(value if value is not None else "").split()).casefold()


def readable(field, value):
    if field == "product":
        return tidy(value) != ""
    if field in ("number", "order"):  # "N/A" and "???" are not real numbers
        return any(c.isdigit() for c in tidy(value))
    if field == "quantity":  # a quantity of 0 makes no sense, but a price of 0 is a free item
        return amount(value) not in (None, 0)
    return amount(value) is not None


def unreadable(name, doc, fields, line_fields):
    """List every field a person needs to look at."""
    if not doc:
        return [f"{name} (missing)"]
    bad = [f"{name} {f}" for f in fields if not readable(f, doc.get(f))]
    if not doc.get("lines"):
        bad.append(f"{name} lines")
    for n, line in enumerate(doc.get("lines") or [], 1):
        bad += [f"{name} line {n} {f}" for f in line_fields if not readable(f, line.get(f))]
    return bad


def quantities(doc):
    """Total quantity of each product, so a product split over two lines still adds up."""
    total = {}
    for line in doc["lines"]:
        product = tidy(line["product"])
        total[product] = total.get(product, 0) + amount(line["quantity"])
    return total


def check(invoice, po, shipping, seen=()):
    """Return (verdict, problems). verdict: approve | problem | ask_person.

    seen: invoices already received, used to catch the same bill sent twice.
    """
    bad = (unreadable("invoice", invoice, ("number", "order", "total"), ("product", "quantity", "price", "total"))
           + unreadable("purchase order", po, ("order",), ("product", "quantity", "price"))
           + unreadable("shipping order", shipping, ("order",), ("product", "quantity")))
    if bad:
        return "ask_person", [("unclear", "Cannot read: " + ", ".join(bad))]
    if not tidy(invoice["order"]) == tidy(po["order"]) == tidy(shipping["order"]):
        return "ask_person", [("unclear", "The documents are for different orders")]

    agreed = {}
    for line in po["lines"]:
        product, price = tidy(line["product"]), amount(line["price"])
        if agreed.setdefault(product, price) != price:
            return "ask_person", [("unclear", f"{line['product']}: the order has two prices for it")]

    problems, questions = [], []
    for old in seen:
        same_order = tidy(old.get("order")) == tidy(invoice["order"])
        same_total = amount(old.get("total")) == amount(invoice["total"])
        if tidy(old.get("number")) == tidy(invoice["number"]) or (same_order and same_total):
            problems.append(("repeated_invoice", f"Already received as {old.get('number')}"))
        elif same_order:
            questions.append(("unclear", f"{old.get('number')} already billed this order. Part delivery, or billed twice?"))

    billed, ordered, sent = quantities(invoice), quantities(po), quantities(shipping)
    names = {tidy(line["product"]): str(line["product"]).strip() for line in invoice["lines"]}
    for product, quantity in billed.items():
        if product not in ordered:
            problems.append(("item_not_ordered", f"{names[product]}: not on the purchase order"))
            continue
        if quantity != sent.get(product, 0):
            problems.append(("wrong_quantity", f"{names[product]}: billed {quantity}, shipped {sent.get(product, 0)}"))
        if quantity > ordered[product]:
            problems.append(("wrong_quantity", f"{names[product]}: billed {quantity}, only {ordered[product]} ordered"))

    for line in invoice["lines"]:
        price, expected = amount(line["price"]), agreed.get(tidy(line["product"]))
        if expected is not None and price != expected:
            problems.append(("wrong_price", f"{names[tidy(line['product'])]}: ordered at {expected}, billed at {price}"))
    for line in invoice["lines"]:
        if abs(amount(line["quantity"]) * amount(line["price"]) - amount(line["total"])) > ROUNDING:
            problems.append(("wrong_total", f"{names[tidy(line['product'])]}: line total {line['total']} is not quantity x price"))
    added = sum(amount(line["total"]) for line in invoice["lines"])
    if abs(added - amount(invoice["total"])) > ROUNDING:
        problems.append(("wrong_total", f"Lines add up to {added}, invoice says {invoice['total']}"))
    if problems:
        return "problem", problems + questions
    return ("ask_person", questions) if questions else ("approve", [])


SAY = {"approve": "Pay it. Everything matches.", "problem": "Don't pay yet:", "ask_person": "Ask a person:"}

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python rules.py examples/overcharge.json")
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            case = json.load(f)
        verdict, problems = check(case.get("invoice"), case.get("po"), case.get("shipping"), case.get("seen") or ())
    except (OSError, ValueError, AttributeError, TypeError) as e:
        sys.exit(f"Could not use {sys.argv[1]}: {e}")
    print(SAY[verdict])
    for _, reason in problems:
        print(" -", reason)
