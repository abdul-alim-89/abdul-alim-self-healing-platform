
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.code_chunk import CodeChunk
from core.code_reader import read_functions


EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
}


def index_repository_code(
    db: Session,
    repository_path: str,
    repo: str,
    commit_sha: str,
) -> int:
    """
    Index Python functions from a repository into code_chunks.

    Existing chunks for the same repository and commit are
    replaced to prevent duplicate records during re-indexing.

    Returns the number of indexed code chunks.
    """

    root = Path(repository_path).resolve()

    if not root.is_dir():
        raise ValueError(f"Repository directory not found: {root}")

    if not repo or not commit_sha:
        raise ValueError("repo and commit_sha are required.")

    chunks = []

    for source_file in root.rglob("*.py"):

        if any(part in EXCLUDED_DIRS for part in source_file.parts):
            continue

        try:
            functions = read_functions(str(source_file))
            source_lines = source_file.read_text(
                encoding="utf-8"
            ).splitlines()

        except (OSError, SyntaxError, UnicodeError):
            continue

        relative_path = source_file.relative_to(root).as_posix()

        for function in functions:
            function_text = "\n".join(
                source_lines[
                    function.start_line - 1:function.end_line
                ]
            )

            if not function_text.strip():
                continue

            chunks.append(
                CodeChunk(
                    repo=repo,
                    commit_sha=commit_sha,
                    path=relative_path,
                    symbol=function.name,
                    start_line=function.start_line,
                    end_line=function.end_line,
                    text=function_text,
                    embedding=None,
                )
            )

    try:
        # Remove old chunks for this exact repository commit.
        db.query(CodeChunk).filter(
            CodeChunk.repo == repo,
            CodeChunk.commit_sha == commit_sha,
        ).delete(synchronize_session=False)

        db.add_all(chunks)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return len(chunks)
