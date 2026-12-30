import os

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy.engine import make_url
from werkzeug.exceptions import HTTPException

from api import api
from models import db

load_dotenv()


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url or os.getenv("DATABASE_URL")
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    app.config["APP_TIMEZONE"] = os.getenv("APP_TIMEZONE", "Africa/Kigali")
    if not app.config["SECRET_KEY"] or not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("Set SECRET_KEY and DATABASE_URL in backend/.env (see .env.example).")

    db.init_app(app)
    origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    CORS(app, resources={r"/api/*": {"origins": origins}})
    app.register_blueprint(api)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    return app


def create_database(url):
    """CREATE DATABASE if it does not exist yet, then leave the tables to SQLAlchemy."""
    import pymysql

    url = make_url(url)
    connection = pymysql.connect(
        host=url.host, port=url.port or 3306, user=url.username, password=url.password or ""
    )
    with connection.cursor() as cursor:
        name = url.database.replace("`", "")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
    connection.close()


if __name__ == "__main__":
    # 0.0.0.0 lets a reader on the same Wi-Fi reach the API. Debug stays off for that reason.
    create_app().run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), threaded=True)
