"""
Apply schema.sql and seed initial data.
Run once on first startup (safe to re-run — all statements use IF NOT EXISTS / WHERE NOT EXISTS).
"""
import os
import psycopg2

DB_HOST     = os.environ.get('PG_HOST', '127.0.0.1')
DB_PORT     = int(os.environ.get('PG_PORT', 5432))
DB_USER     = os.environ.get('PG_USER', 'postgres')
DB_PASSWORD = os.environ.get('PG_PASSWORD', '1234')
DB_NAME     = os.environ.get('PG_DB', 'library')

# Create DB if running locally (Docker creates it via POSTGRES_DB)
conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                        password=DB_PASSWORD, dbname='postgres')
conn.autocommit = True
cur = conn.cursor()
cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
if not cur.fetchone():
    cur.execute(f'CREATE DATABASE "{DB_NAME}" ENCODING \'UTF8\'')
    print(f"Database '{DB_NAME}' created.")
else:
    print(f"Database '{DB_NAME}' already exists.")
cur.close()
conn.close()

# Apply schema
schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                        password=DB_PASSWORD, dbname=DB_NAME)
conn.autocommit = True
cur = conn.cursor()
with open(schema_path, encoding='utf-8') as f:
    cur.execute(f.read())

# Set real password hashes for placeholder users
from werkzeug.security import generate_password_hash
for login, password in [('admin', 'password123'), ('moder', 'password123'), ('user1', 'password123')]:
    cur.execute("UPDATE users SET password_hash = %s WHERE login = %s AND password_hash = 'PLACEHOLDER'",
                (generate_password_hash(password), login))

conn.commit()
cur.close()
conn.close()
print("Schema applied and users initialized.")
