"""Compare an invoice with its purchase order and shipping order. No AI here."""
from decimal import Decimal as D

ROUNDING = D("0.01")


def check(invoice, po, shipping, seen=()):
    """Return (verdict, problems). verdict: approve | problem | ask_person."""
    lines = invoice.get("lines") or []
    missing = [f for f in ("number", "order", "total") if not invoice.get(f)]
    missing += [f"{f} on line {n}" for n, l in enumerate(lines, 1)
                for f in ("product", "quantity", "price", "total") if not l.get(f)]
    if not lines:
        missing.append("lines")
    if missing:
        return "ask_person", [("unclear", "Cannot read: " + ", ".join(missing))]
    if invoice["order"] != po["order"] or invoice["order"] != shipping["order"]:
        return "ask_person", [("unclear", "The documents are for different orders")]

    problems = []
    # ponytail: treats a second invoice for the same order and total as a repeat;
    # real part-deliveries would need amounts tracked per order line.
    for old in seen:
        if invoice["number"] == old["number"] or (
                invoice["order"], invoice["total"]) == (old["order"], old["total"]):
            problems.append(("repeated_invoice", f"Already received as {old['number']}"))
            break

    ordered = {l["product"].casefold(): l for l in po["lines"]}
    shipped = {l["product"].casefold(): l for l in shipping["lines"]}
    names = [l["product"].casefold() for l in lines]
    for name in sorted({n for n in names if names.count(n) > 1}):
        problems.append(("item_not_ordered", f"{name}: billed on more than one line"))
    for l in lines:
        name, key = l["product"], l["product"].casefold()
        if key not in ordered:
            problems.append(("item_not_ordered", f"{name}: not on the purchase order"))
        else:
            if D(l["price"]) != D(ordered[key]["price"]):
                problems.append(("wrong_price", f"{name}: ordered at {ordered[key]['price']}, billed at {l['price']}"))
            sent = shipped.get(key, {"quantity": "0"})["quantity"]
            if D(l["quantity"]) != D(sent):
                problems.append(("wrong_quantity", f"{name}: billed {l['quantity']}, shipped {sent}"))
        if abs(D(l["quantity"]) * D(l["price"]) - D(l["total"])) > ROUNDING:
            problems.append(("wrong_total", f"{name}: line total {l['total']} is not quantity x price"))
    added = sum(D(l["total"]) for l in lines)
    if abs(added - D(invoice["total"])) > ROUNDING:
        problems.append(("wrong_total", f"Lines add up to {added}, invoice says {invoice['total']}"))
    return ("problem", problems) if problems else ("approve", [])
