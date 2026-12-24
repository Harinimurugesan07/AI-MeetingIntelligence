import os

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def configure_database(app):
    database_url = os.getenv("DATABASE_URL", "sqlite:///meeting_intelligence.db")
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)

    app.config.setdefault("SQLALCHEMY_DATABASE_URI", database_url)
    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)
    db.init_app(app)
