from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[4]


def _load_yaml_files(directory: Path) -> list[dict]:
    items: list[dict] = []
    for path in sorted(directory.glob("*.yaml")):
        with path.open("r", encoding="utf-8") as handle:
            payload = yaml.safe_load(handle) or {}
        payload["source_file"] = path.name
        items.append(payload)
    return items


def list_scene_configs() -> list[dict]:
    return _load_yaml_files(ROOT / "configs" / "scenes")


def list_experiments() -> list[dict]:
    return _load_yaml_files(ROOT / "configs" / "experiments")
