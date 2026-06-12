import bleach
import markdown2
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, abort)
from flask_login import login_required, current_user

from db import get_db, get_cursor

reviews_bp = Blueprint('reviews', __name__)

RATING_LABELS = {5: 'отлично', 4: 'хорошо', 3: 'удовлетворительно',
                 2: 'неудовлетворительно', 1: 'плохо', 0: 'ужасно'}

ALLOWED_TAGS = list(bleach.sanitizer.ALLOWED_TAGS) + [
    'p', 'br', 'pre', 'code', 'blockquote', 'ul', 'ol', 'li',
]


def _sanitize(text):
    html = markdown2.markdown(text)
    return bleach.clean(html, tags=ALLOWED_TAGS, strip=True)


@reviews_bp.route('/books/<int:book_id>/review', methods=['GET', 'POST'])
@login_required
def add(book_id):
    db = get_db()
    cur = get_cursor(db)

    cur.execute('SELECT id, title FROM books WHERE id = %s', (book_id,))
    book = cur.fetchone()
    if book is None:
        cur.close()
        abort(404)

    cur.execute(
        'SELECT id FROM reviews WHERE book_id = %s AND user_id = %s',
        (book_id, current_user.id)
    )
    if cur.fetchone():
        cur.close()
        flash('Вы уже оставляли рецензию на эту книгу', 'warning')
        return redirect(url_for('books.view', book_id=book_id))

    if request.method == 'POST':
        rating = request.form.get('rating', '').strip()
        text = request.form.get('text', '').strip()

        if not rating or not text:
            cur.close()
            flash('Заполните все поля', 'danger')
            return render_template('reviews/add.html', book=book,
                                   rating_labels=RATING_LABELS, form_data=request.form)

        try:
            rating_int = int(rating)
            if rating_int not in RATING_LABELS:
                raise ValueError
        except ValueError:
            cur.close()
            flash('Некорректное значение оценки', 'danger')
            return render_template('reviews/add.html', book=book,
                                   rating_labels=RATING_LABELS, form_data=request.form)

        text_clean = _sanitize(text)
        try:
            cur.execute(
                '''INSERT INTO reviews (book_id, user_id, rating, text, status_id)
                   VALUES (%s, %s, %s, %s, 1)''',
                (book_id, current_user.id, rating_int, text_clean)
            )
            db.commit()
            flash('Рецензия отправлена на модерацию', 'success')
            return redirect(url_for('books.view', book_id=book_id))
        except Exception:
            db.rollback()
            flash('При сохранении рецензии возникла ошибка', 'danger')
            return render_template('reviews/add.html', book=book,
                                   rating_labels=RATING_LABELS, form_data=request.form)
        finally:
            cur.close()

    cur.close()
    return render_template('reviews/add.html', book=book,
                           rating_labels=RATING_LABELS, form_data={})


@reviews_bp.route('/my-reviews')
@login_required
def my_reviews():
    if not current_user.is_user():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)
    cur.execute(
        '''SELECT r.*, b.title AS book_title, rs.name AS status_name
           FROM reviews r
           JOIN books b ON b.id = r.book_id
           JOIN review_statuses rs ON rs.id = r.status_id
           WHERE r.user_id = %s
           ORDER BY r.created_at DESC''',
        (current_user.id,)
    )
    reviews = cur.fetchall()
    cur.close()

    return render_template('reviews/my_reviews.html', reviews=reviews,
                           rating_labels=RATING_LABELS)
