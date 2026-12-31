from sqlalchemy import BigInteger, Integer, create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.code_chunk import CodeChunk
from app.services.code_indexer import index_repository_code


def test_index_repository_code(tmp_path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    CodeChunk.__table__.c.id.type = Integer()
    
    Base.metadata.create_all(
        engine,
        tables=[CodeChunk.__table__],
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    repository = tmp_path / "sample_repo"
    repository.mkdir()

    source_file = repository / "example.py"
    source_file.write_text(
        "def calculate_total(price, quantity):\n"
        "    return price * quantity\n\n"
        "def greet(name):\n"
        "    return f'Hello {name}'\n",
        encoding="utf-8",
    )

    with TestingSessionLocal() as db:
        count = index_repository_code(
            db=db,
            repository_path=str(repository),
            repo="owner/sample-repo",
            commit_sha="abcdef1234567890",
        )

        chunks = db.scalars(
            select(CodeChunk).order_by(CodeChunk.start_line)
        ).all()

        assert count == 2
        assert len(chunks) == 2

        assert chunks[0].symbol == "calculate_total"
        assert chunks[0].path == "example.py"
        assert "return price * quantity" in chunks[0].text

        assert chunks[1].symbol == "greet"
        assert "Hello {name}" in chunks[1].text

    engine.dispose()

def test_reindex_repository_code_does_not_create_duplicates(tmp_path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CodeChunk.__table__.c.id.type = Integer()

    Base.metadata.create_all(
        engine,
        tables=[CodeChunk.__table__],
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    repository = tmp_path / "sample_repo"
    repository.mkdir()

    source_file = repository / "example.py"
    source_file.write_text(
        "def calculate_total(price, quantity):\n"
        "    return price * quantity\n",
        encoding="utf-8",
    )

    with TestingSessionLocal() as db:
        first_count = index_repository_code(
            db=db,
            repository_path=str(repository),
            repo="owner/sample-repo",
            commit_sha="abcdef1234567890",
        )

        second_count = index_repository_code(
            db=db,
            repository_path=str(repository),
            repo="owner/sample-repo",
            commit_sha="abcdef1234567890",
        )

        total = db.scalar(
            select(CodeChunk.id).where(
                CodeChunk.repo == "owner/sample-repo",
                CodeChunk.commit_sha == "abcdef1234567890",
            )
        )

        chunks = db.query(CodeChunk).filter(
            CodeChunk.repo == "owner/sample-repo",
            CodeChunk.commit_sha == "abcdef1234567890",
        ).count()

        assert first_count == 1
        assert second_count == 1
        assert chunks == 1

    engine.dispose()

def test_index_repository_code_invalid_path():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CodeChunk.__table__.c.id.type = Integer()

    Base.metadata.create_all(
        engine,
        tables=[CodeChunk.__table__],
    )

    TestingSessionLocal = sessionmaker(bind=engine)

    with TestingSessionLocal() as db:
        import pytest

        with pytest.raises(
            ValueError,
            match="Repository directory not found",
        ):
            index_repository_code(
                db=db,
                repository_path="/invalid/repository/path",
                repo="owner/sample-repo",
                commit_sha="abcdef1234567890",
            )

    engine.dispose()


def test_index_repository_code_skips_invalid_python_file(tmp_path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CodeChunk.__table__.c.id.type = Integer()

    Base.metadata.create_all(
        engine,
        tables=[CodeChunk.__table__],
    )

    TestingSessionLocal = sessionmaker(bind=engine)

    repository = tmp_path / "sample_repo"
    repository.mkdir()

    (repository / "broken.py").write_text(
        "def broken_function(:\n    pass",
        encoding="utf-8",
    )

    with TestingSessionLocal() as db:
        count = index_repository_code(
            db=db,
            repository_path=str(repository),
            repo="owner/sample-repo",
            commit_sha="abcdef1234567890",
        )

        assert count == 0

        chunks = db.query(CodeChunk).count()
        assert chunks == 0

    engine.dispose()