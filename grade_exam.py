"""Corregir: la nota de cada modelo, por parte, y cuánto de la diferencia puede ser suerte.

    python grade_exam.py base base-3
    python grade_exam.py base --errors 5     (muestra 5 errores para leerlos)

No usa la GPU. El primer nombre es el "antes": contra ese se comparan los demás.
"""

import argparse
from collections.abc import Sequence

from answer_exam import ANSWERS, EXAM_NAMES, load_exam
from text2sql.data import Example
from text2sql.exams import official_parts
from text2sql.prompt import extract_sql
from text2sql.report import (
    KINDS,
    TITLES,
    Grades,
    Sheet,
    grade_sheet,
    load_sheet,
    mistakes,
    paired_margin,
    table,
)

# Las 200 del oficial juntas dicen más que cada mitad: con más preguntas pesa menos la suerte.
COMPARED = {TITLES[part]: (part,) for part in TITLES} | {"oficial entero": ("common", "hard")}


def parts_of(exam_name: str, exam: Sequence[Example]) -> dict[str, str]:
    """A qué parte de la tabla va cada pregunta."""
    return official_parts() if exam_name == "official" else {e.id: exam_name for e in exam}


def show_errors(sheet: Sheet, exam: Sequence[Example], most: int) -> None:
    """Las primeras equivocadas, con la consulta que se esperaba al lado."""
    wrong = 0
    for e in exam:
        verdict = grade_sheet(Sheet("", "", {e.id: sheet.answers[e.id]}), [e], {e.id: "x"})["x"][0]
        if verdict.right:
            continue
        print(f"\n[{e.id}] {e.question}\n  {KINDS[verdict.kind]}. {verdict.detail}")
        print(f"  esperada: {' '.join(e.sql.split())}")
        query = extract_sql(sheet.answers[e.id]) or sheet.answers[e.id]
        print(f"  escribió: {' '.join(query.split())}")
        wrong += 1
        if wrong == most:
            return


def warn_different_papers(name: str, sheet: Sheet, before: Sheet) -> None:
    """Comparar dos modelos vale si los dos vieron la misma hoja. Si no, que se sepa."""
    count, expected = len(sheet.answers), len(before.answers)
    if count != expected:
        print(f"Ojo: en {sheet.exam}, {name} rindió {count} preguntas y {before.name} {expected}")
        return
    if sheet.card.get("paper") == before.card.get("paper"):
        return
    mine, theirs = sheet.card.get("prompt", {}), before.card.get("prompt", {})
    changes = [
        f"{knob}: {theirs.get(knob)} -> {mine[knob]}"
        for knob in mine
        if mine[knob] != theirs.get(knob)
    ]
    what = ", ".join(changes) or "cambió el texto del pedido"
    print(f"Ojo: en {sheet.exam}, {name} no vio la misma hoja que {before.name} ({what})")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("names", nargs="+", help="los nombres usados al rendir; primero el 'antes'")
    parser.add_argument(
        "--exam", nargs="+", choices=EXAM_NAMES, help="por defecto, todos los que haya"
    )
    parser.add_argument("--errors", type=int, default=0, help="cuántos errores mostrar de cada uno")
    args = parser.parse_args(argv)

    grades: dict[str, Grades] = {}
    first_sheets: dict[str, Sheet] = {}  # las del "antes", una por examen
    for name in args.names:
        grades[name] = {}
        for exam_name in args.exam or EXAM_NAMES:
            path = ANSWERS / f"{name}-{exam_name}.json"
            if not path.exists():
                continue
            sheet = load_sheet(path)
            warn_different_papers(name, sheet, first_sheets.setdefault(exam_name, sheet))
            exam = load_exam(exam_name, len(sheet.answers))
            grades[name] |= grade_sheet(sheet, exam, parts_of(exam_name, exam))
            if args.errors:
                print(f"\n=== {name}, {exam_name}")
                show_errors(sheet, exam, args.errors)
        if not grades[name]:
            raise SystemExit(f"No hay respuestas de '{name}': primero corré answer_exam.py {name}")

    print("\nNota sobre 100: responde la pregunta (y, entre paréntesis, la estricta)\n")
    print(table(grades))
    print("\nErrores")
    for name, graded in grades.items():
        for part, verdicts in graded.items():
            kinds = ", ".join(f"{n} {KINDS[k]}" for k, n in mistakes(verdicts).items() if n)
            print(f"  {name}, {TITLES[part]}: {kinds or 'ninguno'}")
    before = args.names[0]
    for name in args.names[1:]:
        print(f"\nDe {before} a {name}, en puntos (y entre cuánto y cuánto podría estar de verdad)")
        for title, parts in COMPARED.items():
            if not all(part in grades[n] for n in (before, name) for part in parts):
                continue
            marks = [[v.right for p in parts for v in grades[n][p]] for n in (before, name)]
            if len(marks[0]) != len(marks[1]):
                print(f"  {title}: no se compara, no rindieron las mismas preguntas")
                continue
            difference, low, high = paired_margin(*marks)
            luck = "" if low > 0 or high < 0 else "  <- puede ser suerte"
            print(f"  {title}: {difference:+.0f} ({low:+.0f} a {high:+.0f}){luck}")


if __name__ == "__main__":
    main()
