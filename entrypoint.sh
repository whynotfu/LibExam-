#!/bin/sh
set -e

echo "Waiting for PostgreSQL..."
until python -c "
import psycopg2, os
psycopg2.connect(
    host=os.environ.get('PG_HOST','db'),
    port=os.environ.get('PG_PORT','5432'),
    user=os.environ.get('PG_USER','postgres'),
    password=os.environ.get('PG_PASSWORD','postgres'),
    dbname='postgres'
).close()
" 2>/dev/null; do
    sleep 1
done
echo "PostgreSQL is ready."

echo "Applying schema..."
python init_db.py

echo "Starting gunicorn..."
exec gunicorn --bind 0.0.0.0:5000 --workers 2 "app:app"
