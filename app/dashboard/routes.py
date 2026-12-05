from flask import Blueprint, render_template

from app.analytics.services import report
from app.auth.routes import login_required
from app.db import query
from app.tenancy import scope

bp = Blueprint('dashboard', __name__, url_prefix='/admin')


@bp.get('/')
@login_required
def index():
    campaigns, influencers, products, daily = (report(name) for name in
        ('campaign_sales','influencer_sales','product_sales','daily_sales'))
    condition, params = scope('c.seller_id')
    states = query('SELECT c.status,COUNT(*) n FROM campaign c WHERE '+condition+' GROUP BY c.status',params)
    counts = {row['status']:row['n'] for row in states}
    stats = {
        'influencers':len(influencers), 'products':len(products),
        'all_orders':query('SELECT COUNT(*) n FROM orders o JOIN campaign c ON c.campaign_id=o.campaign_id WHERE '+condition,params,one=True)['n'],
        'valid_orders':sum(r['order_count'] for r in campaigns),
        'upcoming':counts.get('예정',0), 'ongoing':counts.get('진행',0), 'ended':counts.get('종료',0),
        'sales':sum(r['total_sales'] for r in campaigns),
        'quantity':sum(r['total_quantity'] for r in campaigns),
        'commission':sum(r['estimated_commission'] for r in campaigns),
    }
    content_types = query('SELECT ct.content_type,COUNT(*) n FROM content ct '
                          'JOIN campaign c ON c.campaign_id=ct.campaign_id WHERE '+condition+' GROUP BY ct.content_type',params)
    charts = {
        'daily': {'labels':[str(r['sale_date']) for r in daily], 'values':[int(r['total_sales']) for r in daily]},
        'campaigns': {'labels':[r['campaign_name'] for r in campaigns], 'values':[int(r['total_sales']) for r in campaigns]},
        'influencers': {'labels':[r['name'] for r in influencers], 'values':[int(r['total_sales']) for r in influencers]},
        'products': {'labels':[r['product_name'] for r in products], 'values':[int(r['total_quantity']) for r in products]},
        'contents': {'labels':[r['content_type'] for r in content_types], 'values':[r['n'] for r in content_types]},
    }
    return render_template('dashboard/index.html',stats=stats,charts=charts,campaigns=campaigns[:5],
        recent_orders=query('SELECT o.order_id,o.ordered_at,o.quantity,o.unit_price,o.status FROM orders o '
                            'JOIN campaign c ON c.campaign_id=o.campaign_id WHERE '+condition+' ORDER BY o.ordered_at DESC,o.order_id DESC LIMIT 5',params),
        recent_contents=query('SELECT ct.content_type,ct.upload_date,c.campaign_name FROM content ct '
                              'JOIN campaign c ON c.campaign_id=ct.campaign_id WHERE '+condition+' ORDER BY ct.upload_date DESC NULLS LAST,ct.content_id DESC LIMIT 5',params),
        recent_campaigns=query('SELECT c.campaign_id,c.campaign_name,c.status FROM campaign c WHERE '+condition+' ORDER BY c.campaign_id DESC LIMIT 5',params))
