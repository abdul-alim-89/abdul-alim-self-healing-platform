import pytest

from core.code_reader import read_functions


def test_reads_function_names_and_line_numbers(tmp_path):
    source = tmp_path / "sample.py"

    source.write_text(
        "def create_order():\n"
        "    total = 100\n"
        "    return total\n"
        "\n"
        "def cancel_order():\n"
        "    return True\n",
        encoding="utf-8",
    )

    functions = read_functions(str(source))

    assert len(functions) == 2

    assert functions[0].name == "create_order"
    assert functions[0].start_line == 1
    assert functions[0].end_line == 3

    assert functions[1].name == "cancel_order"
    assert functions[1].start_line == 5
    assert functions[1].end_line == 6


def test_reads_async_functions(tmp_path):
    source = tmp_path / "async_sample.py"

    source.write_text(
        "async def fetch_orders():\n"
        "    return []\n",
        encoding="utf-8",
    )

    functions = read_functions(str(source))

    assert len(functions) == 1
    assert functions[0].name == "fetch_orders"
    assert functions[0].start_line == 1
    assert functions[0].end_line == 2


def test_reads_class_methods(tmp_path):
    source = tmp_path / "service.py"

    source.write_text(
        "class OrderService:\n"
        "    def create_order(self):\n"
        "        return True\n",
        encoding="utf-8",
    )

    functions = read_functions(str(source))

    assert len(functions) == 1
    assert functions[0].name == "create_order"
    assert functions[0].start_line == 2
    assert functions[0].end_line == 3


def test_reads_nested_functions(tmp_path):
    source = tmp_path / "nested.py"

    source.write_text(
        "def outer():\n"
        "    def inner():\n"
        "        return True\n"
        "    return inner()\n",
        encoding="utf-8",
    )

    functions = read_functions(str(source))

    assert len(functions) == 2
    assert functions[0].name == "outer"
    assert functions[1].name == "inner"


def test_rejects_invalid_python_syntax(tmp_path):
    source = tmp_path / "invalid.py"

    source.write_text(
        "def broken(\n"
        "    return True\n",
        encoding="utf-8",
    )

    with pytest.raises(SyntaxError):
        read_functions(str(source))


def test_rejects_missing_file(tmp_path):
    source = tmp_path / "missing.py"

    with pytest.raises(FileNotFoundError):
        read_functions(str(source))