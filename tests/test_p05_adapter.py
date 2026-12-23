"""Ponerle y sacarle los post-its al modelo. Con un Qwen3 de juguete, en la CPU."""

import copy
from contextlib import nullcontext

import pytest
import torch
from peft import LoraConfig, get_peft_model

import ask
from text2sql.config import ModelConfig
from text2sql.model import AdapterError, add_adapter, without_adapter

TOY = ModelConfig(name="toy/qwen", revision="abc")
WORDS = torch.tensor([[5, 9, 40, 7]])


@pytest.fixture
def notes(toy_model, tmp_path):
    """Una carpeta con post-its escritos, y lo que contesta el modelo que los escribió."""
    config = LoraConfig(
        r=2,
        target_modules="all-linear",
        task_type="CAUSAL_LM",
        base_model_name_or_path=TOY.name,
        revision=TOY.revision,
    )
    model = get_peft_model(copy.deepcopy(toy_model), config).eval()
    model.peft_config["default"].base_model_name_or_path = TOY.name
    with torch.no_grad():
        for name, weights in model.named_parameters():
            if "lora_B" in name:
                weights.fill_(0.1)
    model.save_pretrained(tmp_path / "notes")
    return tmp_path / "notes", model(WORDS).logits


def test_los_post_its_vuelven_iguales_del_disco(toy_model, notes):
    folder, expected = notes
    before = toy_model.eval()(WORDS).logits
    model = add_adapter(toy_model, str(folder), TOY)
    assert torch.allclose(model(WORDS).logits, expected, atol=1e-5)
    assert not torch.allclose(before, expected, atol=1e-2)


def test_apagarlos_devuelve_el_modelo_de_antes(toy_model, notes):
    folder, expected = notes
    before = toy_model.eval()(WORDS).logits
    model = add_adapter(toy_model, str(folder), TOY)
    with without_adapter(model):
        assert torch.equal(model(WORDS).logits, before)
    assert torch.allclose(model(WORDS).logits, expected, atol=1e-5)  # y vuelven solos


def test_sin_post_its_no_hay_nada_que_apagar(toy_model):
    assert isinstance(without_adapter(toy_model), nullcontext)


def test_los_de_otro_modelo_se_rechazan(toy_model, notes):
    with pytest.raises(AdapterError, match="toy/qwen.*otro/modelo"):
        add_adapter(toy_model, str(notes[0]), ModelConfig(name="otro/modelo", revision="abc"))


def test_los_de_otra_version_del_mismo_modelo_se_rechazan(toy_model, notes):
    with pytest.raises(AdapterError, match="version|versión"):
        add_adapter(toy_model, str(notes[0]), ModelConfig(name=TOY.name, revision="otra"))


def test_una_carpeta_sin_post_its_avisa(toy_model, tmp_path):
    with pytest.raises(AdapterError, match="no hay post-its"):
        add_adapter(toy_model, str(tmp_path / "nada"), TOY)


def test_ask_muestra_el_antes_y_el_despues(monkeypatch, capsys):
    off = []

    class Off(nullcontext):
        def __enter__(self):
            off.append(True)

        def __exit__(self, *_):
            off.clear()

    def fake_answer(*_):
        return ["SELECT nombre FROM customers" if off else "SELECT COUNT(*) AS n FROM customers"]

    monkeypatch.setattr(ask, "load_model", lambda config: (None, None))
    monkeypatch.setattr(ask, "without_adapter", lambda model: Off())
    monkeypatch.setattr(ask, "answer", fake_answer)
    ask.main(["How many customers?", "--set", "adapter=x"])
    before, after = capsys.readouterr().out.split("DESPUÉS")
    assert "ANTES" in before and "no such column: nombre" in before
    assert "60" in after
    ask.main(["How many customers?"])
    assert "ANTES" not in capsys.readouterr().out  # sin post-its hay una sola respuesta
