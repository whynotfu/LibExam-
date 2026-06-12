from flask_login import UserMixin
from db import get_db, get_cursor


class User(UserMixin):
    def __init__(self, id, login, password_hash, last_name, first_name, middle_name, role_id, role_name):
        self.id = id
        self.login = login
        self.password_hash = password_hash
        self.last_name = last_name
        self.first_name = first_name
        self.middle_name = middle_name
        self.role_id = role_id
        self.role_name = role_name

    @property
    def full_name(self):
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return ' '.join(parts)

    def is_admin(self):
        return self.role_name == 'администратор'

    def is_moderator(self):
        return self.role_name == 'модератор'

    def is_user(self):
        return self.role_name == 'пользователь'

    def can_edit_books(self):
        return self.role_name in ('администратор', 'модератор')

    def can_delete_books(self):
        return self.role_name == 'администратор'

    def can_add_books(self):
        return self.role_name == 'администратор'

    @staticmethod
    def _from_row(row):
        if row is None:
            return None
        return User(
            row['id'], row['login'], row['password_hash'],
            row['last_name'], row['first_name'], row['middle_name'],
            row['role_id'], row['role_name']
        )

    @staticmethod
    def get_by_id(user_id):
        db = get_db()
        cur = get_cursor(db)
        cur.execute(
            '''SELECT u.*, r.name AS role_name
               FROM users u JOIN roles r ON u.role_id = r.id
               WHERE u.id = %s''',
            (user_id,)
        )
        row = cur.fetchone()
        cur.close()
        return User._from_row(row)

    @staticmethod
    def get_by_login(login):
        db = get_db()
        cur = get_cursor(db)
        cur.execute(
            '''SELECT u.*, r.name AS role_name
               FROM users u JOIN roles r ON u.role_id = r.id
               WHERE u.login = %s''',
            (login,)
        )
        row = cur.fetchone()
        cur.close()
        return User._from_row(row)
