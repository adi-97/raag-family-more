from sqlalchemy import inspect, text

from app.db import init_db, make_engine


def test_sqlite_init_db_adds_missing_not_null_column_with_default(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = make_engine(db_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE postcards (
                    id INTEGER PRIMARY KEY,
                    family_id INTEGER NOT NULL,
                    from_member_id INTEGER NOT NULL,
                    to_member_id INTEGER NOT NULL,
                    original_text TEXT NOT NULL,
                    original_language VARCHAR(16) NOT NULL,
                    target_language VARCHAR(16) NOT NULL,
                    translation_status VARCHAR(16) NOT NULL,
                    created_at DATETIME NOT NULL
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO postcards (
                    id, family_id, from_member_id, to_member_id, original_text,
                    original_language, target_language, translation_status, created_at
                ) VALUES (1, 1, 2, 3, 'Hello', 'en-IN', 'ta-IN', 'done', '2026-12-25 10:00:00')
                """
            )
        )

    init_db(engine)

    cols = {c["name"] for c in inspect(engine).get_columns("postcards")}
    assert "kind" in cols
    assert "about_child_id" in cols
    with engine.connect() as connection:
        kind = connection.execute(text("SELECT kind FROM postcards WHERE id = 1")).scalar_one()
    assert kind == "postcard"
