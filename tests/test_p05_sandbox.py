"""El guardián: deja leer y nada más, y corta lo que se cuelga o pide de más."""

import time

import pytest

from text2sql.sandbox import Limits, QueryError, build_database, run_query

SCRIPT = """
CREATE TABLE cats (id INT, name TEXT, age INT);
INSERT INTO cats VALUES (1, 'Mora', 3), (2, 'Ñato', 7);
"""
ENDLESS = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n"


@pytest.fixture
def con():
    return build_database(SCRIPT)


def test_reads_rows_and_column_names(con):
    table = run_query(con, "SELECT name, age AS years FROM cats ORDER BY age;")
    assert table.columns == ("name", "years")
    assert table.rows == [("Mora", 3), ("Ñato", 7)]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM cats",
        "UPDATE cats SET age = 0",
        "INSERT INTO cats VALUES (3, 'x', 1)",
        "DROP TABLE cats",
        "CREATE TABLE dogs (id INT)",
        "ATTACH DATABASE 'other.db' AS other",
        "PRAGMA writable_schema = 1",
        "SELECT * FROM pragma_table_info('cats')",
        "SELECT load_extension('x')",
    ],
)
def test_only_reading_is_allowed(con, sql):
    with pytest.raises(QueryError):
        run_query(con, sql)
    assert run_query(con, "SELECT COUNT(*), SUM(age) FROM cats").rows == [(2, 10)]


def test_two_queries_are_refused(con):
    with pytest.raises(QueryError):
        run_query(con, "SELECT 1; SELECT 2")


@pytest.mark.parametrize("sql", ["", "   ", "-- nada"])
def test_empty_query_is_refused(con, sql):
    with pytest.raises(QueryError):
        run_query(con, sql)


def test_endless_query_is_stopped(con):
    start = time.monotonic()
    with pytest.raises(QueryError) as error:
        run_query(con, ENDLESS, Limits(seconds=0.2))
    assert error.value.reason == "too_slow"
    assert time.monotonic() - start < 1
    # Y la base sigue sirviendo para la próxima.
    assert run_query(con, "SELECT COUNT(*) FROM cats").rows == [(2,)]


def test_huge_value_is_refused(con):
    with pytest.raises(QueryError) as error:
        run_query(con, "SELECT zeroblob(1000000000)")
    assert error.value.reason == "too_big"


def test_many_big_values_are_refused_too(con):
    # Cada valor entra en su tope, pero juntos llenarían la memoria.
    sql = (
        "WITH RECURSIVE c(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM c) "
        "SELECT zeroblob(900000) FROM c LIMIT 4000"
    )
    with pytest.raises(QueryError) as error:
        run_query(con, sql)
    assert error.value.reason == "too_big"


def test_too_many_rows_is_refused(con):
    sql = "SELECT a.id FROM cats a, cats b"
    with pytest.raises(QueryError) as error:
        run_query(con, sql, Limits(max_rows=3))
    assert error.value.reason == "too_big"
    assert len(run_query(con, sql, Limits(max_rows=4)).rows) == 4


def test_error_says_what_sqlite_said(con):
    with pytest.raises(QueryError, match="no such column: weight"):
        run_query(con, "SELECT weight FROM cats")


def test_broken_database_script_is_an_error():
    with pytest.raises(QueryError):
        build_database("CREATE TABLE ((")
