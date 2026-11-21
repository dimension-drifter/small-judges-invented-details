"""Offline setup checks: the package imports and the config files have the keys later steps rely on."""

from pathlib import Path
from typing import Any

import yaml

import study

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str) -> dict[str, Any]:
    with open(ROOT / "config" / name, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict), f"{name} must be a mapping"
    return data


def test_study_imports() -> None:
    assert study.__name__ == "study"


def test_run_config_keys() -> None:
    run = _load("run.yaml")
    for key in ("budget_usd", "budget_stop_fraction", "seed", "bootstrap_resamples", "scale", "run_q4"):
        assert key in run, f"run.yaml missing {key}"
    assert run["seed"] == 20261115
    assert run["bootstrap_resamples"] == 2000
    assert 0 < run["budget_stop_fraction"] <= 1


def test_models_config_keys() -> None:
    models = _load("models.yaml")
    for key in ("seed", "writers", "judges", "q4_cells", "client"):
        assert key in models, f"models.yaml missing {key}"
    assert set(models["writers"]) == {"W_A", "W_B", "W_C"}
    assert set(models["judges"]) == {"J1", "J2", "J3"}
    for role in [*models["writers"].values(), *models["judges"].values()]:
        assert {"provider", "developer", "settings"} <= set(role)
        assert "model" in role or "model_env" in role
    assert models["writers"]["W_A"]["expected_model"] == "gpt-6-luna"
    assert models["client"]["sdk_max_retries"] == 0
