from pathlib import Path

from app.db import query
from app.tenancy import seller_id

QUERIES = Path(__file__).resolve().parents[2] / 'database' / 'queries'
NAMES = ('campaign_sales', 'influencer_sales', 'product_sales', 'monthly_sales', 'daily_sales')


def report(name, start=None, end=None):
    if name not in NAMES:
        raise ValueError('Unknown report')
    return query((QUERIES / f'{name}.sql').read_text(encoding='utf-8'),
                 {'start_date': start, 'end_date': end, 'seller_id': seller_id()})
