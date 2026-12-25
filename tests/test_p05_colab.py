"""El viaje a Colab: qué va en el paquete, y que el cuaderno haga lo que dice, sin Colab ni placa."""

import json
import os
import re
import shlex
import sys
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

import answer_exam
import grade_exam
import train_lora
from colab import pack
from text2sql.config import TrainConfig
from text2sql.data import Example, save_jsonl
from text2sql.report import load_sheet
from text2sql.training import Course, Look

PROJECT = Path(pack.__file__).resolve().parent.parent
CARS = "CREATE TABLE cars (id INT, brand TEXT); INSERT INTO cars VALUES (1, 'Fiat'), (2, 'Ford')"
BIG = "Qwen/Qwen3-8B"


def notebook() -> dict:
    return json.loads((PROJECT / "colab/train_8b.ipynb").read_text(encoding="utf-8"))


def code_cells() -> list[str]:
    return ["".join(c["source"]) for c in notebook()["cells"] if c["cell_type"] == "code"]


@pytest.fixture
def package(tmp_path) -> Path:
    """El paquete, armado con dos ejercicios de mentira."""
    exercise = Example("s1", CARS, "The brand of car 1?", "SELECT brand FROM cars", False)
    for pile in ("study", "rehearsal"):
        save_jsonl(tmp_path / f"data/p05/{pile}.jsonl", [exercise])
    (tmp_path / "data/p05/exam_pool.jsonl").write_text("no hace falta allá", encoding="utf-8")
    pack.main()
    return next((tmp_path / "runs/p05/colab").glob("*.zip"))


# --- el paquete ----------------------------------------------------------------------------------
def test_el_paquete_trae_lo_justo(package):
    names = set(zipfile.ZipFile(package).namelist())
    assert {
        "train_lora.py",
        "answer_exam.py",
        "grade_exam.py",
        "conftest.py",
        "pyproject.toml",
        "requirements.txt",
        "text2sql/training.py",
        "exams/official.jsonl",
        "exams/shop.jsonl",
        "exams/shots.jsonl",
        "tests/test_p05_resume.py",
        "colab/requirements.txt",
        "colab/train_8b.ipynb",
        "data/p05/study.jsonl",
        "data/p05/rehearsal.jsonl",
    } <= names
    assert not [n for n in names if re.search(r"^(docs|runs|checkpoints)/|cache|exam_pool", n)]


def test_la_pagina_no_viaja(package):
    """Allá no está FastAPI: un solo archivo que la pida haría fallar los tests del cuaderno."""
    box = zipfile.ZipFile(package)
    programs = [name for name in box.namelist() if name.endswith(".py")]
    asks = re.compile(
        r"^\s*(from|import) (fastapi|uvicorn|serve|record_exam|build_page|text2sql\.app)",
        re.MULTILINE,
    )
    assert [n for n in programs if asks.search(box.read(n).decode("utf-8"))] == []


def test_cada_version_del_codigo_tiene_su_paquete_y_el_cuaderno_pide_ese(package, tmp_path):
    """Si no, después de un arreglo el cuaderno seguiría usando el paquete viejo que quedó en Drive."""
    copy = package.with_name("train_8b.ipynb")
    assert f'PACKAGE = "{package.name}"' in "".join(
        json.loads(copy.read_text("utf-8"))["cells"][2]["source"]
    )
    pack.main()
    assert [p.name for p in package.parent.glob("*.zip")] == [package.name]  # nada cambió
    (tmp_path / "data/p05/study.jsonl").write_text("otra cosa", encoding="utf-8")
    pack.main()
    (other,) = package.parent.glob("*.zip")
    assert other.name != package.name and other.name in copy.read_text("utf-8")


def test_sin_ejercicios_no_hay_paquete():
    with pytest.raises(SystemExit, match="get_data"):
        pack.main()


def test_las_versiones_son_las_mismas():
    def pins(path):
        return dict(re.findall(r"^([\w-]+)==(\S+)", path.read_text(encoding="utf-8"), re.MULTILINE))

    here, there = pins(PROJECT / "requirements.txt"), pins(PROJECT / "colab/requirements.txt")
    assert there and there.items() <= here.items()
    assert "torch" not in there  # se usa la que trae Colab


# --- el cuaderno ---------------------------------------------------------------------------------
def test_el_cuaderno_pide_una_t4_y_no_trae_salidas():
    data = notebook()
    assert data["metadata"]["accelerator"] == "GPU"
    assert data["metadata"]["colab"]["gpuType"] == "T4"
    assert all(not c.get("outputs") for c in data["cells"])


@pytest.fixture
def colab(package, tmp_path, monkeypatch):
    """Una sesión de Colab de mentira: `play(n)` corre una celda, y `space` es lo que comparten."""
    content = tmp_path / "content"
    content.mkdir()
    events = []
    google = ModuleType("google.colab")
    google.drive = SimpleNamespace(
        mount=lambda where: Path(where, "MyDrive").mkdir(parents=True, exist_ok=True),
        flush_and_unmount=lambda: events.append("guardar"),
    )
    google.files = SimpleNamespace(
        upload=lambda: events.append("subir") or {"x (1).zip": package.read_bytes()}
    )
    google.runtime = SimpleNamespace(unassign=lambda: events.append("soltar"))
    monkeypatch.setitem(sys.modules, "google", ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.colab", google)
    if os.name == "nt":  # en Windows un enlace pide permisos de administrador; una "unión", no
        import _winapi

        def junction(self, target, target_is_directory=False):
            _winapi.CreateJunction(str(target), str(self))

        monkeypatch.setattr(Path, "symlink_to", junction)
    space = {"__name__": "__main__"}
    gpu = SimpleNamespace(text="GPU 0: Tesla T4")

    def play(number):
        cell = code_cells()[number].replace("/content", content.as_posix())
        exec(cell, space)  # noqa: S102 (es nuestro propio cuaderno)

    monkeypatch.setattr("subprocess.getoutput", lambda _: gpu.text)
    return SimpleNamespace(play=play, space=space, events=events, content=content, gpu=gpu)


def test_un_paso_que_falla_frena_el_cuaderno(colab):
    colab.play(0)
    python = shlex.quote(Path(sys.executable).as_posix())
    colab.space["run"](f"{python} -c \"print('año')\"")
    with pytest.raises(RuntimeError, match="Falló"):
        colab.space["run"](f"{python} -c \"print('uy'); raise SystemExit(3)\"")
    log = colab.content / "drive/MyDrive/text-to-sql-qlora/colab-log.txt"
    assert "año" in log.read_text(encoding="utf-8") and "uy" in log.read_text(encoding="utf-8")


def test_si_drive_tropieza_al_anotar_el_programa_sigue(colab, capsys):
    colab.play(0)
    log = colab.content / "drive/MyDrive/text-to-sql-qlora/colab-log.txt"
    log.unlink(missing_ok=True)
    log.mkdir()  # abrirlo para escribir da un OSError, como cuando Drive no contesta
    python = shlex.quote(Path(sys.executable).as_posix())
    colab.space["run"](f"{python} -c \"print('uno'); print('dos')\"")
    out = capsys.readouterr().out
    assert "uno" in out and "dos" in out


def test_sin_placa_avisa_antes_de_empezar(colab):
    colab.gpu.text = "NVIDIA-SMI has failed"
    with pytest.raises(RuntimeError, match="T4"):
        colab.play(0)
    assert not colab.events


def test_el_paquete_se_sube_una_sola_vez(colab):
    colab.play(0)
    colab.play(0)
    assert colab.events == ["subir"]


def test_un_archivo_equivocado_no_queda_guardado(colab, package):
    package.write_bytes(b"una foto")
    with pytest.raises(RuntimeError, match="text-to-sql-qlora.zip"):
        colab.play(0)
    assert not list((colab.content / "drive/MyDrive/text-to-sql-qlora").glob("*.zip"))


def test_el_cuaderno_de_punta_a_punta(colab, toy_model, toy_tokenizer, monkeypatch, capsys):
    """Las órdenes de verdad, con los programas de verdad: lo único de mentira es el modelo."""
    loaded, courses, others = [], [], []

    def load(config):
        loaded.append(config)
        return toy_model, toy_tokenizer

    def course(*args, **options):
        courses.append((args[4], options))
        (args[5] / "adapter_config.json").write_text("{}", encoding="utf-8")
        return Course([Look(0, 0, 1, 1, None), Look(1, 1, 0.5, 0.5, None)], 1, 0.1, 0)

    monkeypatch.setattr(answer_exam, "load_model", load)
    monkeypatch.setattr(answer_exam, "answer", lambda m, t, papers, c: ["SELECT 1"] * len(papers))
    monkeypatch.setattr(train_lora, "load_model", load)
    monkeypatch.setattr(train_lora, "pick_study", lambda study, count: study)
    monkeypatch.setattr(train_lora, "check_unseen", lambda study, reserved: None)
    monkeypatch.setattr(train_lora, "train", course)
    programs = {
        "answer_exam.py": answer_exam.main,
        "train_lora.py": train_lora.main,
        "grade_exam.py": grade_exam.main,
    }

    def run(command):
        _python, program, *arguments = shlex.split(command)
        monkeypatch.chdir(colab.space["WORK"])
        if program in programs:
            programs[program](arguments)
        else:
            others.append(command)

    def run_all():
        colab.play(0)
        colab.space["run"] = run
        for number in range(1, len(code_cells())):
            colab.play(number)

    run_all()
    assert ["pip" in o or "pytest" in o for o in others] == [True, True]
    assert {c.name for c in loaded} == {BIG} and len({c.revision for c in loaded}) == 1
    assert [c.adapter for c in loaded] == ["", "", "", "checkpoints/p05/grande"]
    # La misma receta que el chico. Lo único distinto es que guarda la partida.
    assert courses == [
        (TrainConfig(examples=15_000, score_sample=0, save_every=100), {"resume": True})
    ]
    saved = colab.content / "drive/MyDrive/text-to-sql-qlora/runs/p05/answers"
    assert {p.name for p in saved.iterdir()} == {
        f"{name}-{exam}.json"
        for name in ("grande-base", "grande-base-3", "grande")
        for exam in ("official", "shop")
    }
    assert load_sheet(saved / "grande-base-3-shop.json").card["prompt"]["shots"] == 3
    assert "| grande-base-3 |" in capsys.readouterr().out
    assert colab.events == ["subir", "guardar", "soltar"]

    run_all()  # correrlo de nuevo no repite nada
    assert len(loaded) == 4 and len(courses) == 1
