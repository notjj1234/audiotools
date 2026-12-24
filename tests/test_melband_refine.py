"""MelBand guitar refine must load the becruily checkpoint, not a None model."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

from audio_to_tab.roformer import (
    _instantiate_bs_roformer_model,
    _load_yaml,
    is_audio_separator_available,
    is_guitar_refine_available,
    melband_guitar_paths,
)


def test_melband_config_does_not_instantiate_a_none_model(tmp_path: Path, monkeypatch):
    """bs-roformer-infer returns None for mel_band_roformer; refine must not use that."""
    ckpt = tmp_path / "dummy.ckpt"
    ckpt.write_bytes(b"not-a-real-checkpoint")
    config = {
        "model": {
            "dim": 256,
            "depth": 1,
            "stereo": True,
            "num_stems": 1,
            "num_bands": 60,
            "mlp_expansion_factor": 1,
        }
    }
    monkeypatch.setattr(
        "torch.load",
        lambda *args, **kwargs: {},
    )
    if not is_audio_separator_available():
        with pytest.raises(RuntimeError, match="MelBand guitar refine is not available"):
            _instantiate_bs_roformer_model(config, ckpt, "cpu")
        return
    model = _instantiate_bs_roformer_model(config, ckpt, "cpu")
    assert model is not None


def test_melband_config_does_not_require_bs_roformer_import(tmp_path: Path, monkeypatch):
    """MelBand dispatch must not fail with ModuleNotFoundError when bs_roformer is absent (CI)."""
    ckpt = tmp_path / "dummy.ckpt"
    ckpt.write_bytes(b"not-a-real-checkpoint")
    config = {
        "model": {
            "dim": 256,
            "depth": 1,
            "stereo": True,
            "num_stems": 1,
            "num_bands": 60,
            "mlp_expansion_factor": 1,
        }
    }
    monkeypatch.setitem(sys.modules, "bs_roformer", None)
    monkeypatch.setattr("audio_to_tab.roformer._melband_roformer_cls", lambda: None)
    with pytest.raises(RuntimeError, match="MelBand guitar refine is not available"):
        _instantiate_bs_roformer_model(config, ckpt, "cpu")


def test_guitar_refine_available_requires_a_working_melband_backend(monkeypatch):
    monkeypatch.setattr("audio_to_tab.roformer.is_roformer_available", lambda: True)
    monkeypatch.setattr("audio_to_tab.roformer.is_audio_separator_available", lambda: False)
    monkeypatch.setattr(
        "audio_to_tab.roformer._melband_roformer_cls",
        lambda: None,
    )
    assert is_guitar_refine_available() is False


@pytest.mark.skipif(
    not is_audio_separator_available(),
    reason="MelBand guitar refine needs the audio-separator extra",
)
def test_becruily_checkpoint_loads_into_melband_model():
    ckpt, yaml_path = melband_guitar_paths()
    if not ckpt.is_file() or not yaml_path.is_file():
        pytest.skip("MelBand guitar weights are not cached")
    config = _load_yaml(yaml_path)
    model = _instantiate_bs_roformer_model(config, ckpt, "cpu")
    assert model is not None
    hidden = model.mask_estimators[0].to_freqs[0][0][0].weight.shape[0]
    dim = int(config["model"]["dim"])
    expansion = int(config["model"].get("mlp_expansion_factor") or 1)
    assert hidden == dim * expansion
