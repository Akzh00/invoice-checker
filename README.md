# Invoice checker

Checks a supplier's invoice against what was ordered and what was sent, then says **pay it**, **don't pay yet** (and why), or **ask a person**.

```
> python rules.py examples/overcharge.json
Don't pay yet:
 - Coffee beans: billed 30, only 20 ordered
```

It is a small personal project. It uses public sample data about a made-up company.

## The problem

Before paying an invoice, someone compares three documents by hand: the purchase order, the shipping order and the invoice. It is slow, and small differences are easy to miss.

## Try it

You need Python 3.10 or newer and nothing else.

```
python rules.py examples/all_good.json
python rules.py examples/overcharge.json
python rules.py examples/smudged.json
python rules.py examples/sent_twice.json
```

To check your own, copy one of those files and change the numbers. To catch repeats, list the invoices you already have under `seen`, as in `sent_twice.json`.

## What it checks

| Check | Example |
|---|---|
| Quantity billed against quantity sent | Billed 12, sent 10 |
| Quantity billed against quantity ordered | 30 were sent and billed, but only 20 ordered |
| Price billed against price ordered | Ordered at 14.00, billed at 14.90 |
| Items billed against items ordered | An item nobody ordered |
| Line totals and invoice total | Lines add up to 440, invoice says 460 |
| Repeated invoice | The same bill sent twice, compared with the ones you list as already received |

It asks a person when a number is missing or can't be read, when the order lists two prices for one item, or when the order was already billed for a different amount.

## Why it works this way

- **No AI.** Comparing numbers needs the same answer every time, and a reason you can check. Plain rules do that.
- **Three answers, not two.** With money, "I'm not sure" is a better answer than a guess.
- **Exact decimals.** Normal computer fractions make small errors with money (`0.1 + 0.2` is not exactly `0.3`), so it uses Python's `Decimal`.
- **0.01 of rounding is allowed,** because real invoices round.
- **It only recommends.** It never pays anything.

## Tests

```
python -m unittest                      awkward cases: "ten", "$1,720.00", extra spaces, missing papers
pip install -r requirements.txt
python check_cases.py                    30 full cases, each with three PDFs and a known right answer
```

The 30 cases are 12 good invoices, 15 with a planted mistake and 3 with something unreadable. The rules get all 30 right. I made these cases myself, so this shows the rules do what they should, not how they would do on real invoices.

## What it doesn't do

- **It doesn't read PDFs or scans.** It works on invoices already entered as data. The PDFs in `data/test` show what each case looks like on paper, and `data/answers.json` holds the same cases as data.
- **Part deliveries.** It doesn't add up several invoices for one order. It sends the later ones to a person.
- **Items sent but not billed** are not pointed out.
- **Tax, discounts, delivery charges and other currencies** are not handled.

## Files

| File | What it is |
|---|---|
| `rules.py` | The checker |
| `test_rules.py` | Tests for awkward cases |
| `check_cases.py` | Checks all 30 cases |
| `make_test_set.py` | Builds the 30 cases from the public data |

## Data

The documents come from the public Northwind [invoices](https://huggingface.co/datasets/AyoubChLin/northwind_invocies), [purchase orders](https://huggingface.co/datasets/AyoubChLin/northwind_PurchaseOrders) and [shipping orders](https://huggingface.co/datasets/AyoubChLin/northwind_Shipping_orders) by Ayoub Cherguelaine and Faycal Boubekri, under Apache 2.0 (see `data/LICENSE`). I redrew the invoices in three styles, gave them new numbers and added the mistakes. The purchase orders and shipping orders are unchanged.
