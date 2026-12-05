from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.auth.routes import login_required
from app.db import query
from app.tenancy import scope
from app.validation import day, today, ValidationError
from .services import cancel_order, create_order, get_offer, validate_offer

bp = Blueprint('orders', __name__)


@bp.get('/')
def storefront():
    return render_template('public/landing.html')


@bp.get('/campaign/<int:campaign_id>')
def public_campaign(campaign_id):
    # Campaign IDs are management identifiers, never a public comparison catalog.
    abort(404)


@bp.route('/buy/<code>', methods=['GET', 'POST'])
def buy(code):
    offer = get_offer(code)
    try:
        validate_offer(offer)
    except ValidationError as error:
        return render_template('error.html', message=str(error), isolated=True), 409
    status = 200
    if request.method == 'POST':
        try:
            order_id = create_order(code, request.form)
            session['receipt_ids'] = (session.get('receipt_ids', []) + [order_id])[-10:]
            return redirect(url_for('orders.receipt', order_id=order_id))
        except ValidationError as error:
            flash(str(error), 'error')
            status = 400
    return render_template('public/buy.html', offer=offer, isolated=True), status


@bp.get('/receipt/<int:order_id>')
def receipt(order_id):
    if order_id not in session.get('receipt_ids', []):
        abort(404)
    record = query('SELECT o.order_id,o.quantity,o.unit_price,o.ordered_at,o.status,p.product_name,c.campaign_name,ci.referral_code '
                   'FROM orders o JOIN campaign c ON c.campaign_id=o.campaign_id '
                   'JOIN campaign_influencer ci ON ci.campaign_id=o.campaign_id AND ci.influencer_id=o.influencer_id '
                   'JOIN product p ON p.product_id=c.product_id WHERE o.order_id=%s', (order_id,), one=True)
    if not record:
        abort(404)
    return render_template('public/receipt.html', record=record, isolated=True)


@bp.get('/admin/orders')
@login_required
def listing():
    page = max(1, min(request.args.get('page', 1, type=int), 100000))
    condition, params = scope('c.seller_id')
    conditions = [condition]
    for key in ('order_id', 'campaign_id', 'influencer_id', 'customer_id'):
        value = request.args.get(key, type=int)
        if value:
            conditions.append(f'o.{key}=%s')
            params.append(value)
    state = request.args.get('status')
    if state in ('결제완료', '취소'):
        conditions.append('o.status=%s')
        params.append(state)
    try:
        start, end = day(request.args, 'start_date', False), day(request.args, 'end_date', False)
        if start and end and start > end:
            raise ValidationError('조회 기간의 시작일과 종료일을 확인해 주세요.')
    except ValidationError as error:
        return render_template('error.html', message=str(error)), 400
    if start:
        conditions.append('o.ordered_at >= %s')
        params.append(start)
    if end:
        conditions.append("o.ordered_at < (%s::date + INTERVAL '1 day')")
        params.append(end)
    where = ' AND '.join(conditions)
    count = query('SELECT COUNT(*) n FROM orders o JOIN campaign c ON c.campaign_id=o.campaign_id WHERE ' + where, params, one=True)['n']
    rows = query('SELECT o.*,cu.customer_name,cu.phone,c.campaign_name,p.product_name,i.name '
                 'FROM orders o JOIN customer cu ON cu.customer_id=o.customer_id '
                 'JOIN campaign c ON c.campaign_id=o.campaign_id JOIN product p ON p.product_id=c.product_id '
                 'JOIN influencer i ON i.influencer_id=o.influencer_id WHERE ' + where
                 + ' ORDER BY o.ordered_at DESC,o.order_id DESC LIMIT 20 OFFSET %s', params + [(page - 1) * 20])
    condition, owner_params = scope()
    return render_template('orders/list.html', rows=rows, count=count, page=page,
                           campaigns=query('SELECT campaign_id,campaign_name FROM campaign WHERE '+condition,owner_params),
                           influencers=query('SELECT influencer_id,name FROM influencer WHERE '+condition,owner_params))


@bp.get('/admin/orders/<int:order_id>')
@login_required
def detail(order_id):
    condition, params = scope('c.seller_id')
    record = query('SELECT o.*,cu.customer_name,cu.phone,c.campaign_name,p.product_name,i.name '
                   'FROM orders o JOIN customer cu ON cu.customer_id=o.customer_id '
                   'JOIN campaign c ON c.campaign_id=o.campaign_id JOIN product p ON p.product_id=c.product_id '
                   f'JOIN influencer i ON i.influencer_id=o.influencer_id WHERE o.order_id=%s AND {condition}', [order_id]+params, one=True)
    if not record:
        abort(404)
    return render_template('orders/detail.html', record=record)


@bp.post('/admin/orders/<int:order_id>/cancel')
@login_required
def cancel(order_id):
    changed = cancel_order(order_id)
    flash('주문을 취소했습니다.' if changed else '이미 취소된 주문입니다.', 'success')
    return redirect(url_for('orders.detail', order_id=order_id))
