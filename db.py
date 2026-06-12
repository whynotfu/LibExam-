import psycopg2
import psycopg2.extras
from flask import g, current_app


def get_db():
    if 'db' not in g:
        cfg = current_app.config
        g.db = psycopg2.connect(
            host=cfg['PG_HOST'],
            port=cfg['PG_PORT'],
            user=cfg['PG_USER'],
            password=cfg['PG_PASSWORD'],
            dbname=cfg['PG_DB'],
        )
    return g.db


def get_cursor(conn):
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)
