"""El corrector: compara resultados, no textos, y da dos notas."""

import pytest

from text2sql.grading import grade, is_ordered, is_stable, same_result
from text2sql.sandbox import Table


def table(rows, columns=None):
    width = len(rows[0]) if rows else 0
    return Table(tuple(columns or (f"c{i}" for i in range(width))), [tuple(row) for row in rows])


def both(expected, got, ordered=False):
    """Las dos notas juntas: (responde la pregunta, idéntica a la referencia)."""
    return tuple(same_result(expected, got, ordered=ordered, strict=s) for s in (False, True))


ANA_BOB = table([("Ana", 3), ("Bob", 5)], ["name", "total"])


def test_column_names_do_not_matter():
    assert both(ANA_BOB, table([("Ana", 3), ("Bob", 5)], ["who", "n"])) == (True, True)


def test_same_rows_in_another_order_is_right():
    assert both(ANA_BOB, table([("Bob", 5), ("Ana", 3)])) == (True, True)


def test_order_counts_when_the_reference_orders():
    assert both(ANA_BOB, table([("Bob", 5), ("Ana", 3)]), ordered=True) == (False, False)
    assert both(ANA_BOB, table([("Ana", 3), ("Bob", 5)]), ordered=True) == (True, True)


def test_extra_or_swapped_columns_are_right_but_not_strict():
    assert both(ANA_BOB, table([(3, "Ana"), (5, "Bob")])) == (True, False)
    assert both(ANA_BOB, table([(1, "Ana", 3), (2, "Bob", 5)])) == (True, False)


def test_missing_column_is_wrong():
    assert both(ANA_BOB, table([("Ana",), ("Bob",)])) == (False, False)


def test_repeated_rows_count():
    once, twice = table([("Ana",)]), table([("Ana",), ("Ana",)])
    assert both(once, twice) == (False, False)
    assert both(twice, once) == (False, False)


def test_numbers_match_by_value():
    assert both(table([(1, 0.3)]), table([(1.0, 0.1 + 0.2)])) == (True, True)
    assert both(table([(1234567,)]), table([(1234568,)])) == (False, False)
    assert both(table([(2.5,)]), table([(2.51,)])) == (False, False)


def test_text_and_number_are_different():
    assert both(table([(5,)]), table([("5",)])) == (False, False)


def test_columns_must_match_row_by_row():
    # Los mismos valores en cada columna, pero cruzados: Ana tendría el total de Bob.
    assert both(ANA_BOB, table([("Ana", 5), ("Bob", 3)])) == (False, False)


def test_two_equal_columns_need_two_columns():
    twins = table([(1, 1), (2, 2)])
    assert both(twins, table([(1,), (2,)])) == (False, False)
    assert both(twins, table([(1, 1), (2, 2)])) == (True, True)


def test_the_right_pairing_is_found_among_lookalikes():
    # La primera y la tercera columna tienen los mismos valores; solo la tercera va con el nombre.
    expected = table([("a", 1), ("b", 2)])
    assert both(expected, table([(2, "a", 1), (1, "b", 2)])) == (True, False)


@pytest.mark.parametrize(
    ("sql", "ordered"),
    [
        ("SELECT a FROM t ORDER BY a", True),
        ("select a from t\norder   by a desc limit 3;", True),
        ("SELECT a FROM (SELECT a FROM t ORDER BY a LIMIT 3)", False),
        ("SELECT a, RANK() OVER (ORDER BY a) FROM t", False),
        ("SELECT a FROM t WHERE b = 'order by'", False),
        ("SELECT a FROM t -- order by a", False),
    ],
)
def test_order_inside_a_subquery_does_not_count(sql, ordered):
    assert is_ordered(sql) is ordered


DATABASE = """
CREATE TABLE sales (seller TEXT, amount INT);
INSERT INTO sales VALUES ('Ana', 10), ('Bob', 20), ('Ana', 15), ('Eva', 20);
"""
REFERENCE = "SELECT seller, SUM(amount) FROM sales GROUP BY seller"


def test_right_answer_written_another_way():
    answer = "SELECT SUM(s.amount) AS t, s.seller FROM sales s GROUP BY 2 ORDER BY t"
    verdict = grade(DATABASE, REFERENCE, answer)
    assert (verdict.kind, verdict.right, verdict.strict) == ("right", True, False)


def test_wrong_result():
    verdict = grade(DATABASE, REFERENCE, "SELECT seller, MAX(amount) FROM sales GROUP BY seller")
    assert (verdict.kind, verdict.right, verdict.strict) == ("wrong_result", False, False)


def test_no_query_and_broken_query_have_their_own_kind():
    assert grade(DATABASE, REFERENCE, None).kind == "no_query"
    broken = grade(DATABASE, REFERENCE, "SELECT name FROM sales")
    assert broken.kind == "does_not_run"
    assert "no such column: name" in broken.detail


def test_an_answer_cannot_change_the_database():
    assert grade(DATABASE, REFERENCE, "DELETE FROM sales").kind == "does_not_run"


def test_a_broken_reference_is_our_mistake_not_the_models():
    with pytest.raises(ValueError, match="referencia"):
        grade(DATABASE, "SELECT nope FROM sales", REFERENCE)


def test_ties_make_a_reference_unstable():
    # Bob y Eva empatan en 20: "el que más vendió de una vez" puede ser cualquiera de los dos.
    assert not is_stable(DATABASE, "SELECT seller FROM sales ORDER BY amount DESC LIMIT 1")
    assert is_stable(DATABASE, "SELECT seller FROM sales ORDER BY amount LIMIT 1")
    assert is_stable(DATABASE, REFERENCE)


@pytest.mark.parametrize(
    ("sql", "stable"),
    [
        # Agrupar ordena por nombre: dar vuelta las filas no alcanza para ver el empate.
        ("SELECT seller, SUM(amount) t FROM sales GROUP BY seller ORDER BY t DESC LIMIT 1", True),
        ("SELECT seller, MAX(amount) t FROM sales GROUP BY seller ORDER BY t DESC LIMIT 1", False),
        ("SELECT seller, MAX(amount) t FROM sales GROUP BY seller ORDER BY t DESC;", False),
        ("SELECT seller, 'limit' FROM sales ORDER BY amount, seller -- limit", True),
    ],
)
def test_ties_after_grouping(sql, stable):
    assert is_stable(DATABASE.replace("15", "16"), sql) is stable


def test_ties_are_found_even_with_a_primary_key():
    database = """
    CREATE TABLE cats (id INTEGER PRIMARY KEY, name TEXT, age INT);
    INSERT INTO cats VALUES (1, 'Mora', 7), (2, 'Tom', 7), (3, 'Pie', 1);
    CREATE VIEW old AS SELECT * FROM cats WHERE age > 5;
    """
    assert not is_stable(database, "SELECT name FROM cats ORDER BY age DESC LIMIT 1")
    assert is_stable(database, "SELECT COUNT(*) FROM old")
