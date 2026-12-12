from app.core.database import init_schema, get_engine


def init_db():
    print(f"Creating missing tables on {get_engine().url.render_as_string(hide_password=True)} ...")
    init_schema()   # creates tables for all models; existing tables are never altered
    print("Tables ready.")


if __name__ == "__main__":
    init_db()
