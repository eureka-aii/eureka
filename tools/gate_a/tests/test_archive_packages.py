import subprocess
import sys
from pathlib import Path

from tools.gate_a.archive_packages import (
    archive_roots_from_paths,
    changed_archive_roots,
    default_targets,
    forbidden_tokens,
    validate_archive_package,
    validate_changed,
)


def completed(
    argv: tuple[str, ...],
    returncode: int = 0,
    stdout: str = "",
    stderr: str = "",
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(argv, returncode, stdout, stderr)


def _archive(root: Path) -> Path:
    package = root / "packages" / "eureka-archive-0001"
    (package / "library" / "Eureka").mkdir(parents=True)
    (package / "goals").mkdir()
    (package / "library" / "Eureka" / "One.lean").write_text(
        "import Mathlib\n\ntheorem one : True := trivial\n",
        encoding="utf-8",
    )
    (package / "lakefile.toml").write_text(
        'defaultTargets = ["EurekaArchive0001"]\n',
        encoding="utf-8",
    )
    (package / "lean-toolchain").write_text("leanprover/lean4:v4.30.0\n", encoding="utf-8")
    return package


def test_archive_roots_from_paths(tmp_path: Path):
    assert archive_roots_from_paths(
        tmp_path,
        [
            "packages/eureka-archive-0001/library/Eureka/Foo.lean",
            "packages/eureka-archive-0001/archive-manifest.json",
            "packages/not-an-archive/file",
            "library/Eureka/Foo.lean",
        ],
    ) == [tmp_path / "packages" / "eureka-archive-0001"]


def test_changed_archive_roots_from_git_diff(tmp_path: Path):
    def runner(argv, **_kwargs):
        argv = tuple(argv)
        if argv[0] == "git":
            return completed(
                argv,
                stdout="packages/eureka-archive-0002/library/Eureka/A.lean\nREADME.md\n",
            )
        raise AssertionError(argv)

    assert changed_archive_roots(tmp_path, "origin/main", runner) == [
        tmp_path / "packages" / "eureka-archive-0002"
    ]


def test_changed_archive_roots_git_failure_fails_closed(tmp_path: Path):
    def runner(argv, **_kwargs):
        return completed(tuple(argv), returncode=128)

    assert changed_archive_roots(tmp_path, "missing-base", runner) is None


def test_default_targets(tmp_path: Path):
    package = _archive(tmp_path)
    assert default_targets(package) == ["EurekaArchive0001"]


def test_forbidden_tokens_scan_archive_library(tmp_path: Path):
    package = _archive(tmp_path)
    (package / "library" / "Eureka" / "Bad.lean").write_text(
        "axiom bad : False\n",
        encoding="utf-8",
    )
    assert forbidden_tokens(package) == ["library/Eureka/Bad.lean:1: axiom bad : False"]


def test_validate_archive_package_runs_soundness_steps(tmp_path: Path):
    package = _archive(tmp_path)
    calls: list[tuple[tuple[str, ...], str]] = []

    def runner(argv, **kwargs):
        argv = tuple(argv)
        calls.append((argv, kwargs.get("cwd", "")))
        if argv[:3] == (sys.executable, "-m", "tools.gate_a.check_statement_binding"):
            if argv[3] == "generate":
                (package / "library" / "Eureka" / "OneBinding.lean").write_text(
                    "import Eureka.One\n\ntheorem one_binding_check : True := one\n",
                    encoding="utf-8",
                )
            elif argv[3] == "clean":
                (package / "library" / "Eureka" / "OneBinding.lean").unlink(missing_ok=True)
        return completed(argv)

    assert validate_archive_package(tmp_path, package, runner) == 0

    argv_only = [call[0] for call in calls]
    assert (
        sys.executable,
        "-m",
        "tools.gate_b",
        "validate",
        "packages/eureka-archive-0001",
        "--goals-root",
        "packages/eureka-archive-0001",
    ) in argv_only
    assert ("lake", "exe", "cache", "get") in argv_only
    assert ("lake", "build", "EurekaArchive0001", "--wfail") in argv_only
    # ADR-048 (verify-on-ingest): archive validation does NOT re-run leanchecker —
    # the proofs were kernel-replayed when active and are byte-identical now.
    assert not any(c[:3] == ("lake", "env", "leanchecker") for c in argv_only)


def test_validate_archive_package_does_not_replay(tmp_path: Path):
    # ADR-048 (verify-on-ingest): an archive package — even a large one — is NOT
    # leanchecker-replayed. The proofs were kernel-verified when active and are
    # byte-identical now; re-replay re-proves nothing and OOM'd the runner (#764).
    # Validation is packaging sanity (lake build --wfail) + provenance, not
    # re-verification.
    package = tmp_path / "packages" / "eureka-archive-0001"
    (package / "library" / "Eureka").mkdir(parents=True)
    (package / "goals").mkdir()
    names = [f"M{i}" for i in range(40)]
    for n in names:
        (package / "library" / "Eureka" / f"{n}.lean").write_text(
            "import Mathlib\n\ntheorem t : True := trivial\n", encoding="utf-8"
        )
    (package / "lakefile.toml").write_text(
        'defaultTargets = ["EurekaArchive0001"]\n', encoding="utf-8"
    )
    (package / "lean-toolchain").write_text("leanprover/lean4:v4.30.0\n", encoding="utf-8")

    calls: list[tuple[str, ...]] = []

    def runner(argv, **_kwargs):
        argv = tuple(argv)
        calls.append(argv)
        return completed(argv)

    assert validate_archive_package(tmp_path, package, runner) == 0

    assert not any(c[:3] == ("lake", "env", "leanchecker") for c in calls)  # never replays
    assert ("lake", "build", "EurekaArchive0001", "--wfail") in calls  # packaging sanity kept


def test_validate_changed_no_archive_changes_is_noop(tmp_path: Path):
    def runner(argv, **_kwargs):
        argv = tuple(argv)
        if argv[0] == "git":
            return completed(argv, stdout="README.md\n")
        raise AssertionError(argv)

    assert validate_changed(tmp_path, "origin/main", runner) == 0
