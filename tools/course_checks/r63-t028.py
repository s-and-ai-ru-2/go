#!/usr/bin/env python3
"""Path and configuration checker for exercises/practice/go-counting/.meta/config.json."""

import json
import sys
from pathlib import Path

VALID_ROLES = ("solution", "test", "example", "editor")


class ConfigValidationError(Exception):
    """Raised when .meta/config.json fails path or existence validation."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


def validate_config_files(exercise_dir: Path, config_data: dict) -> dict[str, list[Path]]:
    """Validate that all declared file paths in config_data['files'] stay inside exercise_dir and exist."""
    if not isinstance(config_data, dict) or not isinstance(config_data.get("files"), dict):
        raise ConfigValidationError("invalid_schema", "config.json must contain a 'files' object")

    exercise_root = exercise_dir.resolve()
    files_obj = config_data["files"]
    resolved_by_role: dict[str, list[Path]] = {}

    for role in VALID_ROLES:
        if role not in files_obj:
            continue
        entries = files_obj[role]
        if not isinstance(entries, list):
            raise ConfigValidationError("invalid_schema", f"files.{role} must be a list")

        role_paths: list[Path] = []
        for raw in entries:
            if not isinstance(raw, str) or not raw.strip():
                raise ConfigValidationError("invalid_path", f"Empty or non-string path in files.{role}")

            rel_path = Path(raw)
            if rel_path.is_absolute() or ".." in rel_path.parts:
                raise ConfigValidationError(
                    "outside_exercise",
                    f"Path {raw!r} in files.{role} traverses outside {exercise_dir}",
                )

            candidate = (exercise_root / rel_path).resolve()
            try:
                candidate.relative_to(exercise_root)
            except ValueError as exc:
                raise ConfigValidationError(
                    "outside_exercise",
                    f"Resolved path {candidate} for {raw!r} is outside {exercise_root}",
                ) from exc

            if not candidate.is_file():
                raise ConfigValidationError(
                    f"missing_{role}",
                    f"Declared {role} file does not exist: {raw!r}",
                )

            role_paths.append(candidate)

        resolved_by_role[role] = role_paths

    for required in ("solution", "test", "example"):
        if not resolved_by_role.get(required):
            raise ConfigValidationError(f"missing_{required}", f"No {required} files declared")

    return resolved_by_role


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "go-counting"
    config_path = exercise_dir / ".meta" / "config.json"
    config_data = json.loads(config_path.read_text(encoding="utf-8"))
    resolved = validate_config_files(exercise_dir, config_data)
    for role, paths in resolved.items():
        rels = [str(p.relative_to(exercise_dir.resolve())) for p in paths]
        print(f"{role}: {rels}")
    print("CONFIG PATH CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
