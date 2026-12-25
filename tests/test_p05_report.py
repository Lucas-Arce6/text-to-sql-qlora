"""La planilla de respuestas, la nota por parte y cuánto de una diferencia puede ser suerte."""

import json

import pytest

import answer_exam
import grade_exam
from text2sql.config import PromptConfig
from text2sql.data import Example
from text2sql.report import (
    Sheet,
    grade_sheet,
    load_sheet,
    mistakes,
    paired_margin,
    save_sheet,
    score,
    table,
)

DATABASE = "CREATE TABLE t (n INT); INSERT INTO t VALUES (1), (2), (3)"
EXAM = [
    Example("a", DATABASE, "How many?", "SELECT COUNT(*) FROM t", hard=False),
    Example("b", DATABASE, "The largest?", "SELECT MAX(n) FROM t", hard=False),
    Example("c", DATABASE, "The sum?", "SELECT SUM(n) FROM t", hard=True),
    Example("d", DATABASE, "The smallest?", "SELECT MIN(n) FROM t", hard=True),
]
PARTS = {"a": "common", "b": "common", "c": "hard", "d": "hard"}
ANSWERS = {
    "a": "SELECT COUNT(*) FROM t;",
    "b": "```sql\nSELECT MAX(n), 'extra' FROM t\n```",
    "c": "SELECT SUM(m) FROM t",
    "d": "I don't know.",
}


def sheet(name="base", answers=ANSWERS, exam="official"):
    return Sheet(name=name, exam=exam, answers=dict(answers), card={"model": "none"})


# --- la suerte -----------------------------------------------------------------------------------
def test_dos_iguales_no_tienen_diferencia_ni_margen():
    marks = [True, False] * 50
    assert paired_margin(marks, marks) == (0, 0, 0)


def test_el_margen_contiene_la_diferencia_y_es_repetible():
    before, after = [False] * 60 + [True] * 40, [False] * 40 + [True] * 60
    difference, low, high = paired_margin(before, after)
    assert difference == 20 and low < 20 < high and low > 0
    assert paired_margin(before, after) == (difference, low, high)


def test_con_pocas_preguntas_la_suerte_pesa_mas():
    few = paired_margin([False, True] * 5, [True, True] * 5)
    many = paired_margin([False, True] * 100, [True, True] * 100)
    assert few[0] == many[0] == 50
    assert few[2] - few[1] > many[2] - many[1]


def test_compara_las_mismas_preguntas_o_avisa():
    with pytest.raises(ValueError, match="mismas preguntas"):
        paired_margin([True], [True, False])


# --- la nota -------------------------------------------------------------------------------------
def test_cada_respuesta_cae_en_su_parte_con_su_motivo():
    graded = grade_sheet(sheet(), EXAM, PARTS)
    assert [v.kind for v in graded["common"]] == ["right", "right"]
    assert [v.strict for v in graded["common"]] == [True, False]
    assert [v.kind for v in graded["hard"]] == ["does_not_run", "no_query"]


def test_las_dos_notas_van_sobre_cien():
    graded = grade_sheet(sheet(), EXAM, PARTS)
    assert score(graded["common"]) == (100, 50)
    assert score(graded["hard"]) == (0, 0)


def test_la_tabla_tiene_un_renglon_por_modelo_y_una_columna_por_parte():
    graded = grade_sheet(sheet(), EXAM, PARTS)
    lines = table({"base": graded, "otro": graded}).splitlines()
    assert "comunes" in lines[0] and "difíciles" in lines[0] and "tienda" not in lines[0]
    assert lines[2].startswith("| base |") and lines[3].startswith("| otro |")
    assert "**100** (50)" in lines[2]


def test_los_errores_se_cuentan_por_tipo():
    assert mistakes(grade_sheet(sheet(), EXAM, PARTS)["hard"]) == {
        "wrong_result": 0,
        "does_not_run": 1,
        "no_query": 1,
    }


# --- la planilla ---------------------------------------------------------------------------------
def test_la_planilla_vuelve_igual(tmp_path):
    path = tmp_path / "hoja" / "base-official.json"
    save_sheet(path, sheet(answers={"a": "SELECT 'ñ'"}))
    assert load_sheet(path) == sheet(answers={"a": "SELECT 'ñ'"})


@pytest.mark.parametrize("answers", [{"a": "SELECT 1"}, {**ANSWERS, "z": "SELECT 1"}])
def test_una_planilla_incompleta_o_de_otro_examen_se_rechaza(answers):
    with pytest.raises(ValueError, match="no coincide"):
        grade_sheet(sheet(answers=answers), EXAM, PARTS)


# --- los programas, con un modelo de mentira -----------------------------------------------------
def test_rendir_y_corregir_de_punta_a_punta(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(answer_exam, "load_exam", lambda name, limit=None: EXAM)
    monkeypatch.setattr(answer_exam, "PAPERS", {})  # este examen es inventado
    monkeypatch.setattr(grade_exam, "load_exam", lambda name, limit=None: EXAM)
    monkeypatch.setattr(grade_exam, "parts_of", lambda name, exam: PARTS)
    monkeypatch.setattr(answer_exam, "load_model", lambda config: (None, None))
    asked = []

    def fake_answer(model, tokenizer, conversations, config):
        asked.extend(conversations)
        return list(ANSWERS.values())

    monkeypatch.setattr(answer_exam, "answer", fake_answer)
    answer_exam.main(["base", "--exam", "official", "--set", "shots=3"])
    saved = json.loads((tmp_path / "runs/p05/answers/base-official.json").read_text("utf-8"))
    assert saved["answers"] == ANSWERS
    assert saved["card"]["prompt"] == {"sample_rows": 3, "shots": 3}
    assert len(asked) == 4 and len(asked[0]) == 8  # las reglas, 3 casos de a dos y la pregunta

    grade_exam.main(["base", "--errors", "1"])
    text = capsys.readouterr().out
    assert "**100** (50)" in text and "The sum?" in text


def test_avisa_si_dos_planillas_rindieron_con_hojas_distintas(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(grade_exam, "load_exam", lambda name, limit=None: EXAM)
    monkeypatch.setattr(grade_exam, "parts_of", lambda name, exam: PARTS)
    for name, paper in (("a", "1"), ("b", "2"), ("c", "1")):
        card = {"model": {"name": "m"}, "prompt": {"shots": 0}, "paper": paper}
        path = tmp_path / f"runs/p05/answers/{name}-official.json"
        save_sheet(path, Sheet(name, "official", ANSWERS, card))
    grade_exam.main(["a", "c"])
    same = capsys.readouterr().out
    assert "Ojo" not in same and "oficial entero: +0 (+0 a +0)" in same
    grade_exam.main(["a", "b"])
    assert "Ojo" in capsys.readouterr().out


def test_no_compara_si_uno_rindio_menos_preguntas(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(grade_exam, "load_exam", lambda name, limit=None: EXAM[:limit])
    monkeypatch.setattr(grade_exam, "parts_of", lambda name, exam: {e.id: "common" for e in exam})
    for name, count in (("entero", 4), ("corto", 2)):
        answers = dict(list(ANSWERS.items())[:count])
        path = tmp_path / f"runs/p05/answers/{name}-official.json"
        save_sheet(path, Sheet(name, "official", answers, {"paper": name}))
    grade_exam.main(["entero", "corto"])
    out = capsys.readouterr().out
    assert "corto rindió 2 preguntas y entero 4" in out
    assert "comunes: no se compara" in out


def test_corregir_sin_planilla_explica_que_falta():
    with pytest.raises(SystemExit, match="answer_exam"):
        grade_exam.main(["nadie"])


def test_el_pedido_por_defecto_no_lleva_ayuda():
    assert PromptConfig().shots == 0
