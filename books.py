import os
import hashlib
import urllib.request
import urllib.error

import bleach
import markdown2
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, abort, current_app)
from flask_login import login_required, current_user

from db import get_db, get_cursor

_URL_ALLOWED_TYPES = {'image/jpeg', 'image/png', 'image/gif', 'image/webp'}
_URL_EXT_MAP = {
    'image/jpeg': '.jpg', 'image/png': '.png',
    'image/gif': '.gif', 'image/webp': '.webp',
}
_URL_MAX_BYTES = 5 * 1024 * 1024  # 5 MB

books_bp = Blueprint('books', __name__)

ALLOWED_TAGS = list(bleach.sanitizer.ALLOWED_TAGS) + [
    'p', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'pre', 'code', 'blockquote', 'ul', 'ol', 'li', 'hr',
]


def _sanitize(text):
    html = markdown2.markdown(text, extras=['fenced-code-blocks', 'tables'])
    return bleach.clean(html, tags=ALLOWED_TAGS, strip=True)


def _get_genres():
    db = get_db()
    cur = get_cursor(db)
    cur.execute('SELECT id, name FROM genres ORDER BY name')
    genres = cur.fetchall()
    cur.close()
    return genres


def _get_book(book_id):
    db = get_db()
    cur = get_cursor(db)
    cur.execute('SELECT * FROM books WHERE id = %s', (book_id,))
    book = cur.fetchone()
    cur.close()
    return book


def _get_book_genres(book_id):
    db = get_db()
    cur = get_cursor(db)
    cur.execute(
        '''SELECT g.id, g.name FROM genres g
           JOIN book_genres bg ON bg.genre_id = g.id
           WHERE bg.book_id = %s''',
        (book_id,)
    )
    genres = cur.fetchall()
    cur.close()
    return genres


def _get_cover(book_id):
    db = get_db()
    cur = get_cursor(db)
    cur.execute('SELECT * FROM covers WHERE book_id = %s', (book_id,))
    cover = cur.fetchone()
    cur.close()
    return cover


# ───────────────────────── Главная / список книг ─────────────────────────

@books_bp.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = current_app.config['PER_PAGE']
    offset = (page - 1) * per_page

    db = get_db()
    cur = get_cursor(db)

    cur.execute('SELECT COUNT(*) AS cnt FROM books')
    total = cur.fetchone()['cnt']

    cur.execute(
        '''SELECT b.*,
                  COALESCE(AVG(r.rating), 0) AS avg_rating,
                  COUNT(r.id) AS review_count,
                  c.filename AS cover_filename
           FROM books b
           LEFT JOIN reviews r ON r.book_id = b.id AND r.status_id = 2
           LEFT JOIN covers c ON c.book_id = b.id
           GROUP BY b.id, c.filename
           ORDER BY b.year DESC
           LIMIT %s OFFSET %s''',
        (per_page, offset)
    )
    books = cur.fetchall()

    for book in books:
        cur.execute(
            '''SELECT g.name FROM genres g
               JOIN book_genres bg ON bg.genre_id = g.id
               WHERE bg.book_id = %s''',
            (book['id'],)
        )
        book['genres'] = [row['name'] for row in cur.fetchall()]

    cur.close()
    total_pages = (total + per_page - 1) // per_page

    return render_template(
        'books/index.html',
        books=books,
        page=page,
        total_pages=total_pages,
    )


# ───────────────────────── Просмотр книги ─────────────────────────

@books_bp.route('/books/<int:book_id>')
def view(book_id):
    book = _get_book(book_id)
    if book is None:
        abort(404)

    book = dict(book)
    book['description_html'] = markdown2.markdown(
        book['description'], extras=['fenced-code-blocks', 'tables']
    )
    book['genres'] = _get_book_genres(book_id)
    cover = _get_cover(book_id)

    db = get_db()
    cur = get_cursor(db)

    cur.execute(
        '''SELECT r.*, u.last_name, u.first_name, u.middle_name
           FROM reviews r
           JOIN users u ON u.id = r.user_id
           WHERE r.book_id = %s AND r.status_id = 2
           ORDER BY r.created_at DESC''',
        (book_id,)
    )
    reviews = [dict(row) for row in cur.fetchall()]
    for rev in reviews:
        rev['text_html'] = markdown2.markdown(rev['text'])

    user_review = None
    if current_user.is_authenticated:
        cur.execute(
            '''SELECT r.*, rs.name AS status_name
               FROM reviews r
               JOIN review_statuses rs ON rs.id = r.status_id
               WHERE r.book_id = %s AND r.user_id = %s''',
            (book_id, current_user.id)
        )
        row = cur.fetchone()
        user_review = dict(row) if row else None

    cur.close()

    return render_template(
        'books/view.html',
        book=book,
        cover=cover,
        reviews=reviews,
        user_review=user_review,
    )


# ───────────────────────── Добавление книги ─────────────────────────

@books_bp.route('/books/add', methods=['GET', 'POST'])
@login_required
def add():
    if not current_user.can_add_books():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return redirect(url_for('books.index'))

    genres = _get_genres()
    form_data = {}
    selected_genres = []

    if request.method == 'POST':
        form_data = request.form.to_dict()
        selected_genres = request.form.getlist('genres')
        cover_file = request.files.get('cover')
        cover_source = form_data.get('cover_source', 'file')
        cover_url = form_data.get('cover_url', '').strip()

        if _validate_book_form(form_data, cover_file, is_add=True):
            flash('При сохранении данных возникла ошибка. Проверьте корректность введённых данных.', 'danger')
            return render_template('books/add.html', genres=genres,
                                   form_data=form_data, selected_genres=selected_genres)

        db = get_db()
        cur = get_cursor(db)
        try:
            description_clean = _sanitize(form_data['description'])

            cur.execute(
                '''INSERT INTO books (title, description, year, publisher, author, pages)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING id''',
                (form_data['title'], description_clean, int(form_data['year']),
                 form_data['publisher'], form_data['author'], int(form_data['pages']))
            )
            book_id = cur.fetchone()['id']

            for genre_id in selected_genres:
                cur.execute(
                    'INSERT INTO book_genres (book_id, genre_id) VALUES (%s, %s)',
                    (book_id, int(genre_id))
                )

            if cover_source == 'url' and cover_url:
                _save_cover_from_url(cur, cover_url, book_id)
            elif cover_file and cover_file.filename:
                _save_cover(cur, cover_file, book_id)
            else:
                _save_cover_from_url(cur, cover_url, book_id)

            db.commit()
            flash('Книга успешно добавлена', 'success')
            return redirect(url_for('books.view', book_id=book_id))

        except ValueError as e:
            db.rollback()
            flash(str(e), 'danger')
            return render_template('books/add.html', genres=genres,
                                   form_data=form_data, selected_genres=selected_genres)
        except Exception:
            db.rollback()
            flash('При сохранении данных возникла ошибка. Проверьте корректность введённых данных.', 'danger')
            return render_template('books/add.html', genres=genres,
                                   form_data=form_data, selected_genres=selected_genres)
        finally:
            cur.close()

    return render_template('books/add.html', genres=genres,
                           form_data=form_data, selected_genres=selected_genres)


# ───────────────────────── Редактирование книги ─────────────────────────

@books_bp.route('/books/<int:book_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(book_id):
    if not current_user.can_edit_books():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return redirect(url_for('books.index'))

    book = _get_book(book_id)
    if book is None:
        abort(404)

    genres = _get_genres()
    book_genre_ids = [str(g['id']) for g in _get_book_genres(book_id)]

    cover = _get_cover(book_id)

    if request.method == 'POST':
        form_data = request.form.to_dict()
        selected_genres = request.form.getlist('genres')
        cover_file = request.files.get('cover')
        cover_source = form_data.get('cover_source', 'file')
        cover_url = form_data.get('cover_url', '').strip()

        if _validate_book_form(form_data, None, is_add=False):
            flash('При сохранении данных возникла ошибка. Проверьте корректность введённых данных.', 'danger')
            return render_template('books/edit.html', book=book, genres=genres,
                                   form_data=form_data, selected_genres=selected_genres,
                                   cover=cover)

        db = get_db()
        cur = get_cursor(db)
        try:
            description_clean = _sanitize(form_data['description'])

            cur.execute(
                '''UPDATE books SET title=%s, description=%s, year=%s,
                   publisher=%s, author=%s, pages=%s WHERE id=%s''',
                (form_data['title'], description_clean, int(form_data['year']),
                 form_data['publisher'], form_data['author'], int(form_data['pages']), book_id)
            )

            cur.execute('DELETE FROM book_genres WHERE book_id = %s', (book_id,))
            for genre_id in selected_genres:
                cur.execute(
                    'INSERT INTO book_genres (book_id, genre_id) VALUES (%s, %s)',
                    (book_id, int(genre_id))
                )

            # Replace cover if provided
            if cover_source == 'url' and cover_url:
                _save_cover_from_url(cur, cover_url, book_id)
            elif cover_file and cover_file.filename:
                _save_cover(cur, cover_file, book_id)

            db.commit()
            flash('Данные книги успешно обновлены', 'success')
            return redirect(url_for('books.view', book_id=book_id))

        except ValueError as e:
            db.rollback()
            flash(str(e), 'danger')
            return render_template('books/edit.html', book=book, genres=genres,
                                   form_data=form_data, selected_genres=selected_genres,
                                   cover=cover)
        except Exception:
            db.rollback()
            flash('При сохранении данных возникла ошибка. Проверьте корректность введённых данных.', 'danger')
            return render_template('books/edit.html', book=book, genres=genres,
                                   form_data=form_data, selected_genres=selected_genres,
                                   cover=cover)
        finally:
            cur.close()

    form_data = {k: str(book[k]) if book[k] is not None else '' for k in
                 ('title', 'description', 'year', 'publisher', 'author', 'pages')}
    return render_template('books/edit.html', book=book, genres=genres,
                           form_data=form_data, selected_genres=book_genre_ids,
                           cover=cover)


# ───────────────────────── Удаление книги ─────────────────────────

@books_bp.route('/books/<int:book_id>/delete', methods=['POST'])
@login_required
def delete(book_id):
    if not current_user.can_delete_books():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return redirect(url_for('books.index'))

    book = _get_book(book_id)
    if book is None:
        abort(404)

    cover = _get_cover(book_id)

    db = get_db()
    cur = get_cursor(db)
    try:
        cur.execute('DELETE FROM books WHERE id = %s', (book_id,))
        db.commit()

        if cover:
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], cover['filename'])
            if os.path.exists(filepath):
                os.remove(filepath)

        flash(f'Книга «{book["title"]}» успешно удалена', 'success')
    except Exception:
        db.rollback()
        flash('Не удалось удалить книгу', 'danger')
    finally:
        cur.close()

    return redirect(url_for('books.index'))


# ───────────────────────── Вспомогательные функции ─────────────────────────

def _validate_book_form(form_data, cover_file, is_add):
    has_error = False
    for field in ('title', 'description', 'year', 'publisher', 'author', 'pages'):
        if not form_data.get(field, '').strip():
            has_error = True
    try:
        int(form_data.get('year', ''))
        int(form_data.get('pages', ''))
    except ValueError:
        has_error = True
    if is_add:
        has_file = cover_file and cover_file.filename
        has_url = form_data.get('cover_url', '').strip()
        if not has_file and not has_url:
            has_error = True
    return has_error


def _save_cover_from_url(cur, url, book_id):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content_type = resp.headers.get_content_type()
            if content_type not in _URL_ALLOWED_TYPES:
                raise ValueError(f'Неподдерживаемый тип изображения: {content_type}')
            file_data = resp.read(_URL_MAX_BYTES + 1)
    except urllib.error.URLError as e:
        raise ValueError(f'Не удалось загрузить изображение: {e.reason}')

    if len(file_data) > _URL_MAX_BYTES:
        raise ValueError('Файл слишком большой (максимум 5 МБ)')

    md5 = hashlib.md5(file_data).hexdigest()
    ext = _URL_EXT_MAP.get(content_type, '.jpg')

    cur.execute('SELECT id, filename FROM covers WHERE md5_hash = %s', (md5,))
    existing = cur.fetchone()
    if existing:
        cur.execute('UPDATE covers SET book_id = %s WHERE id = %s', (book_id, existing['id']))
    else:
        cur.execute(
            'INSERT INTO covers (filename, mime_type, md5_hash, book_id) VALUES (%s, %s, %s, %s) RETURNING id',
            ('tmp', content_type, md5, book_id)
        )
        cover_id = cur.fetchone()['id']
        filename = f'{cover_id}{ext}'
        cur.execute('UPDATE covers SET filename = %s WHERE id = %s', (filename, cover_id))
        upload_folder = current_app.config['UPLOAD_FOLDER']
        with open(os.path.join(upload_folder, filename), 'wb') as f:
            f.write(file_data)


def _save_cover(cur, cover_file, book_id):
    file_data = cover_file.read()
    md5 = hashlib.md5(file_data).hexdigest()
    mime_type = cover_file.mimetype

    cur.execute('SELECT id, filename FROM covers WHERE md5_hash = %s', (md5,))
    existing = cur.fetchone()

    if existing:
        cur.execute('UPDATE covers SET book_id = %s WHERE id = %s', (book_id, existing['id']))
    else:
        cur.execute(
            'INSERT INTO covers (filename, mime_type, md5_hash, book_id) VALUES (%s, %s, %s, %s) RETURNING id',
            ('tmp', mime_type, md5, book_id)
        )
        cover_id = cur.fetchone()['id']
        ext = os.path.splitext(cover_file.filename)[1].lower() or '.jpg'
        filename = f'{cover_id}{ext}'
        cur.execute('UPDATE covers SET filename = %s WHERE id = %s', (filename, cover_id))

        upload_folder = current_app.config['UPLOAD_FOLDER']
        with open(os.path.join(upload_folder, filename), 'wb') as f:
            f.write(file_data)
