
class LogNotReadable(Exception):
    """Raised when a failure log cannot be read."""


class PatchRejected(Exception):
    """Raised when a patch violates safety rules."""


class SandboxError(Exception):
    """Raised when sandbox execution fails."""
