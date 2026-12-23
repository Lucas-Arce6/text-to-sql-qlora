"""Lo que ve el modelo y cómo se lee lo que contesta. Nada de esto usa la GPU."""

import pytest
import torch

from text2sql.config import ModelConfig, PromptConfig
from text2sql.data import Example, tables_of
from text2sql.exams import load_official, load_shop, load_shots
from text2sql.grading import grade
from text2sql.model import answer, in_batches
from text2sql.prompt import build_messages, describe_database, extract_sql
from text2sql.sandbox import build_database

DATABASE = (
    "CREATE TABLE pets (id INT, name TEXT, born DATE);"
    "INSERT INTO pets VALUES (1, 'Ñata', '2020-01-02'), (2, 'O''Hara', NULL), (3, 'Rex', "
    "'2021-05-05'), (4, 'Luna', '2022-07-07');"
    "CREATE TABLE empty_one (id INT);"
)
QUERY = "SELECT name FROM pets"


# --- lo que ve el modelo -------------------------------------------------------------------------
def test_se_ven_las_tablas_y_solo_las_primeras_tres_filas():
    text = describe_database(build_database(DATABASE), 3)
    assert "CREATE TABLE pets (id INT, name TEXT, born DATE)" in text
    assert "CREATE TABLE empty_one (id INT)" in text
    assert "'Rex'" in text and "Luna" not in text


def test_las_filas_conservan_tildes_comillas_y_vacios():
    text = describe_database(build_database(DATABASE), 3)
    assert "(1, 'Ñata', '2020-01-02')" in text
    assert "(2, 'O''Hara', NULL)" in text


def test_un_texto_larguisimo_no_se_come_el_pedido():
    con = build_database(f"CREATE TABLE t (x TEXT); INSERT INTO t VALUES ('{'a' * 5000}')")
    assert len(describe_database(con, 3)) < 300


def test_sin_filas_de_muestra_quedan_solo_las_tablas():
    text = describe_database(build_database(DATABASE), 0)
    assert "CREATE TABLE pets" in text and "Rex" not in text


def test_los_casos_resueltos_van_antes_de_la_pregunta():
    shots = [Example("s1", DATABASE, "All the names?", QUERY, hard=False)]
    messages = build_messages(DATABASE, "How many pets?", PromptConfig(shots=1), shots)
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert "All the names?" in messages[1]["content"] and QUERY in messages[2]["content"]
    assert "How many pets?" in messages[-1]["content"]
    assert "How many pets?" not in messages[1]["content"]


def test_el_mismo_pedido_con_y_sin_casos_resueltos():
    shots = [Example("s1", DATABASE, "All the names?", QUERY, hard=False)]
    alone = build_messages(DATABASE, "How many pets?", PromptConfig())
    helped = build_messages(DATABASE, "How many pets?", PromptConfig(shots=1), shots)
    assert alone[0] == helped[0] and alone[-1] == helped[-1]


def test_pedir_mas_casos_de_los_que_hay_avisa():
    with pytest.raises(ValueError, match="casos resueltos"):
        build_messages(DATABASE, "How many pets?", PromptConfig(shots=2), [])


def test_los_tres_casos_resueltos_andan_y_no_estan_en_los_examenes():
    shots, exams = load_shots(), load_official() + load_shop()
    assert len(shots) == 3
    assert all(grade(s.database, s.sql, s.sql).strict for s in shots)
    assert not {s.question for s in shots} & {e.question for e in exams}
    exam_tables = set().union(*(tables_of(e.database) for e in exams))
    assert not exam_tables & set().union(*(tables_of(s.database) for s in shots))


# --- leer la consulta aunque venga adornada ------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (QUERY, QUERY),
        (f"{QUERY};", QUERY),
        (f"```sql\n{QUERY};\n```", QUERY),
        (f"```\n{QUERY}\n```", QUERY),
        (f"Sure! Here is the query:\n\n```sql\n{QUERY};\n```\nIt lists the names.", QUERY),
        (f"{QUERY};\n\nThis query returns the names; it doesn't sort them.", QUERY),
        (f"{QUERY}\n\nThis query returns the names.", QUERY),
        (f"The query is: {QUERY};", QUERY),
        (f"```sql\n{QUERY};\n```\nOr also:\n```sql\nSELECT 2;\n```", QUERY),
        (f"<think>\nMaybe SELECT 1; or not.\n</think>\n\n{QUERY};", QUERY),
        (f"You can select the names with this:\n{QUERY};", QUERY),
        ("SELECT 'a;b' AS x FROM pets; SELECT 2", "SELECT 'a;b' AS x FROM pets"),
        ("SELECT name -- the name; not the id\nFROM pets;", None),
        (
            "With this you get it:\nWITH a AS (SELECT 1) SELECT * FROM a;",
            "WITH a AS (SELECT 1) SELECT * FROM a",
        ),
        ("```sql\nselect name\n\nfrom pets\n```", "select name\n\nfrom pets"),
        (f"```mysql\n{QUERY};\n```", QUERY),
        ("Answer: select name from pets;", "select name from pets"),
        (
            "WITH a AS (SELECT 1),\n\nb AS (SELECT 2)\n\nSELECT * FROM b\n\nIt reads b.",
            "WITH a AS (SELECT 1),\n\nb AS (SELECT 2)\n\nSELECT * FROM b",
        ),
        (f"```sql\n{QUERY}", QUERY),  # se quedó sin lugar antes de cerrar
    ],
)
def test_encuentra_la_consulta(text, expected):
    expected = expected or "SELECT name -- the name; not the id\nFROM pets"
    assert extract_sql(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "I can't answer that.", "Please select a table first.", "<think>\nSELECT 1; hmm, maybe"],
)
def test_si_no_hay_consulta_lo_dice(text):
    assert extract_sql(text) is None


def test_un_borrado_no_se_disfraza_de_consulta():
    # Se lee tal cual para que el guardián lo rechace y quede anotado como "no corre".
    assert extract_sql("```sql\nDROP TABLE pets;\n```") == "DROP TABLE pets"


# --- las tandas ----------------------------------------------------------------------------------
def test_las_tandas_respetan_el_tope_de_fichas_y_no_pierden_a_nadie():
    lengths = [10, 500, 20, 480, 30, 5]
    batches = in_batches(lengths, extra=100, limit=1200)
    assert sorted(i for batch in batches for i in batch) == list(range(6))
    for batch in batches:
        assert len(batch) == 1 or (max(lengths[i] for i in batch) + 100) * len(batch) <= 1200


def test_una_pregunta_mas_larga_que_el_tope_va_sola():
    assert in_batches([5000, 10], extra=100, limit=1000) == [[0], [1]]


def test_las_mas_largas_van_primero():
    # Si algo no entra en la memoria, se sabe en la primera tanda y no a los diez minutos.
    assert in_batches([1, 300, 2], extra=0, limit=300)[0] == [1]


class ParrotTokenizer:
    """Un tokenizador de mentira: una ficha por letra, con el relleno adelante."""

    def apply_chat_template(self, messages, **_):
        return messages[-1]["content"]

    def __call__(self, texts, padding=False, **_):
        ids = [[ord(char) for char in text] for text in texts]
        if not padding:
            return {"input_ids": ids}
        longest = max(map(len, ids))
        return Inputs(input_ids=torch.tensor([[0] * (longest - len(i)) + i for i in ids]))

    def batch_decode(self, rows, **_):
        return ["".join(chr(n) for n in row if n) for row in rows.tolist()]


class Inputs(dict):
    def to(self, _device):
        return self


class ParrotModel:
    """Un modelo de mentira que contesta repitiendo la pregunta."""

    device = "cpu"

    def generate(self, input_ids, **_):
        return torch.cat([input_ids, input_ids], dim=1)


def test_las_respuestas_vuelven_en_el_orden_de_las_preguntas():
    questions = ["mediana", "la más larga de todas", "a", "otra bien larga"]
    conversations = [[{"role": "user", "content": question}] for question in questions]
    config = ModelConfig(batch_tokens=60, max_new_tokens=10)
    assert answer(ParrotModel(), ParrotTokenizer(), conversations, config) == questions
