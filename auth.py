from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash

from models import User
from db import get_db, get_cursor

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('books.index'))

    if request.method == 'POST':
        login_val = request.form.get('login', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))

        user = User.get_by_login(login_val)

        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('books.index'))

        flash('Невозможно аутентифицироваться с указанными логином и паролем', 'danger')

    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    next_page = request.referrer or url_for('books.index')
    return redirect(next_page)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('books.index'))

    if request.method == 'POST':
        login_val    = request.form.get('login', '').strip()
        password     = request.form.get('password', '')
        password2    = request.form.get('password2', '')
        last_name    = request.form.get('last_name', '').strip()
        first_name   = request.form.get('first_name', '').strip()
        middle_name  = request.form.get('middle_name', '').strip() or None

        errors = []
        if not login_val:
            errors.append('Введите логин.')
        if not last_name:
            errors.append('Введите фамилию.')
        if not first_name:
            errors.append('Введите имя.')
        if len(password) < 6:
            errors.append('Пароль должен быть не короче 6 символов.')
        if password != password2:
            errors.append('Пароли не совпадают.')

        if not errors and User.get_by_login(login_val):
            errors.append('Пользователь с таким логином уже существует.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('register.html', form=request.form)

        db = get_db()
        cur = get_cursor(db)
        try:
            # role_id=3 — пользователь
            cur.execute(
                '''INSERT INTO users (login, password_hash, last_name, first_name, middle_name, role_id)
                   VALUES (%s, %s, %s, %s, %s, 3) RETURNING id''',
                (login_val, generate_password_hash(password),
                 last_name, first_name, middle_name)
            )
            db.commit()
            flash('Регистрация прошла успешно. Войдите в систему.', 'success')
            return redirect(url_for('auth.login'))
        except Exception:
            db.rollback()
            flash('Ошибка при регистрации. Попробуйте ещё раз.', 'danger')
            return render_template('register.html', form=request.form)
        finally:
            cur.close()

    return render_template('register.html', form={})


@auth_bp.route('/request-role', methods=['GET', 'POST'])
@login_required
def request_role():
    if current_user.is_admin():
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)

    # Проверяем, нет ли уже активной заявки
    cur.execute(
        "SELECT id FROM role_requests WHERE user_id = %s AND status = 'pending'",
        (current_user.id,)
    )
    existing = cur.fetchone()

    # Роли с бо́льшими привилегиями (меньший id = выше по иерархии)
    cur.execute("SELECT id, name FROM roles WHERE id < %s ORDER BY id", (current_user.role_id,))
    available_roles = cur.fetchall()

    if request.method == 'POST' and not existing:
        requested_role_id = request.form.get('role_id', '').strip()
        reason = request.form.get('reason', '').strip()

        if not requested_role_id or not reason:
            flash('Заполните все поля.', 'danger')
        else:
            try:
                cur.execute(
                    "INSERT INTO role_requests (user_id, requested_role_id, reason) VALUES (%s, %s, %s)",
                    (current_user.id, int(requested_role_id), reason)
                )
                db.commit()
                flash('Заявка отправлена администратору.', 'success')
                cur.close()
                return redirect(url_for('books.index'))
            except Exception:
                db.rollback()
                flash('Ошибка при отправке заявки.', 'danger')

    cur.close()
    return render_template('request_role.html', existing=existing, available_roles=available_roles)
