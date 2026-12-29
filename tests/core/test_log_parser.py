
from pathlib import Path

import pytest

from core.exceptions import LogNotReadable
from core.log_parser import parse_log_file, parse_log_text


FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "eval"
    / "fixtures"
    / "logs"
    / "bug_001.log"
)


def test_parser_extracts_error_type():
    failure = parse_log_file(FIXTURE)

    assert failure.error_type == "AssertionError"


def test_parser_extracts_error_message():
    failure = parse_log_file(FIXTURE)

    assert "Expected 90.0" in failure.message



def test_parser_extracts_file_path():
    failure = parse_log_file(FIXTURE)

    assert failure.file_path == "/project/demo_app/shoplite.py"


def test_parser_extracts_line_number():
    failure = parse_log_file(FIXTURE)

    assert failure.line_number == 45


def test_parser_extracts_function_name():
    failure = parse_log_file(FIXTURE)

    assert failure.function_name == "create_order"



def test_parser_extracts_test_name():
    failure = parse_log_file(FIXTURE)

    assert failure.test_name == (
        "tests/test_shoplite.py::test_create_order_discount"
    )


def test_parser_rejects_invalid_log():
    with pytest.raises(LogNotReadable):
        parse_log_text("This is not a pytest failure log")


def test_parser_rejects_missing_file():
    with pytest.raises(LogNotReadable):
        parse_log_file("missing.log")
