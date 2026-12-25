"""Las perillas desde la línea de comandos."""

from dataclasses import fields

import pytest

from text2sql.config import ModelConfig, PromptConfig, TrainConfig, with_settings


def test_cada_perilla_va_a_su_caja():
    prompt, model = with_settings(
        ["shots=3", "thinking=true", "batch_tokens = 8000"], PromptConfig(), ModelConfig()
    )
    assert prompt == PromptConfig(shots=3)
    assert model == ModelConfig(thinking=True, batch_tokens=8000)


def test_sin_tocar_nada_quedan_las_de_fabrica():
    assert with_settings([], PromptConfig()) == (PromptConfig(),)


@pytest.mark.parametrize(
    ("pair", "message"),
    [
        ("shots", "campo=valor"),
        ("temperatura=1", "no existe"),
        ("shots=tres", "número entero"),
        ("shots=-1", "de 0 a 3"),
        ("shots=4", "de 0 a 3"),
        ("thinking=quizas", "true"),
        ("max_new_tokens=0", "1 o más"),
    ],
)
def test_un_error_se_explica(pair, message):
    with pytest.raises(ValueError, match=message):
        with_settings([pair], PromptConfig(), ModelConfig())


@pytest.mark.parametrize(
    ("pair", "message"),
    [
        ("lr=0", "más de 0"),
        ("rank=0", "1 o más"),
        ("looks=0", "1 o más"),
        ("save_every=-1", "0 o más"),
        ("examples=0", "1 o más"),
        ("score_sample=-1", "0 o más"),
    ],
)
def test_un_curso_imposible_se_explica(pair, message):
    with pytest.raises(ValueError, match=message):
        with_settings([pair], ModelConfig(), PromptConfig(), TrainConfig())


def test_las_cajas_no_comparten_nombres():
    # Si dos cajas tuvieran una perilla con el mismo nombre, --set tocaría una sola sin avisar.
    names = [f.name for box in (ModelConfig, PromptConfig, TrainConfig) for f in fields(box)]
    assert len(names) == len(set(names))
