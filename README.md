# Invoice checker

Checks a supplier invoice against its purchase order and shipping order, then says **approve**, **problem found** (and why), or **ask a person**.

> Personal project. Status: test set and comparison rules are ready. The AI reading step is not built yet, so there are no AI results. It uses only public sample data about a fictional company.

## The problem

Before paying an invoice, someone compares three documents by hand: what was ordered, what was shipped and what was billed. It is slow, and small differences are easy to miss.

## How it works

1. **AI reads** the three PDFs and returns the same fields from each: order number, products, quantities, prices.
2. **Fixed rules compare them.** Plain code does the maths, not AI, so the result is the same every time.
3. **The result is one of three:**
   - Approve: everything matches.
   - Problem found: for example, "billed for 12, only 10 shipped".
   - Ask a person: a field is missing or unclear.

It only recommends. It never pays or approves anything by itself.

## What it checks in version 1

| Check | Example problem |
|---|---|
| Quantity billed against quantity shipped | Billed 12, shipped 10 |
| Price billed against price ordered | Ordered at 14.00, billed at 14.90 |
| Products billed against products ordered | An item nobody ordered |
| Line totals and invoice total | Lines add up to 440, invoice says 460 |
| Repeated invoice | Same invoice sent twice |

## How it is tested

30 cases, each with an invoice, a purchase order and a shipping order. The right answers are in `data/answers.json`.

| Right answer | Cases | What is in them |
|---|---|---|
| Approve | 12 | Includes harmless differences: lines in another order, 0.01 rounding |
| Problem found | 15 | 3 each: wrong quantity, wrong price, item not ordered, wrong total, repeated invoice |
| Ask a person | 3 | Missing order number, smudged quantity, missing total |

The invoices come in three styles, one of them a crooked scan with no selectable text. Every kind of mistake appears in every style.

What will be reported once the AI step exists:

- Accuracy for each field, not only for each document.
- Values the AI **missed**, counted separately from values it **made up**.
- Mistakes caught, good invoices wrongly flagged, and cases sent to a person.
- The failures.

`python test_set.py` checks that the answers, PDFs and rules agree. It passes 30 of 30, but that only shows the test is consistent. It is **not** an AI accuracy score.

To rebuild the test set: `pip install -r requirements.txt`, then `python make_test_set.py`.

## Public sources

| Source | Used for | Licence |
|---|---|---|
| Northwind [invoices](https://huggingface.co/datasets/AyoubChLin/northwind_invocies), [purchase orders](https://huggingface.co/datasets/AyoubChLin/northwind_PurchaseOrders), [shipping orders](https://huggingface.co/datasets/AyoubChLin/northwind_Shipping_orders) by Ayoub Cherguelaine and Faycal Boubekri | The documents. 809 orders have all three | Apache 2.0 |
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) by B.F. van Dongen | How real companies match orders, receipts and invoices | CC BY 4.0 |
| [MyInvois SDK](https://sdk.myinvois.hasil.gov.my/documents/invoice-v1-0/) by LHDN | Later: support for Malaysian e-invoice fields | Official public documentation; check terms before copying samples |

**What was changed:** the invoices were redrawn from the Northwind data in three new styles, with new invoice numbers and the mistakes above. Purchase orders and shipping orders are unmodified copies. The Apache licence is in `data/LICENSE`.

**Known limits:** 30 cases is a small test. Northwind is a fictional company, orders with broken accented letters were left out, and a shipping order shows what was sent, not what arrived. A second invoice for the same order and total is treated as a repeat, so part-deliveries are not handled. Expect lower results on messy real invoices.

## Demo

The public page shows saved results, so visitors never need or use an API key. Keys stay in `.env`, which git ignores.

## Build order

1. ~~Download the documents, add the mistakes and write the answer list.~~ Done
2. ~~Write and test the comparison rules.~~ Done
3. Add AI reading and measure it against the answer list.
4. Build the review page from saved results and put it online.
5. Add results, a short video and what went wrong to this page.

## Ground rules

- Public or made-up information only. No employer code, documents, rules, screenshots or numbers.
- Lives only on the personal GitHub account, never in a company organisation.
