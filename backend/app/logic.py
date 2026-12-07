from datetime import date, timedelta
from decimal import Decimal


MAX_LOAN_DAYS = 30


def calculate_due_date(borrowed_on: date, loan_days: int) -> date:
    if not 1 <= loan_days <= MAX_LOAN_DAYS:
        raise ValueError(f"Loan duration must be between 1 and {MAX_LOAN_DAYS} days")
    return borrowed_on + timedelta(days=loan_days)


def days_overdue(due_date: date, today: date) -> int:
    return max(0, (today - due_date).days)


def calculate_late_fee(due_date: date, today: date, fee_per_day: int) -> Decimal:
    return Decimal(days_overdue(due_date, today) * fee_per_day).quantize(
        Decimal("0.01")
    )
