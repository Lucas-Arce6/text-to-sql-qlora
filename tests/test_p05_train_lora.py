"""El programa del curso, de punta a punta, con el modelo de juguete en la CPU."""

import copy
import json
from dataclasses import replace

import pytest

import train_lora
from text2sql.config import ModelConfig
from text2sql.data import Example
from text2sql.exams import load_official
from text2sql.model import add_adapter
from text2sql.plots import training_curves
from text2sql.training import Course, CourseError, Look, saved_game

CARS = "CREATE TABLE cars (id INT, brand TEXT); INSERT INTO cars VALUES (1, 'Fiat'), (2, 'Ford')"
BOATS = "CREATE TABLE boats (id INT, name TEXT); INSERT INTO boats VALUES (1, 'Ana')"
STUDY = [
    Example(
        f"s{i}", CARS, f"The brand of car {i}?", f"SELECT brand FROM cars WHERE id = {i};", False
    )
    for i in range(1, 9)
]
REHEARSAL = [Example("r1", BOATS, "The name of the boat?", "SELECT name FROM boats;", False)]
QUICK = [
    "examples=8",
    "rank=2",
    "batch_size=2",
    "accumulate=2",
    "looks=2",
    "max_tokens=2000",
    "max_new_tokens=8",
]


@pytest.fixture
def toys(toy_model, toy_tokenizer, monkeypatch):
    """El programa cree que cargó Qwen3 y leyó las pilas de verdad. Cada vez lo carga de nuevo."""
    toy_model.name_or_path = ModelConfig().name
    monkeypatch.setattr(
        train_lora, "load_model", lambda config: (copy.deepcopy(toy_model), toy_tokenizer)
    )
    monkeypatch.setattr(train_lora, "load_piles", lambda: (STUDY, REHEARSAL))


def test_de_punta_a_punta(toys, toy_model, tmp_path, capsys):
    train_lora.main(["mini", "--set", *QUICK])
    record = json.loads((tmp_path / "runs/p05/training/mini.json").read_text("utf-8"))
    assert record["train"]["rank"] == 2 and record["model"] == {**record["model"], "adapter": ""}
    assert [look["seen"] for look in record["course"]["looks"]] == [0, 4, 8]
    assert all(0 <= look["score"] <= 100 for look in record["course"]["looks"])
    out = capsys.readouterr().out
    assert "Estudia 8 ejercicios" in out and "Ojo" not in out
    # Los post-its quedan con el nombre y la versión del modelo: se pueden volver a pegar.
    assert add_adapter(toy_model, "checkpoints/p05/mini", ModelConfig())


def test_no_pisa_un_curso_hecho(toys, tmp_path):
    (tmp_path / "checkpoints/p05/mini").mkdir(parents=True)
    with pytest.raises(SystemExit, match="Ya hay un curso"):
        train_lora.main(["mini", "--set", *QUICK])


def test_si_se_corta_no_queda_nada_con_ese_nombre(toys, tmp_path, monkeypatch):
    def cut(*args, **_kwargs):
        args[5].mkdir(parents=True, exist_ok=True)  # ya había guardado algo
        raise CourseError("no entra en la placa")

    monkeypatch.setattr(train_lora, "train", cut)
    with pytest.raises(SystemExit, match="no entra en la placa"):
        train_lora.main(["mini", "--set", *QUICK])
    assert not list((tmp_path / "checkpoints/p05").iterdir())


def test_avisa_si_el_curso_no_sirvio(toys, tmp_path, monkeypatch, capsys):
    def useless(*args, **_kwargs):
        args[5].mkdir(parents=True, exist_ok=True)
        looks = [Look(0, 0, 0.5, 0.5, None), Look(1, 8, 0.6, 0.7, None)]
        return Course(looks, best_step=1, minutes=0.1, peak_gb=0)

    monkeypatch.setattr(train_lora, "train", useless)
    train_lora.main(["mini", "--set", *QUICK])
    assert "no sirvió" in capsys.readouterr().out


# --- seguir un curso cortado ----------------------------------------------------------------------
SAVING = [*QUICK, "save_every=1", "score_sample=1"]


@pytest.fixture
def cut(toys, monkeypatch):
    """Un curso al que se le cortó la luz en la última mirada, con una partida ya guardada."""

    def power_cut(*_args):
        count = iter(range(100))

        def score(_model):
            if next(count) == 2:
                raise KeyboardInterrupt
            return 50.0

        return score

    with monkeypatch.context() as patch:
        patch.setattr(train_lora, "make_score", power_cut)
        with pytest.raises(KeyboardInterrupt):
            train_lora.main(["mini", "--set", *SAVING])


def test_seguir_un_curso_cortado(cut, tmp_path, capsys):
    train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert "Sigue desde la corrección 1 (lleva 0 min)" in capsys.readouterr().out
    record = json.loads((tmp_path / "runs/p05/training/mini.json").read_text("utf-8"))
    looks = record["course"]["looks"]
    assert [look["seen"] for look in looks] == [0, 4, 8]
    assert looks[1]["score"] == 50  # esta es de antes del corte


def test_al_terminar_no_quedan_partidas(cut, tmp_path):
    train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert [p.name for p in (tmp_path / "checkpoints/p05").iterdir()] == ["mini"]
    left = {p.name for p in (tmp_path / "checkpoints/p05/mini").iterdir()}
    assert "adapter_model.safetensors" in left
    assert not any(name.startswith("checkpoint-") for name in left) and "settings.json" not in left


def test_seguir_sin_nada_guardado_empieza(toys, tmp_path):
    train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert (tmp_path / "checkpoints/p05/mini/adapter_config.json").exists()


def test_seguir_uno_terminado_no_hace_nada(toys, tmp_path, monkeypatch, capsys):
    (tmp_path / "checkpoints/p05/mini").mkdir(parents=True)
    monkeypatch.setattr(train_lora, "load_model", lambda config: pytest.fail("no hacía falta"))
    train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert "ya está terminado" in capsys.readouterr().out


def test_seguir_con_otras_perillas_avisa(cut, tmp_path):
    with pytest.raises(SystemExit, match="lr"):
        train_lora.main(["mini", "--resume", "--set", *SAVING, "lr=0.5"])
    assert saved_game(tmp_path / "checkpoints/p05/mini-a-medias")


def test_sin_resume_no_borra_una_partida(cut, tmp_path):
    with pytest.raises(SystemExit, match="--resume"):
        train_lora.main(["mini", "--set", *SAVING])
    assert saved_game(tmp_path / "checkpoints/p05/mini-a-medias")


@pytest.mark.parametrize("options", [["--resume"], []])
def test_si_ninguna_partida_esta_entera_no_borra_nada(cut, tmp_path, options):
    """Puede ser un tropiezo de Drive: borrar horas de curso lo decide una persona."""
    folder = tmp_path / "checkpoints/p05/mini-a-medias"
    for note in folder.glob("checkpoint-*/watcher.json"):
        note.unlink()
    with pytest.raises(SystemExit, match="ninguna está entera"):
        train_lora.main(["mini", *options, "--set", *SAVING])
    assert (folder / "checkpoint-1/optimizer.pt").exists()


def test_un_error_no_borra_partidas_aunque_no_se_vean_enteras(cut, tmp_path, monkeypatch):
    folder = tmp_path / "checkpoints/p05/mini-a-medias"

    def full(*_args, **_kwargs):
        for note in folder.glob("checkpoint-*/watcher.json"):
            note.unlink()
        raise CourseError("no entra en la placa")

    monkeypatch.setattr(train_lora, "train", full)
    with pytest.raises(SystemExit, match="no entra en la placa"):
        train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert (folder / "checkpoint-1/optimizer.pt").exists()


def test_un_error_no_borra_la_partida(cut, tmp_path, monkeypatch):
    def full(*_args, **_kwargs):
        raise CourseError("no entra en la placa")

    monkeypatch.setattr(train_lora, "train", full)
    with pytest.raises(SystemExit, match="no entra en la placa.*partida"):
        train_lora.main(["mini", "--resume", "--set", *SAVING])
    assert saved_game(tmp_path / "checkpoints/p05/mini-a-medias")


def test_no_estudia_nada_del_examen(toys, monkeypatch):
    cheat = replace(load_official()[0], id="machete")
    monkeypatch.setattr(train_lora, "load_piles", lambda: ([*STUDY[:7], cheat], REHEARSAL))
    with pytest.raises(SystemExit, match="machete.*examen"):
        train_lora.main(["mini", "--set", *QUICK])


@pytest.mark.parametrize(
    "pair", ["shots=3", "sample_rows=0", "thinking=true", "adapter=otro", "lr=-1"]
)
def test_un_pedido_imposible_se_rechaza(toys, pair):
    with pytest.raises(SystemExit):
        train_lora.main(["mini", "--set", *QUICK, pair])


def test_la_curva_se_dibuja(tmp_path):
    looks = [
        {"step": s, "seen": s * 16, "study": e, "rehearsal": r, "score": None}
        for s, e, r in ((0, 0.7, 0.7), (10, 0.4, 0.45), (20, 0.3, 0.4))
    ]
    record = {"name": "curso", "train": {"examples": 320, "epochs": 1}, "course": {"looks": looks}}
    training_curves([("5,000 questions, once", record)] * 2, tmp_path / "curva.png")
    assert (tmp_path / "curva.png").stat().st_size > 10_000
