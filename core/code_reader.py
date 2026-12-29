import ast
from pathlib import Path

from core.models import CodeFunction


def read_functions(source_file: str) -> list[CodeFunction]:
    """
    Read a Python file and return its function definitions.

    Includes normal functions, async functions and class methods.
    """

    path = Path(source_file)

    source_code = path.read_text(encoding="utf-8")

    syntax_tree = ast.parse(source_code, filename=str(path))

    functions = []

    for node in ast.walk(syntax_tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(
                CodeFunction(
                    name=node.name,
                    file_path=str(path),
                    start_line=node.lineno,
                    end_line=node.end_lineno or node.lineno,
                )
            )

    # Keep functions in source-code order.
    functions.sort(key=lambda function: function.start_line)

    return functions


def find_function_at_line(
    source_file: str,
    line_number: int,
) -> str | None:
    """Find the function containing a given source line."""

    try:
        functions = read_functions(source_file)
    except (OSError, SyntaxError, UnicodeError):
        return None

    matching_functions = [
        function
        for function in functions
        if function.start_line <= line_number <= function.end_line
    ]

    if not matching_functions:
        return None

    # The smallest matching range identifies the innermost function.
    matching_functions.sort(
        key=lambda function: function.end_line - function.start_line
    )

    return matching_functions[0].name
