"""Guardar el examen corregido para la página.

    python record_exam.py

Lee las planillas de `runs/p05/answers/`, las corrige y deja `text2sql/app/static/exam.json`, que es
lo que muestra la página. No usa la GPU. Las planillas no están en el repo: si falta alguna corta, para no
pisar el examen publicado con uno a medias.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from text2sql.recorded import Entrant, exam_page

RUNS = Path("runs/p05")
PAGE = Path(__file__).resolve().parent / "text2sql" / "app" / "static" / "exam.json"
EXAMS = ("official", "shop")
ENTRANTS = [
    Entrant("Qwen3-1.7B", "base", "base-3", "quince-mil", place="RTX 2060"),
    Entrant("Qwen3-8B", "grande-base", "grande-base-3", "grande", place="Colab T4"),
]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=Path, default=RUNS, help="dónde están las planillas")
    args = parser.parse_args(argv)
    if not any((args.runs / "answers").glob("*.json")):
        raise SystemExit(
            f"No hay planillas en {args.runs / 'answers'}: primero corré answer_exam.py"
        )
    names = [name for e in ENTRANTS for name in (e.before, e.shots, e.after)]
    sheets = [args.runs / "answers" / f"{n}-{exam}.json" for n in names for exam in EXAMS]
    if missing := [sheet.name for sheet in sheets if not sheet.exists()]:
        raise SystemExit(f"No toqué {PAGE.name}: faltan las planillas {', '.join(missing)}")
    try:
        page = exam_page(ENTRANTS, args.runs)
    except ValueError as error:
        raise SystemExit(f"No pude: {error}") from None
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(page, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    PAGE.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"Guardado en {PAGE} ({PAGE.stat().st_size / 1000:.0f} KB)")
    for model in page["models"]:
        for stage, marks in model["scores"].items():
            shown = {part: mark[0] if mark else "pendiente" for part, mark in marks.items()}
            print(f"  {model['name']}, {stage}: {shown}")
    for entrant, model in zip(ENTRANTS, page["models"], strict=True):
        if any(model["scores"]["after"].values()) and model["course"] is None:
            history = args.runs / "training" / f"{entrant.after}.json"
            print(f"Ojo: falta {history}: la página no va a contar cómo fue ese curso")


if __name__ == "__main__":
    main()
