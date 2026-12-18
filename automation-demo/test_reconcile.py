from datetime import date
from pathlib import Path
import unittest
from reconcile import parse_sales, parse_workshop, reconcile, fetch_mock_api, positive_int

BASE = Path(__file__).resolve().parent
AS_OF = date(2026, 12, 18)


class ReconciliationTests(unittest.TestCase):
    def test_sample_report(self):
        sales = parse_sales((BASE / "sales.csv").read_text())
        workshop = parse_workshop((BASE / "workshop.json").read_text())
        result = reconcile(sales, workshop, AS_OF)
        self.assertEqual(result["sales_rows"], 8)
        self.assertEqual(result["clean_sales_rows"], 2)
        self.assertEqual(result["sales_rows_for_review"], 6)
        self.assertEqual(result["exception_records"], 7)
        self.assertEqual(result["issue_counts"], {
            "duplicate_sales_order": 2, "invalid_due_date": 1,
            "missing_workshop_order": 1, "orphan_workshop_order": 1,
            "overdue_open_order": 1, "quantity_mismatch": 1})

    def test_duplicate_workshop_does_not_match(self):
        sales = [{"order_id": "A", "due_date": "2026-12-20", "quantity": 1}]
        workshop = [{"order_id": "A", "quantity": 1, "status": "complete"}] * 2
        self.assertEqual(reconcile(sales, workshop, AS_OF)["issue_counts"],
                         {"duplicate_workshop_order": 1})

    def test_invalid_headers(self):
        with self.assertRaises(ValueError):
            parse_sales("order_id,amount\nA,1")

    def test_invalid_json_shape(self):
        with self.assertRaises(ValueError):
            parse_workshop('{"order_id":"A"}')

    def test_invalid_values(self):
        for value in (True, -1, 0, 1.5, "2.5", "not a number"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                positive_int(value)

    def test_nonlocal_api_rejected(self):
        for url in ("https://example.com/workshop", "http://user:pass@localhost:8080/data"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                fetch_mock_api(url)

    def test_complete_is_not_overdue(self):
        sales = [{"order_id": "A", "due_date": "2026-12-01", "quantity": "1"}]
        workshop = [{"order_id": "a", "quantity": 1, "status": "complete"}]
        self.assertEqual(reconcile(sales, workshop, AS_OF)["clean_sales_rows"], 1)

    def test_unrecognised_status_flagged(self):
        sales = [{"order_id": "A", "due_date": "2026-12-20", "quantity": "1"}]
        workshop = [{"order_id": "A", "quantity": 1, "status": ["complete"]}]
        self.assertEqual(reconcile(sales, workshop, AS_OF)["issue_counts"],
                         {"invalid_workshop_status": 1})


if __name__ == "__main__":
    unittest.main()
