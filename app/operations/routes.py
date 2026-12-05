from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.auth.routes import login_required
from app.db import query
from app.tenancy import scope
from app.validation import ValidationError
from .services import save_content, save_participation, set_sample

bp = Blueprint('operations', __name__, url_prefix='/admin')


@bp.post('/campaigns/<int:campaign_id>/participation')
@login_required
def participation(campaign_id):
    try:
        save_participation(campaign_id, request.form)
        flash('참여 정보를 저장했습니다. 신규 참여에는 고유 링크가 발급됩니다.', 'success')
    except ValidationError as error:
        flash(str(error), 'error')
    return redirect(url_for('catalog.detail', kind='campaigns', item_id=campaign_id))


@bp.get('/samples')
@login_required
def samples():
    condition, params = scope('c.seller_id')
    where = [condition]
    if request.args.get('sent') in ('0', '1'):
        where.append('ci.sample_sent=%s')
        params.append(request.args['sent'] == '1')
    for key, column in [('campaign_id', 'ci.campaign_id'), ('influencer_id', 'ci.influencer_id')]:
        if request.args.get(key, type=int):
            where.append(column + '=%s')
            params.append(request.args.get(key, type=int))
    rows = query('SELECT ci.*,c.campaign_name,i.name,i.address,i.contact '
                 'FROM campaign_influencer ci JOIN campaign c ON c.campaign_id=ci.campaign_id '
                 'JOIN influencer i ON i.influencer_id=ci.influencer_id WHERE '
                 + ' AND '.join(where) + ' ORDER BY ci.sample_sent,c.campaign_id DESC,i.influencer_id', params)
    return render_template('operations/samples.html', rows=rows)


@bp.post('/samples/<int:campaign_id>/<int:influencer_id>')
@login_required
def sample(campaign_id, influencer_id):
    try:
        set_sample(campaign_id, influencer_id, request.form)
        flash('샘플 발송 상태를 저장했습니다.', 'success')
    except ValidationError as error:
        flash(str(error), 'error')
    return redirect(url_for('operations.samples'))


@bp.get('/contents')
@login_required
def contents():
    condition, params = scope('c.seller_id')
    where = [condition]
    for key in ('campaign_id', 'influencer_id'):
        value = request.args.get(key, type=int)
        if value:
            where.append(f'ct.{key}=%s')
            params.append(value)
    value = request.args.get('content_type')
    if value in ('릴스', '피드', '스토리', '블로그'):
        where.append('ct.content_type=%s')
        params.append(value)
    rows = query('SELECT ct.*,c.campaign_name,i.name FROM content ct '
                 'JOIN campaign c ON c.campaign_id=ct.campaign_id '
                 'JOIN influencer i ON i.influencer_id=ct.influencer_id WHERE '
                 + ' AND '.join(where) + ' ORDER BY ct.upload_date DESC NULLS LAST,ct.content_id DESC', params)
    condition, params = scope()
    return render_template('operations/contents.html', rows=rows,
                           campaigns=query('SELECT campaign_id,campaign_name FROM campaign WHERE '+condition+' ORDER BY campaign_id DESC',params),
                           influencers=query('SELECT influencer_id,name FROM influencer WHERE '+condition+' ORDER BY name',params))


@bp.route('/contents/new', methods=['GET', 'POST'])
@bp.route('/contents/<int:content_id>/edit', methods=['GET', 'POST'])
@login_required
def content_form(content_id=None):
    condition, params = scope('c.seller_id')
    record = query('SELECT ct.* FROM content ct JOIN campaign c ON c.campaign_id=ct.campaign_id '
                   f'WHERE ct.content_id=%s AND {condition}', [content_id]+params, one=True) if content_id else {}
    if content_id and not record:
        abort(404)
    code = 200
    if request.method == 'POST':
        try:
            save_content(request.form, content_id)
            flash('콘텐츠 이력을 저장했습니다.', 'success')
            return redirect(url_for('operations.contents'))
        except ValidationError as error:
            flash(str(error), 'error')
            record, code = request.form, 400
    relationships = query('SELECT ci.campaign_id,ci.influencer_id,c.campaign_name,i.name '
                           'FROM campaign_influencer ci JOIN campaign c ON c.campaign_id=ci.campaign_id '
                           'JOIN influencer i ON i.influencer_id=ci.influencer_id WHERE '+condition+' ORDER BY c.campaign_id DESC,i.name',params)
    return render_template('operations/content_form.html', record=record, content_id=content_id,
                           relationships=relationships), code
