"""Los exámenes cerrados: que estén completos, que corran y que nadie los haya estudiado."""

from collections import Counter
from pathlib import Path

import pytest

from text2sql.data import Example, load_jsonl, read_lines, tables_of, why_unusable
from text2sql.exams import (
    EXAMS,
    PARTS,
    RESERVED,
    draw,
    load_official,
    load_shop,
    official_parts,
)
from text2sql.grading import grade

DATA = Path("data/p05").resolve()  # como los programas: se corre desde la carpeta principal
REASONS = {"wrong_key", "ambiguous", "missing_data", "hidden_form"}


def fake_pool(size: int) -> list[Example]:
    return [Example(str(n), "", f"q{n}", "SELECT 1", hard=n % 2 == 0) for n in range(size)]


def test_el_oficial_tiene_cien_de_cada_parte_sin_repetir():
    official = load_official()
    assert Counter(official_parts().values()) == {"common": 100, "hard": 100}
    assert len({e.id for e in official}) == len({e.question for e in official}) == 200


def test_la_mitad_dificil_es_dificil():
    parts = official_parts()
    assert all(e.hard for e in load_official() if parts[e.id] == "hard")


def test_todas_las_respuestas_del_oficial_corren_y_se_corrigen_bien():
    for e in load_official():
        assert why_unusable(e.database, e.sql) is None, e.question
        verdict = grade(e.database, e.sql, e.sql)
        assert verdict.right and verdict.strict, e.question


def test_las_descartadas_tienen_motivo_y_no_estan_en_el_examen():
    discarded = read_lines(EXAMS / "discarded.jsonl")
    assert {line["reason"] for line in discarded} == REASONS
    assert {line["part"] for line in discarded} == {"common", "hard"}
    assert not {line["id"] for line in discarded} & {e.id for e in load_official()}


def test_los_dos_examenes_no_comparten_nombres_de_ejercicio():
    assert not {e.id for e in load_official()} & {e.id for e in load_shop()}
    assert PARTS == ("common", "hard", "shop")


def test_el_sorteo_no_se_mueve_si_sale_una_pregunta():
    pool = fake_pool(50)
    before = [e.id for e in draw(pool, "common")]
    after = [e.id for e in draw(pool[1:], "common")]
    assert after == [n for n in before if n != "0"]


def test_las_dificiles_no_repiten_las_reservadas_del_sorteo_comun():
    pool = fake_pool(RESERVED * 3)
    reserved = {e.id for e in draw(pool, "common")[:RESERVED]}
    hard = draw(pool, "hard")
    assert hard and all(e.hard for e in hard)
    assert not reserved & {e.id for e in hard}


@pytest.mark.skipif(not (DATA / "study.jsonl").exists(), reason="faltan los datos (get_data.py)")
def test_nadie_estudia_ni_ensaya_con_el_examen():
    exam = load_official() + load_shop()
    questions, databases = {e.question for e in exam}, {e.database for e in exam}
    for name in ("study", "rehearsal"):
        pile = load_jsonl(DATA / f"{name}.jsonl")
        assert not questions & {e.question for e in pile}
        assert not databases & {e.database for e in pile}
    exam_tables = set().union(*(tables_of(e.database) for e in exam))
    study = load_jsonl(DATA / "study.jsonl")
    assert not any(exam_tables & tables_of(e.database) for e in study)
