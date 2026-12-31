from unittest.mock import MagicMock

from app.services.audit import create_audit_log


def test_create_audit_log_success():
    db = MagicMock()

    result = create_audit_log(
        db=db,
        request_id="req-123",
        actor="admin",
        tool="patch_approval",
        arguments_hash="a" * 64,
        result="success",
        duration_ms=120,
    )

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(db.add.call_args.args[0])

    audit_log = db.add.call_args.args[0]

    assert audit_log.request_id == "req-123"
    assert audit_log.actor == "admin"
    assert audit_log.tool == "patch_approval"
    assert audit_log.arguments_hash == "a" * 64
    assert audit_log.result == "success"
    assert audit_log.duration_ms == 120

    assert result is audit_log