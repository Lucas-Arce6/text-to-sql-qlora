"""Los ejemplos: cuáles sirven para corregir corriendo la consulta y cómo se reparten."""

import pytest

from text2sql.data import (
    Example,
    is_hard,
    load_jsonl,
    save_jsonl,
    split_study,
    why_unusable,
)

DATABASE = "CREATE TABLE t (name TEXT, n INT); INSERT INTO t VALUES ('a', 1), ('b', 2), ('c', 2);"


def example(number, question=None, database=None):
    return Example(
        id=str(number),
        database=database or f"CREATE TABLE t{number} (a INT); INSERT INTO t{number} VALUES (1);",
        question=question or f"Question {number}?",
        sql=f"SELECT a FROM t{number}",
        hard=False,
    )


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("SELECT name FROM t WHERE n = 1", None),
        ("WITH x AS (SELECT * FROM t) SELECT SUM(n) FROM x;", None),
        ("DELETE FROM t", "not_reading"),
        ("SELECT YEAR(name) FROM t", "broken_query"),
        ("SELECT COUNT(*) FROM t WHERE n < strftime('%Y', 'now')", "not_fixed"),
        ("SELECT CURRENT_DATE FROM t", "not_fixed"),
        ("SELECT name FROM t WHERE n = 9", "empty"),
        ("SELECT MAX(n) FROM t WHERE n = 9", "only_nulls"),
        ("SELECT COUNT(*) FROM t WHERE n = 9", "only_zero"),
        ("SELECT name FROM t ORDER BY n DESC LIMIT 1", "tie"),
    ],
)
def test_why_unusable(sql, reason):
    assert why_unusable(DATABASE, sql) == reason


def test_broken_database_is_unusable():
    assert why_unusable("CREATE SCHEMA x; CREATE TABLE x.t (a INT);", "SELECT 1") == (
        "broken_database"
    )


@pytest.mark.parametrize(
    ("sql", "hard"),
    [
        ("SELECT AVG(n) FROM t WHERE n > 1", False),
        ("SELECT name FROM t WHERE name = 'join group by'", False),
        ("SELECT name, COUNT(*) FROM t GROUP BY name", True),
        ("SELECT * FROM a JOIN b ON a.id = b.id", True),
        ("SELECT name FROM t WHERE n = (SELECT MAX(n) FROM t)", True),
        ("SELECT name, RANK() OVER (ORDER BY n) FROM t", True),
        ("SELECT name FROM a UNION SELECT name FROM b", True),
    ],
)
def test_is_hard(sql, hard):
    assert is_hard(sql) is hard


def test_study_never_repeats_exam_questions_or_databases():
    exam = [example(1, "How many cats?"), example(2)]
    same_question = example(10, "  how many   CATS? ")
    same_database = example(11, database=exam[1].database.replace(" ", "\n"))
    clean = [example(n) for n in range(20, 30)]
    study, rehearsal = split_study([same_question, same_database, *clean], exam, 0, rehearsal=3)
    assert {e.id for e in study + rehearsal} == {str(n) for n in range(20, 30)}
    assert len(rehearsal) == 3 and len(study) == 7


def test_study_never_uses_a_table_of_the_exam():
    # Las mismas tablas con otras filas: el texto de la base cambia, pero ya las conocería.
    exam = [example(0, database="CREATE TABLE cats (id INT); INSERT INTO cats VALUES (1)")]
    twin = example(1, database="create table  cats (id int);\nINSERT INTO cats VALUES (1), (2)")
    clean = [example(n, database=f"CREATE TABLE t{n} (id INT)") for n in range(2, 6)]
    study, _ = split_study([twin, *clean], exam, 0, rehearsal=0)
    assert {e.id for e in study} == {e.id for e in clean}


def test_study_never_repeats_the_rehearsal():
    examples = [example(n, question=f"Same question {n % 5}?") for n in range(20)]
    study, rehearsal = split_study(examples, [], 0, rehearsal=2)
    assert not {e.question for e in study} & {e.question for e in rehearsal}


def test_same_seed_same_split():
    examples = [example(n) for n in range(50)]
    assert split_study(examples, [], 7, rehearsal=5) == split_study(examples, [], 7, rehearsal=5)
    assert split_study(examples, [], 7, rehearsal=5) != split_study(examples, [], 8, rehearsal=5)


def test_jsonl_round_trip_keeps_accents(tmp_path):
    examples = [example(1, "¿Cuántos años tiene 'Ñato'?"), example(2)]
    path = tmp_path / "carpeta" / "pila.jsonl"
    save_jsonl(path, examples)
    assert load_jsonl(path) == examples
    assert "Ñato" in path.read_text(encoding="utf-8")
