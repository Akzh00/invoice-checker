"""Check the answer list, the PDFs and the rules agree. Run: python test_set.py"""
import json
from collections import Counter
from pathlib import Path

import pymupdf

from rules import check

cases = json.loads(Path("data/answers.json").read_text(encoding="utf-8"))
assert Counter(c["verdict"] for c in cases) == {"approve": 12, "problem": 15, "ask_person": 3}
seen = []
for c in cases:
    inv = c["invoice"]
    verdict, problems = check(inv, c["po"], c["shipping"], seen)
    assert verdict == c["verdict"], (c["id"], verdict, problems)
    assert {p for p, _ in problems} == ({c["problem"]} if c["problem"] else set()), (c["id"], problems)
    seen.append(inv)
    for kind in ("invoice", "po", "shipping"):
        with pymupdf.open(f"data/test/{c['id']}/{kind}.pdf") as d:
            words = "\n".join(p.get_text() for p in d)
        if kind == "invoice" and c["style"] == 2:
            assert not words.strip(), "scan should have no selectable text"
            continue
        doc = c[kind]
        values = [doc["order"]] + [l["product"] for l in doc["lines"]] + [l["quantity"] for l in doc["lines"]]
        if kind == "invoice":
            values += [inv["number"], inv["total"]] + [l[k] for l in inv["lines"] for k in ("price", "total")]
        for v in values:
            assert v is None or v in words, (c["id"], kind, v)
print("30 cases agree; styles:", dict(Counter((c["verdict"], c["style"]) for c in cases)))
