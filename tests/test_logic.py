import unittest
from datetime import date, timedelta
from decimal import Decimal

from backend.app.logic import calculate_due_date, calculate_late_fee, days_overdue


class LoanLogicTests(unittest.TestCase):
    def test_fee_is_zero_until_due_date_is_exceeded(self):
        due_date = date(2026, 12, 1)

        self.assertEqual(days_overdue(due_date, due_date), 0)
        self.assertEqual(
            calculate_late_fee(due_date, due_date + timedelta(days=1), 10),
            Decimal("10.00"),
        )
        self.assertEqual(
            calculate_late_fee(due_date, due_date + timedelta(days=4), 10),
            Decimal("40.00"),
        )

    def test_future_due_date_has_no_late_fee(self):
        today = date(2026, 12, 1)
        self.assertEqual(calculate_late_fee(today + timedelta(days=1), today, 10), Decimal("0.00"))

    def test_due_date_accepts_thirty_days_and_rejects_longer_periods(self):
        borrowed_on = date(2026, 12, 1)

        self.assertEqual(
            calculate_due_date(borrowed_on, 30),
            date(2026, 12, 31),
        )
        with self.assertRaises(ValueError):
            calculate_due_date(borrowed_on, 31)
        with self.assertRaises(ValueError):
            calculate_due_date(borrowed_on, 0)


if __name__ == "__main__":
    unittest.main()
