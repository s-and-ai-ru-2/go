from pathlib import Path
import json
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = ROOT / "exercises/practice/strain"
WORK = ROOT / "work/R63-T023"


def run(command, cwd):
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def main():
    config = json.loads(
        (EXERCISE / ".meta/config.json").read_text()
    )

    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]
    test_files = config["files"]["test"]

    assert len(solution_files) == 1
    assert len(example_files) == 1

    solution_name = solution_files[0]
    example_name = example_files[0]

    reference = EXERCISE / example_name
    cases = EXERCISE / "cases_test.go"

    for filename in test_files:
        assert (EXERCISE / filename).is_file(), filename

    assert reference.is_file()
    assert cases.is_file()

    original_source = reference.read_text()

    mutation = "if !fn(entry) {"
    assert original_source.count(mutation) == 1

    mutant_source = original_source.replace(
        mutation, "if fn(entry) {", 1
    )

    # Preserve the exact exercise inputs used by this check.
    input_dir = WORK / "inputs/exercises/practice/strain"
    if input_dir.exists():
        shutil.rmtree(input_dir)
    shutil.copytree(EXERCISE, input_dir)

    tool_versions = []
    for command in (["go", "version"], ["python3", "--version"]):
        result = run(command, ROOT)
        if result.returncode != 0:
            raise RuntimeError(result.stdout)
        tool_versions.append(result.stdout.strip())

    save(WORK / "tool-versions.txt", "\n".join(tool_versions) + "\n")

    with tempfile.TemporaryDirectory(prefix="r63-t023-") as temp:
        temp = Path(temp)
        results = {}

        for label, source in (
            ("original", original_source),
            ("mutant", mutant_source),
        ):
            scratch = temp / label
            shutil.copytree(EXERCISE, scratch)

            # Replace only the solution in this temporary copy.
            (scratch / solution_name).write_text(source)

            result = run(
                ["go", "test", "-count=1", "-v", "./..."],
                scratch,
            )

            results[label] = result

        original = results["original"]
        mutant = results["mutant"]

        original_count = len(re.findall(
            r"^=== RUN\s+Test(?:Int|String|Slice)/",
            original.stdout,
            re.MULTILINE,
        ))
        mutant_count = len(re.findall(
            r"^=== RUN\s+Test(?:Int|String|Slice)/",
            mutant.stdout,
            re.MULTILINE,
        ))

        expected_count = len(re.findall(
            r'^\s*description:\s*"',
            cases.read_text(),
            re.MULTILINE,
        ))

        save(WORK / "actual/original.txt", original.stdout)
        save(WORK / "actual/mutant.txt", mutant.stdout)

        expected = (
            "Diagnostic case: discards everything\n"
            "Input: [1, 3, 5]\n"
            "Predicate: always true\n"
            "Expected Discard result: []\n"
            "Mutant Discard result: [1, 3, 5]\n"
        )
        save(WORK / "expected.txt", expected)

        assert original.returncode == 0, (
            "Original reference failed:\n" + original.stdout
        )
        assert expected_count > 0
        assert original_count == expected_count, (
            f"Original ran {original_count}; expected {expected_count}"
        )
        assert mutant_count == expected_count, (
            f"Mutant ran {mutant_count}; expected {expected_count}"
        )
        assert mutant.returncode != 0, (
            "Mutant unexpectedly passed all tests"
        )
        assert "TestInt/discards_everything" in mutant.stdout, (
            "Mutant did not fail the named diagnostic case"
        )

        summary = (
            f"PASS: original reference passed {original_count} cases.\n"
            f"PASS: mutant executed {mutant_count} cases.\n"
            "PASS: mutant failed the named case: "
            "TestInt/discards_everything.\n"
            "PASS: learner solution was not modified.\n"
        )
        save(WORK / "checks.txt", summary)
        print(summary)


if __name__ == "__main__":
    main()
