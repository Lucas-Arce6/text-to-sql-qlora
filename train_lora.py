"""El curso: el modelo estudia ejercicios y quedan sus post-its. Usa la GPU.

    python train_lora.py curso
    python train_lora.py cortito --set examples=500 epochs=10
    python train_lora.py prueba --set examples=100 looks=1 score_sample=20     (un par de minutos)

Deja los post-its en `checkpoints/p05/NOMBRE/` y la historia del curso, con sus perillas, en
`runs/p05/training/NOMBRE.json`. Nunca lee los exámenes para estudiar: solo para comprobar que no se
haya colado nada. Después se rinde con:

    python answer_exam.py curso --exam rehearsal --set adapter=checkpoints/p05/curso
"""

import argparse
import json
import shutil
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from text2sql.config import ModelConfig, PromptConfig, TrainConfig, add_settings, with_settings
from text2sql.data import Example, load_jsonl
from text2sql.exams import load_official, load_shop
from text2sql.grading import grade
from text2sql.model import answer, load_model
from text2sql.prompt import build_messages, extract_sql
from text2sql.training import CourseError, check_unseen, encode_all, pick_study, train

DATA = Path("data/p05")
ADAPTERS = Path("checkpoints/p05")
HISTORY = Path("runs/p05/training")


def load_piles() -> tuple[list[Example], list[Example]]:
    """El estudio y el simulacro."""
    if not (DATA / "study.jsonl").exists():
        raise SystemExit(f"Falta {DATA / 'study.jsonl'}: primero corré get_data.py")
    return load_jsonl(DATA / "study.jsonl"), load_jsonl(DATA / "rehearsal.jsonl")


def make_score(tokenizer, sample: list[Example], config: ModelConfig, prompt: PromptConfig):
    """Una función que le toma `sample` al modelo y devuelve la nota sobre 100."""
    conversations = [build_messages(e.database, e.question, prompt) for e in sample]

    def score(model) -> float:
        texts = answer(model, tokenizer, conversations, config, quiet=True)
        marks = [grade(e.database, e.sql, extract_sql(t)).right for e, t in zip(sample, texts)]
        return 100 * sum(marks) / len(marks)

    return score


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("name", help="cómo se va a llamar este curso")
    add_settings(parser)
    args = parser.parse_args(argv)
    try:
        config, model_config, prompt = with_settings(
            args.set, TrainConfig(), ModelConfig(), PromptConfig()
        )
    except ValueError as error:
        parser.error(str(error))
    # Se estudia con la misma hoja que después se rinde, y se empieza del modelo tal como viene.
    if model_config.adapter or model_config.thinking or prompt != PromptConfig():
        parser.error("en el curso no se tocan adapter, thinking, shots ni sample_rows")
    folder, history = ADAPTERS / args.name, HISTORY / f"{args.name}.json"
    if folder.exists() or history.exists():
        raise SystemExit(f"Ya hay un curso llamado '{args.name}': elegí otro nombre")
    # Mientras cursa, los post-its van a una carpeta aparte: con el nombre final hay solo cursos
    # terminados. Lo que haya ahí quedó de uno que se cortó.
    unfinished = ADAPTERS / f"{args.name}-a-medias"
    shutil.rmtree(unfinished, ignore_errors=True)

    everything, rehearsal = load_piles()
    try:
        study = pick_study(everything, config.examples)
        check_unseen(study, [*load_official(), *load_shop(), *rehearsal])
        print(f"Cargando {model_config.name}...", flush=True)
        model, tokenizer = load_model(model_config)
        rows = encode_all(tokenizer, study, prompt, config.max_tokens)
        test_rows = encode_all(tokenizer, rehearsal, prompt, config.max_tokens)
        print(
            f"Estudia {len(rows)} ejercicios, {config.epochs} vez/veces "
            f"({len(study) - len(rows)} no entraban en max_tokens={config.max_tokens}; del "
            f"simulacro, {len(rehearsal) - len(test_rows)})",
            flush=True,
        )
        sample = rehearsal[: config.score_sample]
        score = make_score(tokenizer, sample, model_config, prompt) if sample else None
        course = train(
            model, tokenizer, rows, test_rows, config, unfinished, score, model_config.revision
        )
    except CourseError as error:
        shutil.rmtree(unfinished, ignore_errors=True)
        raise SystemExit(f"Se cortó el curso: {error}") from None
    unfinished.rename(folder)

    record = {
        "name": args.name,
        "model": asdict(model_config),
        "prompt": asdict(prompt),
        "train": asdict(config),
        "course": asdict(course),
    }
    history.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(record, ensure_ascii=False, indent=1)
    history.write_text(text + "\n", encoding="utf-8", newline="\n")
    best = min(look.rehearsal for look in course.looks[1:])
    if best >= course.looks[0].rehearsal:
        print("Ojo: en ningún momento le fue mejor que antes de empezar. Este curso no sirvió.")
    print(
        f"Listo en {course.minutes} min, pico de {course.peak_gb} GB. Los post-its del mejor momento "
        f"(corrección {course.best_step}) están en {folder}, y la historia en {history}"
    )


if __name__ == "__main__":
    main()
