from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.auth.routes import login_required
from app.db import query
from app.tenancy import scope
from app.validation import integer, ValidationError
from .services import config, get_item, save

bp = Blueprint('catalog', __name__, url_prefix='/admin')


@bp.get('/<kind>')
@login_required
def listing(kind):
    cfg = config(kind)
    page = max(1, min(request.args.get('page', 1, type=int), 100000))
    search = request.args.get('q', '').strip()[:100]
    status = request.args.get('status', '')
    name = {'influencers': 'name', 'products': 'product_name', 'campaigns': 'campaign_name'}[kind]
    where, params = f'{name} ILIKE %s', ['%' + search + '%']
    condition, owner_params = scope()
    where += ' AND ' + condition
    params += owner_params
    if kind == 'campaigns' and status in ('예정', '진행', '종료'):
        where += ' AND status=%s'
        params.append(status)
    count = query(f"SELECT COUNT(*) AS n FROM {cfg['table']} WHERE {where}", params, one=True)['n']
    rows = query(f"SELECT * FROM {cfg['table']} WHERE {where} ORDER BY {cfg['pk']} DESC LIMIT 20 OFFSET %s",
                 params + [(page - 1) * 20])
    return render_template('catalog/list.html', kind=kind, cfg=cfg, rows=rows,
                           page=page, count=count, search=search, status=status)


@bp.get('/<kind>/edit')
@login_required
def edit_selected(kind):
    config(kind)
    item_id = request.args.get('item_id', type=int)
    if item_id is None:
        flash('목록에서 수정할 항목을 선택해 주세요.', 'error')
        return redirect(url_for('catalog.listing', kind=kind))
    get_item(kind, item_id)
    return redirect(url_for('catalog.form', kind=kind, item_id=item_id))


@bp.route('/<kind>/new', methods=['GET', 'POST'])
@bp.route('/<kind>/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
def form(kind, item_id=None):
    cfg = config(kind)
    record = get_item(kind, item_id) if item_id else {'is_active': 1, 'status': '예정'}
    code = 200
    if request.method == 'POST':
        try:
            saved_id = save(kind, request.form, item_id, request.files)
            flash(f"{cfg['title']} 정보를 저장했습니다.", 'success')
            return redirect(url_for('catalog.detail', kind=kind, item_id=saved_id))
        except ValidationError as error:
            flash(str(error), 'error')
            record, code = {**dict(record), **request.form.to_dict()}, 400
    condition, params = scope()
    return render_template('catalog/form.html', kind=kind, cfg=cfg, record=record,
                           item_id=item_id, products=query('SELECT product_id,product_name,is_active FROM product WHERE '
                                                          + condition + ' ORDER BY product_id', params)), code


@bp.get('/<kind>/<int:item_id>')
@login_required
def detail(kind, item_id):
    cfg = config(kind)
    record = get_item(kind, item_id)
    params = (item_id,)
    where = {'campaigns': 'c.campaign_id=%s', 'influencers': 'ci.influencer_id=%s',
             'products': 'c.product_id=%s'}[kind]
    relationships = query(
        'SELECT c.campaign_id,c.campaign_name,c.status,i.influencer_id,i.name,ci.contract_status,'
        'ci.sample_sent,ci.referral_code,ci.commission_rate,ci.sale_price AS override_price,COALESCE(ci.sale_price,c.sale_price) AS sale_price,'
        'COALESCE(s.total_sales,0) AS total_sales,COALESCE(s.qty,0) AS total_quantity,'
        'ROUND(COALESCE(s.total_sales,0)*COALESCE(ci.commission_rate,0)/100,0) AS estimated_commission '
        'FROM campaign c LEFT JOIN campaign_influencer ci ON ci.campaign_id=c.campaign_id '
        'LEFT JOIN influencer i ON i.influencer_id=ci.influencer_id '
        'LEFT JOIN (SELECT campaign_id,influencer_id,SUM(sales_amount) total_sales,SUM(quantity) qty '
        'FROM v_sale GROUP BY campaign_id,influencer_id) s '
        'ON s.campaign_id=ci.campaign_id AND s.influencer_id=ci.influencer_id '
        f'WHERE {where} ORDER BY c.campaign_id DESC,i.influencer_id', params)
    contents = query('SELECT ct.*,c.campaign_name,i.name FROM content ct '
                     'JOIN campaign c ON c.campaign_id=ct.campaign_id '
                     'JOIN influencer i ON i.influencer_id=ct.influencer_id '
                     'JOIN campaign_influencer ci ON ci.campaign_id=ct.campaign_id AND ci.influencer_id=ct.influencer_id '
                     f'WHERE {where} ORDER BY ct.upload_date DESC NULLS LAST,ct.content_id DESC', params)
    condition, owner_params = scope()
    # Admins also select creators from the campaign's own workspace.
    if kind == 'campaigns':
        condition, owner_params = 'seller_id IS NOT DISTINCT FROM %s', [record['seller_id']]
    return render_template('catalog/detail.html', kind=kind, cfg=cfg, record=record,
                           relationships=relationships, contents=contents,
                           influencers=query('SELECT influencer_id,name FROM influencer WHERE is_active=TRUE AND '
                                             + condition + ' ORDER BY name', owner_params))
