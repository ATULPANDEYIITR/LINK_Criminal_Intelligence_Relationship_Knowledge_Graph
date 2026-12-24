"""SQLite persistence and audit invariants."""
import sqlite3
from link_graph.db import connect
from link_graph.seed import seed_demo_data

def test_demo_seed_is_synthetic_and_idempotent(tmp_path):
    path=str(tmp_path/"seed.sqlite3")
    seed_demo_data(path)
    seed_demo_data(path)
    with connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 7
        assert db.execute("SELECT COUNT(*) FROM relationships").fetchone()[0] == 5

def test_audit_log_is_append_only(tmp_path):
    path=str(tmp_path/"audit.sqlite3")
    seed_demo_data(path)
    with connect(path) as db:
        audit_id=db.execute("SELECT id FROM audit_log LIMIT 1").fetchone()[0]
        for sql in ("UPDATE audit_log SET action='tampered' WHERE id=?", "DELETE FROM audit_log WHERE id=?"):
            try:
                db.execute(sql,(audit_id,))
            except sqlite3.IntegrityError as exc:
                assert "append-only" in str(exc)
            else:
                raise AssertionError("audit log mutation must be rejected")
