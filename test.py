# from pathlib import Path
# from core.log_parser import parse_log_file

# log_files = sorted(Path("eval/fixtures/logs").glob("*.log"))

# print(f"\nTotal log files: {len(log_files)}\n")

# success = 0

# for log_file in log_files:
#     try:
#         failure = parse_log_file(log_file)
#         print(f"File: {log_file.name}")
#         print(f"  Error    : {failure.error_type}")
#         print(f"  Message  : {failure.message}")
#         print(f"  Source   : {failure.file_path}")
#         print(f"  Line     : {failure.line_number}")
#         print(f"  Function : {failure.function_name}")
#         print(f"  Test     : {failure.test_name}")
#         print(f"  Category : {failure.category}")
#         print(f"  Fingerprint: {failure.fingerprint}")
#         print()
#         success += 1
#     except Exception as exc:
#         print(f"FAILED: {log_file.name} -> {exc}\n")

# print(f"Successfully parsed: {success}/{len(log_files)}")
import subprocess

from app.database import SessionLocal
from app.services.code_indexer import index_repository_code

commit_sha = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    text=True,
).strip()

with SessionLocal() as db:
    count = index_repository_code(
        db=db,
        repository_path=".",
        repo="abdul-alim-89/abdul-alim-self-healing-platform",
        commit_sha=commit_sha,
    )

print(f"Indexed code chunks: {count}")
print(f"Commit: {commit_sha}")