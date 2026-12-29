"""Awkward invoices, and what should happen to them. Run: python -m unittest"""
import copy
import unittest

from rules import amount, check

LINES = [{"product": "Coffee beans", "quantity": "20", "price": "17.20", "total": "344.00"},
         {"product": "Paper cups", "quantity": "7", "price": "27.80", "total": "194.60"}]
GOOD = {"invoice": {"number": "INV-1", "order": "10274", "total": "538.60", "lines": LINES},
        "po": {"order": "10274", "lines": LINES}, "shipping": {"order": "10274", "lines": LINES}}


class Rules(unittest.TestCase):
    def setUp(self):
        # Copied one by one, so changing the invoice does not change the order.
        self.inv, self.po, self.ship = (copy.deepcopy(GOOD[k]) for k in ("invoice", "po", "shipping"))

    def expect(self, verdict, *kinds, seen=()):
        got, problems = check(self.inv, self.po, self.ship, seen)
        self.assertEqual((got, sorted({k for k, _ in problems})), (verdict, sorted(kinds)), problems)

    def bill(self, doc, quantity):
        doc["lines"][0].update(quantity=str(quantity), total=str(amount("17.20") * quantity))
        self.inv["total"] = str(sum(amount(l["total"]) for l in self.inv["lines"]))

    def test_everything_matches(self):
        self.expect("approve")

    def test_billed_and_sent_more_than_ordered(self):
        self.bill(self.ship, 999)
        self.bill(self.inv, 999)
        self.expect("problem", "wrong_quantity")

    def test_billed_more_than_sent(self):
        self.bill(self.inv, 21)
        self.expect("problem", "wrong_quantity")

    def test_price_went_up(self):
        self.inv["lines"][1].update(price="28.80", total="201.60")
        self.inv["total"] = "545.60"
        self.expect("problem", "wrong_price")

    def test_item_nobody_ordered(self):
        self.inv["lines"][1]["product"] = "Gift basket"
        self.expect("problem", "item_not_ordered")

    def test_total_does_not_add_up(self):
        self.inv["total"] = "638.60"
        self.expect("problem", "wrong_total")
        self.inv["total"] = "0"
        self.expect("problem", "wrong_total")

    def test_one_cent_of_rounding_is_fine(self):
        self.inv["total"] = "538.61"
        self.expect("approve")
        self.inv["total"] = "538.62"
        self.expect("problem", "wrong_total")

    def test_commas_dollar_signs_spaces_and_capitals_are_fine(self):
        self.bill(self.po, 100), self.bill(self.ship, 100), self.bill(self.inv, 100)
        self.inv["lines"][0].update(product="  COFFEE  beans ", total="$1,720.00")
        self.inv["total"] = "$1,914.60"
        self.expect("approve")

    def test_unreadable_numbers_go_to_a_person(self):
        for bad in (None, "", "ten", "NaN", "-5", "12,5", "1.2.3", "2 0", "0"):
            self.inv["lines"][0]["quantity"] = bad
            with self.subTest(bad):
                self.expect("ask_person", "unclear")

    def test_unreadable_order_or_shipping_goes_to_a_person(self):
        self.po["lines"][0]["price"] = None
        self.expect("ask_person", "unclear")
        self.setUp()
        self.ship["lines"][0]["quantity"] = None
        self.expect("ask_person", "unclear")
        self.setUp()
        self.po = None
        self.expect("ask_person", "unclear")

    def test_different_orders_go_to_a_person(self):
        self.po["order"] = "99999"
        self.expect("ask_person", "unclear")

    def test_same_bill_twice(self):
        self.expect("problem", "repeated_invoice", seen=[{"number": "inv-1 ", "order": "1", "total": "1"}])
        self.expect("problem", "repeated_invoice", seen=[{"number": "INV-9", "order": "10274", "total": "$538.60"}])
        self.expect("approve", seen=[{"number": "INV-9", "order": "10275", "total": "538.60"}])

    def test_second_bill_for_the_same_order_goes_to_a_person(self):
        self.expect("ask_person", "unclear", seen=[{"number": "INV-9", "order": "10274", "total": "538.61"}])

    def test_two_prices_on_the_order_go_to_a_person(self):
        self.po["lines"].append(dict(LINES[0], quantity="1", price="50.00"))
        self.expect("ask_person", "unclear")

    def test_placeholders_are_not_order_numbers(self):
        for doc in (self.inv, self.po, self.ship):
            doc["order"] = "N/A"
        self.expect("ask_person", "unclear")

    def test_product_can_be_a_plain_number(self):
        for doc in (self.inv, self.po, self.ship):
            doc["lines"][0]["product"] = 1001
        self.expect("approve")

    def test_product_split_over_two_lines(self):
        half = dict(LINES[0], quantity="10", total="172.00")
        self.inv["lines"] = [half, dict(half), dict(LINES[1])]
        self.expect("approve")
        self.inv["lines"].append(dict(half))
        self.inv["total"] = "710.60"
        self.expect("problem", "wrong_quantity")


if __name__ == "__main__":
    unittest.main()
