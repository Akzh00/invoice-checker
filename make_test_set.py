"""Build 30 test cases from public Northwind documents. Same seed, same cases.

Run: python make_test_set.py   (needs: pip install pymupdf)
"""
import copy, json, random, shutil, urllib.request
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path

import pymupdf

RAW, OUT = Path("data/raw"), Path("data/test")
BASE = "https://huggingface.co/datasets/AyoubChLin/"
URLS = {"invoice": "northwind_invocies/resolve/main/invoice_{}.pdf",
        "po": "northwind_PurchaseOrders/resolve/main/purchase_orders_{}.pdf",
        "shipping": "northwind_Shipping_orders/resolve/main/order_{}.pdf"}
ORDERS = range(10248, 10320)
rng = random.Random(7)


def download(job):
    kind, order = job
    path = RAW / f"{order}_{kind}.pdf"
    if not path.exists():
        data = urllib.request.urlopen(BASE + URLS[kind].format(order), timeout=20).read()
        assert data[:4] == b"%PDF", path
        path.write_bytes(data)


def text(order, kind):
    with pymupdf.open(RAW / f"{order}_{kind}.pdf") as d:
        return [s.strip() for p in d for s in p.get_text().splitlines() if s.strip()]


def money(x):
    return str(D(x.replace("$", "")).quantize(D("0.01")))


def line(product, quantity, price):
    return {"product": product, "quantity": str(quantity), "price": money(price),
            "total": money(str(D(quantity) * D(price.replace("$", ""))))}


def read_po(order):
    t = text(order, "po")
    rows = t[t.index("Unit Price:") + 1:]
    rows = [r for r in rows if not r.startswith("Page ")]
    return {"order": t[4], "lines": [line(*rows[i + 1:i + 4]) for i in range(0, len(rows), 4)]}


def read_shipping(order):
    t, lines = text(order, "shipping"), []
    for i, s in enumerate(t):
        if s.startswith("Product: "):
            lines.append(line(s[9:], t[i + 1].split(": ")[1], t[i + 2].split(": ")[1]))
    return {"order": t[0].split(": ")[1], "lines": lines}


def read_invoice(order):
    t = text(order, "invoice")
    start, end = t.index("Total Price") + 1, t.index("Total:")
    rows = t[start:end]
    return {"customer": t[2].split(": ")[1], "date": t[t.index("Invoice Date:") + 1],
            "order": t[1].split(": ")[1], "total": money(t[end + 1]),
            "lines": [line(rows[i], rows[i + 2], rows[i + 1]) for i in range(0, len(rows), 4)]}


def retotal(inv):
    for l in inv["lines"]:
        l["total"] = money(str(D(l["quantity"]) * D(l["price"])))
    inv["total"] = money(str(sum(D(l["total"]) for l in inv["lines"])))


# --- mistakes: each changes the invoice and returns what is wrong -----------------
def quantity(inv, n, _):
    l = inv["lines"][0]
    old = l["quantity"]
    l["quantity"] = str(int(old) + (1, 2, 10)[n])
    retotal(inv)
    return f"{l['product']}: billed {l['quantity']}, shipped {old}"


def price(inv, n, _):
    l = inv["lines"][-1]
    old = l["price"]
    l["price"] = money(str(D(old) + (D("0.10"), D("1.00"), D(old) * D("0.05"))[n]))
    retotal(inv)
    return f"{l['product']}: ordered at {old}, billed at {l['price']}"


def extra_item(inv, n, spare):
    have = {l["product"] for l in inv["lines"]}
    new = copy.deepcopy(next(l for l in spare if l["product"] not in have))
    inv["lines"].insert(n % len(inv["lines"]) + 1, new)
    retotal(inv)
    return f"{new['product']}: not on the purchase order"


def total(inv, n, _):
    if n == 0:  # one line total is wrong and carried into the invoice total
        l = inv["lines"][0]
        l["total"] = money(str(D(l["total"]) + 10))
        inv["total"] = money(str(D(inv["total"]) + 10))
        return f"{l['product']}: line total is 10.00 too high"
    old = inv["total"]
    inv["total"] = money(str(D(old) + (D("0.50"), D("100"))[n - 1]))
    return f"Lines add up to {old}, invoice says {inv['total']}"


def unclear(inv, n, _):
    if n == 0:
        inv["order"] = None
        return "Purchase order number is missing"
    if n == 1:
        inv["lines"][0]["quantity"] = None
        return "Quantity on line 1 is smudged"
    inv["total"] = None
    return "Invoice total is missing"


# --- drawing: three invoice styles ------------------------------------------------
def draw(inv, style, path):
    doc = pymupdf.open()
    page = doc.new_page()

    def put(x, y, s, size=10, bold=False, right=False):
        font = "hebo" if bold else "helv"
        if right:
            x -= pymupdf.get_text_length(s, font, size)
        page.insert_text((x, y), s, fontsize=size, fontname=font)

    sign = "" if style == 1 else "$"
    show = lambda v, s="": "" if v is None else s + v
    if style == 0:
        put(50, 70, "Northwind Traders", 18, True)
        put(545, 70, "INVOICE", 16, True, True)
        put(50, 100, f"Bill to: {inv['customer']}")
        head = [("Invoice no.", inv["number"]), ("Date", inv["date"]), ("PO number", show(inv["order"]))]
        for i, (k, v) in enumerate(head):
            put(380, 100 + 16 * i, k, bold=True)
            put(545, 100 + 16 * i, v, right=True)
        cols = [("Description", 50, 0, "product"), ("Qty", 340, 1, "quantity"), ("Unit price", 440, 1, "price"), ("Amount", 545, 1, "total")]
        y, tot = 180, "TOTAL DUE"
    elif style == 1:
        put(50, 60, "TAX INVOICE", 14, True)
        put(50, 80, f"{inv['number']}   |   {inv['date']}   |   All amounts in USD")
        put(50, 110, "From: Northwind Traders")
        put(50, 126, f"To: {inv['customer']}")
        put(50, 142, f"Your ref: {show(inv['order'])}")
        cols = [("Qty", 80, 1, "quantity"), ("Item", 100, 0, "product"), ("Rate", 440, 1, "price"), ("Line total", 545, 1, "total")]
        y, tot = 185, "Amount payable"
    else:
        put(200, 60, "NORTHWIND TRADERS", 16, True)
        put(50, 100, f"Invoice {inv['number']}", 12, True)
        put(50, 118, f"Issued {inv['date']} to {inv['customer']}")
        put(50, 134, f"Against order {show(inv['order'])}")
        cols = [("Product", 50, 0, "product"), ("Unit", 350, 1, "price"), ("Quantity", 440, 1, "quantity"), ("Total", 545, 1, "total")]
        y, tot = 180, "Balance"
    for name, x, right, _ in cols:
        put(x, y, name, bold=True, right=right)
    page.draw_line((50, y + 6), (545, y + 6))
    for l in inv["lines"]:
        y += 24
        for _, x, right, key in cols:
            if l[key] is None:  # smudge
                page.draw_oval(pymupdf.Rect(x - 24, y - 12, x + 4, y + 4), color=(.3, .3, .3), fill=(.3, .3, .3))
            else:
                put(x, y, show(l[key], sign if key in ("price", "total") else ""), right=right)
    page.draw_line((50, y + 12), (545, y + 12))
    put(440, y + 32, tot, bold=True, right=True)
    put(545, y + 32, show(inv["total"], sign), bold=True, right=True)
    if style == 2:  # crooked black-and-white scan with no selectable text
        pix = page.get_pixmap(matrix=pymupdf.Matrix(1.8, 1.8).prerotate(0.8), colorspace=pymupdf.csGRAY)
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(page.rect, stream=pix.tobytes("jpeg", jpg_quality=60))
    doc.save(path, garbage=4, deflate=True, no_new_id=True)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(download, [(k, o) for o in ORDERS for k in URLS]))
    good = []
    for o in ORDERS:
        inv, po, ship = read_invoice(o), read_po(o), read_shipping(o)
        # Some source files have broken accented letters; leave those out.
        if json.dumps([inv, po, ship], ensure_ascii=False).isascii():
            assert inv["lines"] == po["lines"] == ship["lines"], o
            good.append((inv, po, ship))
    rng.shuffle(good)
    assert len(good) >= 29, len(good)
    spare = good[-1][0]["lines"] + good[-2][0]["lines"]

    plan = [("approve", None, None, n) for n in range(12)]
    for name, fn in [("wrong_quantity", quantity), ("wrong_price", price),
                     ("item_not_ordered", extra_item), ("wrong_total", total)]:
        plan += [("problem", name, fn, n) for n in range(3)]
    plan += [("ask_person", "unclear", unclear, n) for n in range(3)]
    cases = []
    for (verdict, problem, fn, n), (inv, po, ship) in zip(plan, good):
        inv = copy.deepcopy(inv)
        note = fn(inv, n, spare) if fn else "Everything matches"
        if verdict == "approve" and n in (3, 7):  # harmless differences
            inv["lines"].reverse()
            note = "Everything matches (lines are in a different order)"
        if verdict == "approve" and n == 11:
            inv["total"] = money(str(D(inv["total"]) + D("0.01")))
            note = "Everything matches (0.01 rounding difference)"
        cases.append({"verdict": verdict, "problem": problem, "note": note, "style": n % 3,
                      "invoice": inv, "po": po, "shipping": ship})
    rng.shuffle(cases)
    for i, c in enumerate(cases):
        c["invoice"]["number"] = f"INV-{4100 + i * 7}"
    originals = [c for c in cases if c["verdict"] == "approve"][:3]
    for n, first in enumerate(originals):
        c = copy.deepcopy(first)
        c.update(verdict="problem", problem="repeated_invoice", style=n,
                 note=f"Same bill as {first['invoice']['number']}")
        if n == 2:
            c["invoice"]["number"] += "-A"
        cases.insert(rng.randint(cases.index(first) + 1, len(cases)), c)

    if OUT.exists():
        shutil.rmtree(OUT)
    for i, c in enumerate(cases, 1):
        c["id"] = f"case_{i:02}"
        folder = OUT / c["id"]
        folder.mkdir(parents=True)
        draw(c["invoice"], c["style"], folder / "invoice.pdf")
        for kind in ("po", "shipping"):
            shutil.copy(RAW / f"{c['po']['order']}_{kind}.pdf", folder / f"{kind}.pdf")
    Path("data/answers.json").write_text(json.dumps(cases, indent=1), encoding="utf-8")
    print(len(cases), "cases written")


if __name__ == "__main__":
    main()
