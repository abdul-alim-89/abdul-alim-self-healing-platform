# Stage 0 architecture

```text
HTTP client
    |
    v
demo_app/server.py
    |
    v
demo_app/shoplite.py
    |
    v
In-memory order store
```

`tests/test_shoplite.py` validates the service. GitHub Actions runs the same test suite for pushes
and pull requests. Later stages add failure ingestion, analysis, storage, retrieval, agents and batch
analytics without replacing this repository.
