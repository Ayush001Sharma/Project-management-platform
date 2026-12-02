import time

from app.database.wait_for_db import wait_for_database


def test_returns_true_as_soon_as_the_database_answers(tmp_path):
    assert wait_for_database(f"sqlite:///{tmp_path / 'ok.db'}", timeout=5) is True


def test_gives_up_after_the_timeout_without_leaking_the_password(capsys):
    started = time.monotonic()
    # Nothing listens on port 1; the password must not appear in the output.
    ok = wait_for_database(
        "postgresql+psycopg2://user:hunter2@127.0.0.1:1/db", timeout=1.5, interval=0.2
    )
    elapsed = time.monotonic() - started
    output = capsys.readouterr()
    assert ok is False
    assert elapsed < 10
    assert "did not accept connections" in output.err
    assert "hunter2" not in output.out + output.err
    assert "***" in output.out + output.err
