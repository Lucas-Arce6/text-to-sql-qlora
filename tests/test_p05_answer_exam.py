"""Rendir: una sola vez, y siempre con la misma hoja que el "antes"."""

import pytest

import answer_exam
from answer_exam import PAPERS, fingerprint, load_exam
from text2sql.config import PromptConfig
from text2sql.exams import load_shots
from text2sql.prompt import build_messages
from text2sql.report import load_sheet


@pytest.fixture
def desk(monkeypatch):
    """Un modelo de mentira que anota cuántas veces lo cargaron."""
    loads = []
    monkeypatch.setattr(answer_exam, "load_model", lambda c: loads.append(c.name) or (None, None))
    monkeypatch.setattr(answer_exam, "answer", lambda m, t, papers, c: ["SELECT 1"] * len(papers))
    return loads


@pytest.mark.parametrize("exam, shots", sorted(PAPERS))
def test_la_hoja_es_la_del_antes(exam, shots):
    """Si esto cambia, las notas nuevas no se comparan con las de las etapas 1 y 2."""
    prompt = PromptConfig(shots=shots)
    papers = [build_messages(e.database, e.question, prompt, load_shots()) for e in load_exam(exam)]
    assert fingerprint(papers) == PAPERS[exam, shots]


def test_estan_las_cuatro_hojas():
    assert set(PAPERS) == {(exam, shots) for exam in ("official", "shop") for shots in (0, 3)}


def test_once_no_rinde_dos_veces(desk, capsys):
    answer_exam.main(["x", "--exam", "shop", "--once"])
    sheet = load_sheet(answer_exam.ANSWERS / "x-shop.json")
    answer_exam.main(["x", "--exam", "shop", "--once"])
    assert len(desk) == 1  # la segunda vez ni cargó el modelo
    assert load_sheet(answer_exam.ANSWERS / "x-shop.json") == sheet
    assert "ya está rendido" in capsys.readouterr().out


def test_once_rinde_lo_que_falta(desk):
    answer_exam.main(["x", "--exam", "shop", "--once"])
    answer_exam.main(["x", "--exam", "official", "shop", "--once"])
    assert len(desk) == 2 and (answer_exam.ANSWERS / "x-official.json").exists()


def test_otra_hoja_corta_antes_de_cargar(desk, monkeypatch):
    monkeypatch.setitem(PAPERS, ("shop", 0), "otra")
    with pytest.raises(SystemExit, match="shop.*no es la misma hoja"):
        answer_exam.main(["x", "--exam", "shop"])
    assert not desk


def test_con_otra_cantidad_de_filas_a_la_vista_no_hay_hoja_fija(desk):
    answer_exam.main(["x", "--exam", "shop", "--set", "sample_rows=0"])
    assert len(desk) == 1
