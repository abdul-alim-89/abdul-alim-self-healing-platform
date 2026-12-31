from app.models import Failure


ALLOWED_TRANSITIONS = {
    "new": {
        "investigating",
        "duplicate",
        "not_fixable",
    },
    "investigating": {
        "waiting_approval",
        "duplicate",
        "not_fixable",
    },
    "waiting_approval": {
        "pr_opened",
        "rejected",
        "not_fixable",
    },
    "pr_opened": {
        "merged",
    },
    "merged": set(),
    "rejected": set(),
    "not_fixable": set(),
    "duplicate": set(),
}


def transition_failure_status(
    failure: Failure,
    new_status: str,
) -> Failure:
    current_status = failure.status

    if new_status not in ALLOWED_TRANSITIONS:
        raise ValueError(f"Invalid failure status: {new_status}")

    allowed_next_statuses = ALLOWED_TRANSITIONS.get(
        current_status
    )

    if allowed_next_statuses is None:
        raise ValueError(
            f"Unknown current failure status: {current_status}"
        )

    if new_status not in allowed_next_statuses:
        raise ValueError(
            f"Invalid failure status transition: "
            f"{current_status} -> {new_status}"
        )

    failure.status = new_status

    return failure