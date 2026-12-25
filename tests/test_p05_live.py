"""Lo que ve la página: el resultado de una consulta, y el mismo modelo con y sin post-its."""

import json
import threading
import time
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from text2sql import live
from text2sql.config import AppConfig, ModelConfig, PromptConfig
from text2sql.live import Student
from text2sql.shown import shown

CATS = "CREATE TABLE cats (name TEXT, age INT); INSERT INTO cats VALUES ('Mora', 3), ('Ñato', 7)"
ENDLESS = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n"


# --- el resultado --------------------------------------------------------------------------------
def test_muestra_las_primeras_filas_y_el_total():
    many = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n LIMIT 90) SELECT i FROM n"
    )
    assert shown(CATS, many, most=2) == {"columns": ["i"], "rows": [[1], [2]], "total": 90}
    assert shown(CATS, "SELECT * FROM cats", most=20)["rows"] == [["Mora", 3], ["Ñato", 7]]


def test_lo_que_json_no_sabe_escribir_va_como_texto():
    odd = "SELECT 9e999, x'00ff', 9007199254740993, 9007199254740991, 2.5, NULL"
    rows = shown(CATS, odd, most=5)["rows"]
    assert rows == [["inf", "00ff", "9007199254740993", 9007199254740991, 2.5, None]]
    json.dumps(rows, allow_nan=False)


def test_un_texto_larguisimo_se_corta():
    [[text]] = shown(CATS, "SELECT printf('%5000s', 'x')", most=5)["rows"]
    assert len(text) == 201 and text.endswith("…")


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        (None, "no_query"),
        ("DELETE FROM cats", "not_allowed"),
        ("SELECT zeroblob(9000000)", "too_big"),
        ("SELECT nombre FROM cats", "sqlite"),
        (ENDLESS, "too_slow"),
    ],
)
def test_cada_error_dice_su_motivo(sql, reason):
    error = shown(CATS, sql, most=5)["error"]
    assert error["reason"] == reason
    if reason == "sqlite":
        assert error["message"] == "no such column: nombre"


# --- el alumno -----------------------------------------------------------------------------------
@pytest.fixture
def student(monkeypatch):
    """Un modelo de mentira que contesta si tenía los post-its puestos, y tarda un poco."""
    model = SimpleNamespace(notes=True)

    @contextmanager
    def without(model):
        model.notes = False
        try:
            yield
        finally:
            model.notes = True

    def answer(model, tokenizer, conversations, config, quiet=False):
        at_first = model.notes
        time.sleep(0.01)
        assert model.notes == at_first, "le cambiaron los post-its mientras escribía"
        [messages] = conversations
        assert "CREATE TABLE cats" in messages[-1]["content"]
        return [f"```sql\nSELECT '{'after' if at_first else 'before'}'\n```"]

    monkeypatch.setattr(live, "without_adapter", without)
    monkeypatch.setattr(live, "answer", answer)
    return Student(model, None, ModelConfig(), PromptConfig())


def test_con_y_sin_post_its(student):
    assert student.write(CATS, "How many cats?", notes=False)[0] == "SELECT 'before'"
    assert student.write(CATS, "How many cats?", notes=True)[0] == "SELECT 'after'"


def test_dos_a_la_vez_no_se_mezclan(student):
    got = []

    def ask(notes: bool) -> None:
        got.append((notes, *student.write(CATS, "How many cats?", notes)))

    threads = [threading.Thread(target=ask, args=(i % 2 == 0,)) for i in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(got) == 12
    assert all(sql == f"SELECT '{'after' if notes else 'before'}'" for notes, sql, _ in got)
    slowest = max(seconds for _, _, seconds in got)
    assert slowest < 0.1, "contó la espera de los que estaban antes en la fila"


@pytest.mark.parametrize("name", ["max_question", "visitors", "shown_rows"])
def test_las_perillas_de_la_pagina_no_aceptan_cero(name):
    with pytest.raises(ValueError, match="1 o más"):
        AppConfig(**{name: 0})
