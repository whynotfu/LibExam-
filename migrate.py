import psycopg2

conn = psycopg2.connect(host='127.0.0.1', port=5432, user='postgres', password='1234', dbname='library')
conn.autocommit = True
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS role_requests (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id),
    requested_role_id INT NOT NULL REFERENCES roles(id),
    reason TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
)
""")
print('role_requests: OK')
cur.close()
conn.close()
