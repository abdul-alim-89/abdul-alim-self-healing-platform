from types import SimpleNamespace

import pytest

from app.services.failure_states import transition_failure_status


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("new", "investigating"),
        ("new", "duplicate"),
        ("new", "not_fixable"),
        ("investigating", "waiting_approval"),
        ("investigating", "duplicate"),
        ("investigating", "not_fixable"),
        ("waiting_approval", "pr_opened"),
        ("waiting_approval", "rejected"),
        ("waiting_approval", "not_fixable"),
        ("pr_opened", "merged"),
    ],
)
def test_valid_failure_transitions(current, new):
    failure = SimpleNamespace(status=current)

    result = transition_failure_status(failure, new)

    assert result is failure
    assert failure.status == new


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("new", "merged"),
        ("investigating", "rejected"),
        ("waiting_approval", "investigating"),
        ("pr_opened", "rejected"),
        ("merged", "investigating"),
        ("rejected", "new"),
        ("not_fixable", "investigating"),
        ("duplicate", "new"),
    ],
)
def test_invalid_failure_transitions(current, new):
    failure = SimpleNamespace(status=current)

    with pytest.raises(ValueError, match="Invalid failure status transition"):
        transition_failure_status(failure, new)

    assert failure.status == current


def test_unknown_target_status_is_rejected():
    failure = SimpleNamespace(status="new")

    with pytest.raises(ValueError, match="Invalid failure status"):
        transition_failure_status(failure, "unknown")


def test_unknown_current_status_is_rejected():
    failure = SimpleNamespace(status="unknown")

    with pytest.raises(ValueError, match="Unknown current failure status"):
        transition_failure_status(failure, "investigating")