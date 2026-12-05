from flask import Blueprint, render_template, request

from app.auth.routes import login_required
from app.db import query
from app.tenancy import scope
from app.validation import day, ValidationError
from .services import report

bp = Blueprint('analytics', __name__, url_prefix='/admin')


@bp.get('/analytics')
@login_required
def index():
    try:
        start, end = day(request.args, 'start_date', False), day(request.args, 'end_date', False)
        if start and end and start > end:
            raise ValidationError('조회 기간의 시작일과 종료일을 확인해 주세요.')
    except ValidationError as error:
        return render_template('error.html', message=str(error)), 400
    campaigns, influencers, products = (report(name, start, end) for name in
                                        ('campaign_sales', 'influencer_sales', 'product_sales'))
    sort = request.args.get('sort', 'total_sales')
    if sort in ('total_sales', 'total_quantity', 'estimated_commission'):
        campaigns = sorted(campaigns, key=lambda row: row[sort], reverse=True)
        influencers = sorted(influencers, key=lambda row: row[sort], reverse=True)
        if sort != 'estimated_commission':
            products = sorted(products, key=lambda row: row[sort], reverse=True)
    elif sort == 'latest':
        condition, params = scope()
        dates = {r['campaign_id']: r['start_date'] for r in query('SELECT campaign_id,start_date FROM campaign WHERE '+condition,params)}
        campaigns = sorted(campaigns, key=lambda r: (dates[r['campaign_id']], r['campaign_id']), reverse=True)
    return render_template('analytics/index.html', campaigns=campaigns, influencers=influencers,
                           products=products, monthly=report('monthly_sales', start, end),
                           daily=report('daily_sales', start, end), start=start, end=end, sort=sort)
