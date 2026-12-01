"""Reads fruit manifests from a folder of YAML files.

One broken file must never stop the others, so problems are collected and returned, not raised.
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import ValidationError

from .schema import FruitManifest


@dataclass(frozen=True)
class LoadProblem:
    file: str
    reason: str


@dataclass
class LoadResult:
    manifests: list[FruitManifest] = field(default_factory=list)
    problems: list[LoadProblem] = field(default_factory=list)


def _first_error(exc: ValidationError) -> str:
    err = exc.errors()[0]
    where = ".".join(str(p) for p in err["loc"]) or "manifest"
    return f"{where}: {err['msg']}"


def load_manifests(folder: Path) -> LoadResult:
    result = LoadResult()
    if not folder.is_dir():
        result.problems.append(LoadProblem(str(folder), "fruit folder not found"))
        return result
    seen: set[tuple[str, str]] = set()
    for path in sorted(folder.glob("*.y*ml")):
        if path.suffix not in (".yaml", ".yml"):
            continue
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            manifest = FruitManifest.model_validate(raw)
        except ValidationError as exc:
            result.problems.append(LoadProblem(path.name, _first_error(exc)))
            continue
        except (yaml.YAMLError, OSError, UnicodeDecodeError) as exc:
            result.problems.append(LoadProblem(path.name, f"unreadable: {type(exc).__name__}"))
            continue
        key = (manifest.user_id, manifest.name)
        if key in seen:
            result.problems.append(LoadProblem(path.name, "duplicate fruit name for this user"))
            continue
        seen.add(key)
        result.manifests.append(manifest)
    return result
