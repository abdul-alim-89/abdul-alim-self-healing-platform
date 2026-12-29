
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Failure:
    error_type: str
    message: str
    file_path: Optional[str]
    line_number: Optional[int]
    function_name: Optional[str]
    test_name: Optional[str]
    fingerprint: Optional[str] = None
    category: Optional[str] = None


@dataclass
class CodeFunction:
    name: str
    file_path: str
    start_line: int
    end_line: int


@dataclass
class Patch:
    files: list[str]
    changed_lines: int
    diff: str
    base_commit: Optional[str] = None


@dataclass
class TestResult:
    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float = 0.0
