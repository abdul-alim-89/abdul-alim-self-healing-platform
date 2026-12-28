# Planted bug patches

`bug-001-discount-field.patch` is the first synthetic failure patch. It changes the discount
calculation to reference an undefined variable. Apply it only on a disposable feature branch:

```bash
git switch -c demo/planted-bug-001
git apply eval/patches/bug-001-discount-field.patch
python -m pytest
```

Expected: the invoice/order calculation tests fail with `NameError`. Restore the clean code with:

```bash
git restore demo_app/shoplite.py
```

Do not apply planted bugs to `main`.
