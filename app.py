import os
from flask import Flask
from flask_login import LoginManager

import db as database
from config import Config

login_manager = LoginManager()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    database.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Для выполнения данного действия необходимо пройти процедуру аутентификации'
    login_manager.login_message_category = 'warning'

    from models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.get_by_id(int(user_id))

    from auth import auth_bp
    from books import books_bp
    from reviews import reviews_bp
    from moderation import moderation_bp
    from admin import admin_bp, pending_requests_count

    app.register_blueprint(auth_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(reviews_bp)
    app.register_blueprint(moderation_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        return {'pending_role_requests': pending_requests_count()}

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
