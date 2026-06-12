import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

    PG_HOST = os.environ.get('PG_HOST', '127.0.0.1')
    PG_PORT = int(os.environ.get('PG_PORT', 5432))
    PG_USER = os.environ.get('PG_USER', 'postgres')
    PG_PASSWORD = os.environ.get('PG_PASSWORD', '1234')
    PG_DB = os.environ.get('PG_DB', 'library')

    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'covers')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

    PER_PAGE = 10
