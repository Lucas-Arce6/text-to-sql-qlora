"""La tienda inventada y su examen de 100 preguntas."""

from text2sql.data import is_hard
from text2sql.exams import load_shop
from text2sql.grading import grade, is_stable
from text2sql.sandbox import build_database, run_query
from text2sql.shop import shop_script


def ask(sql):
    return run_query(build_database(shop_script()), sql).rows


def test_same_seed_same_shop():
    assert shop_script(3) == shop_script(3)
    assert shop_script(3) != shop_script(4)


def test_every_order_points_to_real_rows():
    assert ask(
        "SELECT COUNT(*) FROM order_items i LEFT JOIN orders o ON o.id = i.order_id "
        "LEFT JOIN products p ON p.id = i.product_id WHERE o.id IS NULL OR p.id IS NULL"
    ) == [(0,)]
    assert ask(
        "SELECT COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id "
        "WHERE o.ordered_on < c.joined_on"
    ) == [(0,)]


def test_every_order_has_something_and_never_repeats_a_product():
    assert ask("SELECT COUNT(DISTINCT order_id) FROM order_items") == [(400,)]
    assert ask(
        "SELECT COUNT(*) FROM (SELECT 1 FROM order_items GROUP BY order_id, product_id "
        "HAVING COUNT(*) > 1)"
    ) == [(0,)]


def test_shop_exam_has_50_easy_and_50_hard():
    exam = load_shop()
    assert [e.hard for e in exam].count(True) == 50 and len(exam) == 100
    assert all(e.hard is is_hard(e.sql) for e in exam)
    assert len({e.question for e in exam}) == len({e.id for e in exam}) == 100


def test_shop_references_get_full_marks():
    for example in load_shop():
        verdict = grade(example.database, example.sql, example.sql)
        assert verdict.right and verdict.strict, example.question


def test_shop_questions_have_no_ties():
    assert [e.question for e in load_shop() if not is_stable(e.database, e.sql)] == []
