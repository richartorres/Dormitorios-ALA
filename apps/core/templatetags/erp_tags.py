from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter(name="cop")
def format_cop(value):
    if value is None or value == "":
        return "$0"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return value

    sign = "-" if amount < 0 else ""
    whole = int(abs(amount).quantize(Decimal("1")))
    return f"{sign}${whole:,}".replace(",", ".")