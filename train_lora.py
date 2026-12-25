"""El curso: el modelo estudia ejercicios y quedan sus post-its. Usa la GPU.

    python train_lora.py curso
    python train_lora.py cortito --set examples=500 epochs=10
    python train_lora.py prueba --set examples=100 looks=1 score_sample=20     (un par de minutos)

Deja los post-its en `checkpoints/p05/NOMBRE/` y la historia del curso, con sus perillas, en
`runs/p05/training/NOMBRE.json`. Nunca lee los exámenes para estudiar: solo para comprobar que no se
haya colado nada. Después se rinde con:

    python answer_exam.py curso --exam rehearsal --set adapter=checkpoints/p05/curso

Donde la sesión se puede cortar (Colab), se guarda la partida cada tanto y se sigue con la misma orden:

    python train_lora.py grande --resume --set save_every=100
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
from text2sql.training import (
    CourseError,
    check_unseen,
    encode_all,
    pick_study,
    read_game,
    saved_game,
    spoken,
    train,
)

DATA = Path("data/p05")
ADAPTERS = Path("checkpoints/p05")
HISTORY = Path("runs/p05/training")
SETTINGS = "settings.json"  # con qué perillas empezó un curso que está a medias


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


def save_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def check_same_settings(unfinished: Path, settings: dict) -> None:
    """Un curso se sigue con las mismas perillas con las que empezó: si no, sería mitad y mitad."""
    before = json.loads((unfinished / SETTINGS).read_text(encoding="utf-8"))
    changes = [f"{k}: {before.get(k)} -> {v}" for k, v in settings.items() if v != before.get(k)]
    if changes:
        raise SystemExit(f"La partida guardada es con otras perillas ({', '.join(changes)})")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("name", help="cómo se va a llamar este curso")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="si quedó a medias, seguir desde la última partida guardada (ver save_every)",
    )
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
    if args.resume and folder.exists():
        print(f"El curso '{args.name}' ya está terminado: no hay nada que seguir")
        return
    if folder.exists() or (history.exists() and not args.resume):
        raise SystemExit(f"Ya hay un curso llamado '{args.name}': elegí otro nombre")
    # Mientras cursa, los post-its van a una carpeta aparte: con el nombre final hay solo cursos
    # terminados. Lo que haya ahí quedó de uno que se cortó.
    unfinished = ADAPTERS / f"{args.name}-a-medias"
    settings = {"name": model_config.name, "revision": model_config.revision, **asdict(config)}
    game = saved_game(unfinished)
    if not game and any(unfinished.glob("checkpoint-*")):
        raise SystemExit(
            f"En {unfinished} hay partidas guardadas, pero ninguna está entera. Si es una carpeta de "
            "Drive, probá de nuevo en unos minutos. Para empezar de cero, borrala"
        )
    if game:
        if not args.resume:
            raise SystemExit(
                f"'{args.name}' quedó a medias y tiene una partida guardada. Para seguirla, sumá "
                f"--resume. Para empezar de nuevo, borrá {unfinished}"
            )
        check_same_settings(unfinished, settings)
        step, minutes = game.name.split("-")[1], read_game(game)["minutes"]
        print(f"Sigue desde la corrección {step} (lleva {spoken(minutes)})", flush=True)
    else:
        shutil.rmtree(unfinished, ignore_errors=True)
        save_json(unfinished / SETTINGS, settings)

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
            model,
            tokenizer,
            rows,
            test_rows,
            config,
            unfinished,
            score,
            model_config.revision,
            resume=args.resume,
        )
    except CourseError as error:
        kept = saved_game(unfinished)
        if not any(unfinished.glob("checkpoint-*")):
            shutil.rmtree(unfinished, ignore_errors=True)
        note = f". Queda la partida de la corrección {kept.name.split('-')[1]}" if kept else ""
        raise SystemExit(f"Se cortó el curso: {error}{note}") from None

    record = {
        "name": args.name,
        "model": asdict(model_config),
        "prompt": asdict(prompt),
        "train": asdict(config),
        "course": asdict(course),
    }
    save_json(history, record)
    # Primero el nombre final y después la limpieza: si se corta en el medio, sobran partidas, pero no
    # se pierde el curso.
    unfinished.rename(folder)
    for game in folder.glob("checkpoint-*"):
        shutil.rmtree(game)
    (folder / SETTINGS).unlink()
    best = min(look.rehearsal for look in course.looks[1:])
    if best >= course.looks[0].rehearsal:
        print("Ojo: en ningún momento le fue mejor que antes de empezar. Este curso no sirvió.")
    print(
        f"Listo en {course.minutes} min, pico de {course.peak_gb} GB. Los post-its del mejor momento "
        f"(corrección {course.best_step}) están en {folder}, y la historia en {history}"
    )


if __name__ == "__main__":
    main()
