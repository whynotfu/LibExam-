import markdown2
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, abort, request, current_app)
from flask_login import login_required, current_user

from db import get_db, get_cursor

moderation_bp = Blueprint('moderation', __name__, url_prefix='/moderation')


def _check_moderator():
    if not current_user.is_authenticated or not current_user.is_moderator():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return False
    return True


@moderation_bp.route('/')
@login_required
def index():
    if not _check_moderator():
        return redirect(url_for('books.index'))

    page = request.args.get('page', 1, type=int)
    per_page = current_app.config['PER_PAGE']
    offset = (page - 1) * per_page

    db = get_db()
    cur = get_cursor(db)

    cur.execute("SELECT COUNT(*) AS cnt FROM reviews WHERE status_id = 1")
    total = cur.fetchone()['cnt']

    cur.execute(
        '''SELECT r.id, r.rating, r.created_at,
                  b.id AS book_id, b.title AS book_title,
                  u.last_name, u.first_name, u.middle_name
           FROM reviews r
           JOIN books b ON b.id = r.book_id
           JOIN users u ON u.id = r.user_id
           WHERE r.status_id = 1
           ORDER BY r.created_at ASC
           LIMIT %s OFFSET %s''',
        (per_page, offset)
    )
    reviews = cur.fetchall()
    cur.close()

    total_pages = (total + per_page - 1) // per_page

    return render_template('moderation/list.html', reviews=reviews,
                           page=page, total_pages=total_pages)


@moderation_bp.route('/<int:review_id>')
@login_required
def view(review_id):
    if not _check_moderator():
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)
    cur.execute(
        '''SELECT r.*, b.title AS book_title, b.id AS book_id,
                  u.last_name, u.first_name, u.middle_name,
                  rs.name AS status_name
           FROM reviews r
           JOIN books b ON b.id = r.book_id
           JOIN users u ON u.id = r.user_id
           JOIN review_statuses rs ON rs.id = r.status_id
           WHERE r.id = %s''',
        (review_id,)
    )
    review = cur.fetchone()
    cur.close()

    if review is None:
        abort(404)

    review = dict(review)
    review['text_html'] = markdown2.markdown(review['text'])

    return render_template('moderation/view.html', review=review)


@moderation_bp.route('/<int:review_id>/approve', methods=['POST'])
@login_required
def approve(review_id):
    if not _check_moderator():
        return redirect(url_for('books.index'))
    _set_status(review_id, 2)
    flash('Рецензия одобрена', 'success')
    return redirect(url_for('moderation.index'))


@moderation_bp.route('/<int:review_id>/reject', methods=['POST'])
@login_required
def reject(review_id):
    if not _check_moderator():
        return redirect(url_for('books.index'))
    _set_status(review_id, 3)
    flash('Рецензия отклонена', 'warning')
    return redirect(url_for('moderation.index'))


def _set_status(review_id, status_id):
    db = get_db()
    cur = get_cursor(db)
    cur.execute('UPDATE reviews SET status_id = %s WHERE id = %s', (status_id, review_id))
    db.commit()
    cur.close()
