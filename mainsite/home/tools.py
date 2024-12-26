
import pprint

def con_log(*data):
    pprint.pprint(data)


def fmt_num(num):
    """Format a number with spaces as thousands separators."""
    return f"{num:,.2f}".replace(',', ' ')  