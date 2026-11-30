import os
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import MetaData, inspect, text
from config import Config
from database import db

login_manager = LoginManager()
csrf = CSRFProtect()


def migrate_quote_schema():
    inspector = inspect(db.engine)
    if "quotes" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("quotes")}
    if "user_id" not in columns:
        with db.engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE quotes ADD COLUMN user_id INTEGER REFERENCES users(id)"
            ))

    constraints = inspect(db.engine).get_unique_constraints("quotes")
    legacy_constraint = next(
        (constraint for constraint in constraints
         if constraint["column_names"] == ["quote_text", "author"]),
        None,
    )
    if not legacy_constraint:
        return

    dialect = db.engine.dialect.name
    if dialect == "sqlite":
        quote_table = db.metadata.tables["quotes"]
        migration_metadata = MetaData()
        db.metadata.tables["users"].to_metadata(migration_metadata)
        temporary_table = quote_table.to_metadata(
            migration_metadata, name="quotes_auth_migration"
        )
        for index in list(temporary_table.indexes):
            temporary_table.indexes.remove(index)

        with db.engine.begin() as connection:
            temporary_table.create(connection)
            column_names = ", ".join(f'"{column.name}"' for column in quote_table.columns)
            connection.execute(text(
                f'INSERT INTO "quotes_auth_migration" ({column_names}) '
                f'SELECT {column_names} FROM "quotes"'
            ))
            connection.exec_driver_sql('DROP TABLE "quotes"')
            connection.exec_driver_sql(
                'ALTER TABLE "quotes_auth_migration" RENAME TO "quotes"'
            )
            for index in quote_table.indexes:
                index.create(connection, checkfirst=True)
        return

    if dialect == "postgresql":
        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                f'ALTER TABLE quotes DROP CONSTRAINT "{legacy_constraint["name"]}"'
            )
            connection.exec_driver_sql(
                "ALTER TABLE quotes ADD CONSTRAINT uq_user_quote_author "
                "UNIQUE (user_id, quote_text, author)"
            )
            connection.exec_driver_sql(
                "CREATE INDEX IF NOT EXISTS ix_quotes_user_id ON quotes (user_id)"
            )
        return

    raise RuntimeError(
        f"Cannot migrate the legacy quote uniqueness constraint for {dialect}."
    )


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    os.makedirs(os.path.join(os.path.dirname(__file__), "instance"), exist_ok=True)
    db.init_app(app)
    import models  # noqa: F401
    login_manager.init_app(app)
    csrf.init_app(app)

    from models import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.blueprint == "quotes":
            return jsonify(error="Please log in to continue."), 401
        return redirect(url_for("index"))

    @app.context_processor
    def inject_user():
        return {"current_user": current_user}

    from routes.quote_routes import bp
    from routes.auth_routes import auth_bp
    app.register_blueprint(bp)
    app.register_blueprint(auth_bp)

    @app.get("/")
    def index():
        if not current_user.is_authenticated:
            return render_template("home.html")
        return render_template("index.html")

    with app.app_context():
        db.create_all()
        migrate_quote_schema()
    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
