from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from db import get_db, get_cursor

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _admin_required():
    if not current_user.is_authenticated or not current_user.is_admin():
        flash('У вас недостаточно прав для выполнения данного действия', 'danger')
        return False
    return True


# ─── Список заявок ───────────────────────────────────────────────

@admin_bp.route('/role-requests')
@login_required
def role_requests():
    if not _admin_required():
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)
    cur.execute(
        '''SELECT rr.id, rr.reason, rr.status, rr.created_at,
                  u.id AS user_id, u.last_name, u.first_name, u.middle_name, u.login,
                  r_cur.name AS current_role,
                  r_req.name AS requested_role
           FROM role_requests rr
           JOIN users u ON u.id = rr.user_id
           JOIN roles r_cur ON r_cur.id = u.role_id
           JOIN roles r_req ON r_req.id = rr.requested_role_id
           WHERE rr.status = 'pending'
           ORDER BY rr.created_at ASC''',
    )
    requests_list = cur.fetchall()

    cur.execute("SELECT COUNT(*) AS cnt FROM role_requests WHERE status='pending'")
    pending_count = cur.fetchone()['cnt']
    cur.close()

    return render_template('admin/role_requests.html',
                           requests=requests_list,
                           pending_count=pending_count)


# ─── Одобрить ────────────────────────────────────────────────────

@admin_bp.route('/role-requests/<int:req_id>/approve', methods=['POST'])
@login_required
def approve_role(req_id):
    if not _admin_required():
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)
    cur.execute("SELECT * FROM role_requests WHERE id = %s", (req_id,))
    req = cur.fetchone()
    if req and req['status'] == 'pending':
        cur.execute("UPDATE users SET role_id = %s WHERE id = %s",
                    (req['requested_role_id'], req['user_id']))
        cur.execute("UPDATE role_requests SET status = 'approved' WHERE id = %s", (req_id,))
        db.commit()
        flash('Заявка одобрена, роль изменена', 'success')
    cur.close()
    return redirect(url_for('admin.role_requests'))


# ─── Отклонить ───────────────────────────────────────────────────

@admin_bp.route('/role-requests/<int:req_id>/reject', methods=['POST'])
@login_required
def reject_role(req_id):
    if not _admin_required():
        return redirect(url_for('books.index'))

    db = get_db()
    cur = get_cursor(db)
    cur.execute("UPDATE role_requests SET status = 'rejected' WHERE id = %s AND status='pending'",
                (req_id,))
    db.commit()
    cur.close()
    flash('Заявка отклонена', 'warning')
    return redirect(url_for('admin.role_requests'))


# ─── Вспомогательная функция для шаблонов ────────────────────────

def pending_requests_count():
    """Используется в base.html через context_processor."""
    if not current_user.is_authenticated or not current_user.is_admin():
        return 0
    db = get_db()
    cur = get_cursor(db)
    cur.execute("SELECT COUNT(*) AS cnt FROM role_requests WHERE status='pending'")
    cnt = cur.fetchone()['cnt']
    cur.close()
    return cnt
