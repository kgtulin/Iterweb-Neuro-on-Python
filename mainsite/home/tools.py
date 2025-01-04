
import pprint

def conlog(*data):
    pprint.pprint(data)


def fmt_num(num: float) -> str:
    """Format a number with spaces as thousands separators."""
    return f"{num:,.2f}".replace(',', ' ')  