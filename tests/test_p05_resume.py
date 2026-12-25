"""Guardar la partida: un curso cortado y seguido tiene que dar lo mismo que uno sin cortes.

En Colab la sesión se puede cortar en cualquier momento. El modelo es el Qwen3 de juguete.
"""

import copy
from dataclasses import replace
from pathlib import Path

import pytest
import torch
from peft import PeftModel

from text2sql import training
from text2sql.config import PromptConfig, TrainConfig
from text2sql.data import Example
from text2sql.training import encode_all, saved_game, train

PETS = "CREATE TABLE pets (id INT, name TEXT); INSERT INTO pets VALUES (1, 'Ñata'), (2, 'Rex')"
NAMES = Example("a", PETS, "All the names?", "SELECT name FROM pets;", hard=False)
COUNT = Example("b", PETS, "How many pets?", "SELECT COUNT(*) FROM pets;", hard=False)
# 8 ejercicios de a 4 son 2 correcciones por pasada: con 4 pasadas, 8 en total. Mira en la 2, 4, 6
# y 8, y guarda la partida en la 3 y en la 6: a mitad de una pasada y al final de otra.
GAME = TrainConfig(
    examples=8,
    epochs=4,
    rank=4,
    lr=0.01,
    batch_size=2,
    accumulate=2,
    looks=4,
    score_sample=0,
    save_every=3,
)


class PowerCut(Exception):
    """Colab cortó la sesión."""


def cut_at(look: int):
    """Una nota que corta la luz en la mirada número `look` (la 0 es la de antes de empezar)."""
    count = iter(range(100))

    def score(_model) -> float:
        now = next(count)
        if now == look:
            raise PowerCut
        return float(now)

    return score


@pytest.fixture
def course(toy_model, toy_tokenizer):
    """Da el curso con una copia nueva del modelo: como prender otra compu."""
    study = encode_all(toy_tokenizer, [NAMES, COUNT] * 4, PromptConfig(), 2000)

    def give(folder, score=None, config=GAME, **options):
        model = copy.deepcopy(toy_model)
        return train(model, toy_tokenizer, study, study[:2], config, folder, score, **options)

    return give


def notes(model, folder) -> dict:
    loaded = PeftModel.from_pretrained(copy.deepcopy(model), folder)
    return {name: p for name, p in loaded.named_parameters() if "lora_" in name}


@pytest.mark.parametrize("look, last, left", [(2, 3, 3), (4, 6, 1)])
def test_cortado_y_seguido_da_lo_mismo(course, toy_model, tmp_path, look, last, left):
    whole = course(tmp_path / "whole")
    with pytest.raises(PowerCut):
        course(tmp_path / "cut", cut_at(look))
    assert saved_game(tmp_path / "cut").name == f"checkpoint-{last}"
    exams = []
    rest = course(tmp_path / "cut", lambda _model: exams.append(1) or 0.0, resume=True)

    assert len(exams) == left  # siguió desde la partida: no volvió a empezar
    assert [look.step for look in rest.looks] == [0, 2, 4, 6, 8]  # ninguna repetida ni perdida
    for one, two in zip(whole.looks, rest.looks, strict=True):
        assert two.rehearsal == pytest.approx(one.rehearsal, abs=1e-5)
        assert two.study == pytest.approx(one.study, abs=1e-5)
        assert two.seen == one.seen
    assert rest.best_step == whole.best_step
    expected = notes(toy_model, tmp_path / "whole")
    for name, value in notes(toy_model, tmp_path / "cut").items():
        assert torch.allclose(value, expected[name], atol=1e-5), name


def test_una_partida_a_medio_subir_no_cuenta(course, tmp_path):
    folder = tmp_path / "x"
    course(folder)
    newest, older = folder / "checkpoint-8", folder / "checkpoint-6"
    assert saved_game(folder) == newest
    weights = newest / "optimizer.pt"
    weights.write_bytes(weights.read_bytes()[:-10])  # Drive no llegó a subirlo entero
    assert saved_game(folder) == older
    (older / "trainer_state.json").unlink()  # o directamente no llegó
    assert saved_game(folder) == folder / "checkpoint-3"


def test_una_partida_sin_su_lista_no_cuenta(course, tmp_path):
    course(tmp_path / "x")
    (tmp_path / "x/checkpoint-8/watcher.json").write_text('{"looks": [', encoding="utf-8")
    (tmp_path / "x/checkpoint-6/watcher.json").unlink()
    assert saved_game(tmp_path / "x").name == "checkpoint-3"
    (tmp_path / "x/checkpoint-3/watcher.json").write_text("{}", encoding="utf-8")
    assert saved_game(tmp_path / "x") is None
    assert saved_game(tmp_path / "no-existe") is None


def test_volver_a_guardar_una_partida_rota_la_arregla(course, tmp_path):
    """La 6 quedó a medio subir: se sigue desde la 3, y al pasar otra vez por la 6 queda bien."""
    folder = tmp_path / "x"
    with pytest.raises(PowerCut):
        course(folder, cut_at(4))
    weights = folder / "checkpoint-6/optimizer.pt"
    weights.write_bytes(weights.read_bytes()[:-10])
    assert saved_game(folder).name == "checkpoint-3"
    course(folder, resume=True)
    assert training.read_game(folder / "checkpoint-6")


def test_si_se_corta_al_guardar_el_mejor_momento_las_partidas_siguen_valiendo(
    course, tmp_path, monkeypatch
):
    """El archivo nuevo se escribe al lado y recién entero reemplaza al anterior."""
    real, count = PeftModel.save_pretrained, iter(range(100))

    def dies_halfway(self, folder, **options):
        real(self, folder, **options)
        # La partida 3 ya existe: la mirada de la 4 es la segunda vez que guarda el mejor momento.
        if "checkpoint" not in str(folder) and next(count) == 1:
            (Path(folder) / "adapter_model.safetensors").write_bytes(b"a medias")
            raise PowerCut

    with monkeypatch.context() as patch:
        patch.setattr(PeftModel, "save_pretrained", dies_halfway)
        with pytest.raises(PowerCut):
            course(tmp_path / "x")
    assert saved_game(tmp_path / "x").name == "checkpoint-3"


def test_seguir_sin_partida_empieza_de_cero(course, tmp_path):
    result = course(tmp_path / "x", resume=True)
    assert [look.step for look in result.looks] == [0, 2, 4, 6, 8]


def test_cortado_justo_al_final_no_repite_nada(course, tmp_path):
    done = course(tmp_path / "x")
    again = course(tmp_path / "x", resume=True)
    assert again.looks == done.looks and again.best_step == done.best_step


def test_quedan_tres_partidas(course, tmp_path):
    course(tmp_path / "x", config=replace(GAME, save_every=1))
    assert {p.name for p in (tmp_path / "x").glob("checkpoint-*")} == {
        "checkpoint-6",
        "checkpoint-7",
        "checkpoint-8",
    }


def test_sin_save_every_no_guarda_partidas(course, tmp_path):
    course(tmp_path / "x", config=replace(GAME, save_every=0))
    assert not list((tmp_path / "x").glob("checkpoint-*"))


def test_los_minutos_y_la_memoria_se_acumulan(course, tmp_path, monkeypatch):
    clock = iter(range(0, 10**9, 60))  # cada vez que se mira el reloj pasó un minuto
    monkeypatch.setattr(training.time, "perf_counter", lambda: next(clock))
    with pytest.raises(PowerCut):
        course(tmp_path / "x", cut_at(4))
    before = training.read_game(tmp_path / "x/checkpoint-6")["minutes"]
    rest = course(tmp_path / "x", resume=True)
    assert before > 0 and rest.minutes > before


def test_avisa_por_donde_va(course, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(training, "NEWS_MINUTES", 0)
    course(tmp_path / "x")
    out = capsys.readouterr().out
    assert "corrección 5 de 8" in out and "falta" in out


@pytest.mark.skipif(not torch.cuda.is_available(), reason="sin GPU")
def test_en_la_placa_tambien(toy_model, toy_tokenizer, tmp_path):
    study = encode_all(toy_tokenizer, [NAMES, COUNT] * 4, PromptConfig(), 2000)

    def give(name, score=None, **options):
        model = copy.deepcopy(toy_model).half().cuda()
        folder = tmp_path / name
        return train(model, toy_tokenizer, study, study[:2], GAME, folder, score, **options)

    whole = give("whole")
    with pytest.raises(PowerCut):
        give("cut", cut_at(2))
    assert (tmp_path / "cut/checkpoint-3/scaler.pt").exists()  # la lupa también se guarda
    rest = give("cut", resume=True)
    for one, two in zip(whole.looks, rest.looks, strict=True):
        assert two.rehearsal == pytest.approx(one.rehearsal, abs=0.01)
