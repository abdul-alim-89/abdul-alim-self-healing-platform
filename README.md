# Self-Healing Software Engineering Platform

Stage 0 implementation: a runnable ShopLite demo API, automated tests, GitHub Actions CI,
and a reproducible local setup.

## Requirements

- Python 3.11+
- Git

## Run from a fresh clone

```bash
git clone <YOUR_REPOSITORY_URL>
cd self-healing-platform
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env             # Windows PowerShell: Copy-Item .env.example .env
python -m pytest
```

Expected test result:

```text
10 passed
```

## Start ShopLite

```bash
python -m demo_app.server
```

Server: `http://127.0.0.1:8000`

## API endpoints

### Create an order

```bash
curl -X POST http://127.0.0.1:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_name":"Amina","items":[{"sku":"BOOK-01","quantity":2,"unit_price":"12.50"}],"discount_pct":10}'
```

Returns `201 Created` with an `order_id`, item totals and status.

### Get an order

```bash
curl http://127.0.0.1:8000/orders/1
```

### Get an invoice

```bash
curl http://127.0.0.1:8000/invoices/1
```

The demo uses an in-memory store. Restarting the server clears its data. No real customer data
or secrets belong in this repository.

## Git workflow

```bash
git init
git add .
git commit -m "chore: create stage 0 project skeleton"
git branch -M main
git remote add origin <YOUR_GITHUB_REPOSITORY_URL>
git push -u origin main

git switch -c feature/stage-0-shoplite
# Make a small change, then:
git add .
git commit -m "feat: add ShopLite order and invoice endpoints"
git push -u origin feature/stage-0-shoplite
```

Open a pull request to `main`. The GitHub Actions workflow runs pytest on every push and pull
request. A failing test makes the workflow fail and blocks merging when branch protection requires
the CI check.

## Stage 1 issues

Create these GitHub issues before beginning Stage 1:

1. Parse pytest logs into typed failure records.
2. Generate stable failure fingerprints.
3. Classify failures using deterministic rules.
4. Read Python functions and source line ranges with `ast`.
5. Reject unsafe patches using fixed file and line limits.
6. Run approved patch candidates in a time-limited temporary copy.
7. Add 10 saved pytest failure-log fixtures.
8. Add tests for parser, fingerprint, classifier, AST reader, patch checker and sandbox.
9. Record baseline results for the planted failure cases.

## Stage 0 completion checklist

- [ ] Fresh clone can install dependencies and run tests.
- [ ] ShopLite exposes create-order, get-order and get-invoice endpoints.
- [ ] At least 10 tests pass.
- [ ] GitHub Actions runs tests on pushes and pull requests.
- [ ] A failing test causes CI to fail.
- [ ] First planted bug patch is stored under `eval/patches/`.

## Project layout

The folders for later stages are created now and will be populated course by course.
