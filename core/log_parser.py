import re
from pathlib import Path
from typing import Iterator, Union

from core.exceptions import LogNotReadable
from core.models import Failure
from core.fingerprint import generate_fingerprint
from core.classifier import classify_failure
from core.code_reader import find_function_at_line

LogSource = Union[str, Path]


def read_log_lines(source: LogSource) -> Iterator[str]:
    """Read a log file line by line."""
    path = Path(source)

    if not path.exists() or not path.is_file():
        raise LogNotReadable(f"Log file not found: {path}")

    try:
        with path.open("r", encoding="utf-8", errors="replace") as file:
            for line in file:
                yield line.rstrip("\n")
    except OSError as exc:
        raise LogNotReadable(str(exc)) from exc


def parse_log_text(log_text: str) -> Failure:
    """Parse pytest logs and extract failure information."""

    lines = log_text.splitlines()

    print(lines)

    test_name = None
    file_path = None
    line_number = None
    function_name = None
    error_type = None
    error_message = None

    # 1. Extract failing test name
    for line in lines:
        match = re.search(
            r"FAILED\s+(.+?)\s+-\s+",
            line
        )
        if match:
            test_name = match.group(1).strip()
            break

    # Fallback: pytest verbose test identifier
    if not test_name:
        for line in lines:
            match = re.search(
                r"tests?/.*?\.py::([^\s]+)\s+FAILED",
                line
            )
            if match:
                test_name = match.group(0).split()[0]
                break

# 2. Extract traceback frames
    frames = []

    for line in lines:
        # Standard Python traceback:
        # File "/project/demo_app/shoplite.py", line 91, in get_order
        match = re.search(
            r'File "(.+?)", line (\d+), in (.+)',
            line
        )

        if match:
            frames.append({
                "file_path": match.group(1),
                "line_number": int(match.group(2)),
                "function_name": match.group(3).strip(),
            })
            continue

        # Pytest native traceback:
        # demo_app/shoplite.py:91: KeyError
        match = re.match(
            r"^\s*((?:[\w.-]+[/\\])*[\w.-]+\.py):(\d+):\s*(.*)$",
            line
        )

        if match:
            frames.append({
                "file_path": match.group(1),
                "line_number": int(match.group(2)),
                "function_name": None,
            })

    # Prefer application frames over test frames
    application_frames = [
        frame for frame in frames
        if "tests" not in Path(
            frame["file_path"].replace("\\", "/")
        ).parts
        and not Path(frame["file_path"]).name.startswith("test_")
    ]

    if application_frames:
        selected_frame = application_frames[0]
        file_path = selected_frame["file_path"]
        line_number = selected_frame["line_number"]
        function_name = selected_frame["function_name"]

    else:
        # Fall back to the test frame when no application frame exists
        test_frames = [
            frame for frame in frames
            if "tests" in Path(
                frame["file_path"].replace("\\", "/")
            ).parts
            or Path(frame["file_path"]).name.startswith("test_")
        ]

        if test_frames:
            selected_frame = test_frames[0]
            file_path = selected_frame["file_path"]
            line_number = selected_frame["line_number"]

            if test_name:
                function_name = test_name.split("::")[-1]

        elif frames:
            selected_frame = frames[-1]
            file_path = selected_frame["file_path"]
            line_number = selected_frame["line_number"]
            function_name = selected_frame["function_name"]
                # 3. Extract exception from pytest output
    # Keep the first exception in log order.
    # This helps preserve the original application exception
    # when pytest also reports a later assertion failure.

    exception_pattern = re.compile(
        r"^\s*(?:E\s+)?"
        r"([A-Za-z_][\w.]*(?:Error|Exception)):\s*(.*)$"
    )

    for line in lines:
        match = exception_pattern.match(line)

        if match:
            error_type = match.group(1).split(".")[-1]
            error_message = match.group(2).strip()
            break

        # Pytest's DID NOT RAISE failure
        if re.match(
            r"^\s*E\s+Failed:\s+DID NOT RAISE",
            line
        ):
            error_type = "AssertionError"
            error_message = line.strip().removeprefix("E").strip()
            break

    # 4. Fallback for pytest assertion output
    if not error_type:
        for line in lines:
            if re.match(r"^\s*E\s+AssertionError:", line):
                error_type = "AssertionError"
                error_message = line.strip().removeprefix("E").strip()
                break

    if not error_type:
        raise LogNotReadable(
            "Could not identify exception type in pytest log"
        )
    if file_path and line_number and not function_name:
        function_name = find_function_at_line(file_path, line_number)

    failure = Failure(
        error_type=error_type,
        message=error_message or "",
        file_path=file_path,
        line_number=line_number,
        function_name=function_name,
        test_name=test_name,
    )

    failure.fingerprint = generate_fingerprint(failure)
    failure.category = classify_failure(failure)

    return failure


def parse_log_file(source: LogSource) -> Failure:
    """Parse a pytest log file."""
    return parse_log_text("\n".join(read_log_lines(source)))