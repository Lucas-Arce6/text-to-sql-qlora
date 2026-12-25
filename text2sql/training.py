"""El curso: QLoRA, o cómo enseñarle un oficio a un modelo enorme en una placa de 6 GB.

El modelo es un manual de casi 2.000 millones de números. Va comprimido a 4 bits y no se toca: el
curso se escribe en post-its pegados arriba (LoRA), que son 17 millones, uno de cada cien. En cada
paso contesta unos ejercicios, se mira cuánto le erró a la consulta correcta y se corrigen un poquito
los post-its. El manual queda igual de principio a fin.

En Colab la sesión se puede cortar en cualquier momento, así que el curso guarda la partida cada tanto,
como un videojuego, y después sigue desde ahí.
"""

import json
import math
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import PrinterCallback, TrainerCallback
from trl import SFTConfig, SFTTrainer

from text2sql.config import PromptConfig, TrainConfig
from text2sql.data import Example, same_text, tables_of
from text2sql.model import chat_text
from text2sql.prompt import build_messages

GAME_NOTE = "watcher.json"  # lo que anota el celador en cada partida
HIDDEN = -100  # la marca que PyTorch saltea al poner la nota
# Cuánto de la placa puede usar. Sin tope, Windows le presta memoria común y sigue sin avisar, pero
# varias veces más lento: es mejor que corte y diga por qué.
MEMORY_SHARE = 0.88
GAMES_KEPT = 3  # si la última partida quedó a medio subir, se sigue desde una anterior
NEWS_MINUTES = 5  # cada cuánto avisa por dónde va
STUDY_ERROR, REHEARSAL_ERROR = "eval_study_loss", "eval_rehearsal_loss"  # como los llama TRL


class CourseError(Exception):
    """El curso no puede empezar o seguir. El mensaje dice qué tocar."""


@dataclass(frozen=True)
class Look:
    """Una parada para mirar cómo va."""

    step: int  # cuántas correcciones lleva
    seen: int  # cuántos ejercicios lleva hechos, contando repetidos
    study: float  # el error en una muestra fija de los ejercicios que estudia
    rehearsal: float  # el error en el simulacro, que no estudia
    score: float | None  # la nota corriendo las consultas, si se le tomó


@dataclass(frozen=True)
class Course:
    """Lo que queda de un curso, además de los post-its."""

    looks: list[Look]
    best_step: int
    minutes: float
    peak_gb: float


# --- la hoja de estudio --------------------------------------------------------------------------
def encode(tokenizer, example: Example, prompt: PromptConfig) -> dict[str, list[int]]:
    """Un ejercicio en fichas: la misma hoja del examen y, atrás, la consulta que había que escribir.

    `labels` dice qué se corrige. La hoja va tapada: no queremos que aprenda a escribir preguntas. La
    consulta va destapada, y también la ficha de "terminé": sin ella no aprendería a parar.
    """
    messages = build_messages(example.database, example.question, prompt)
    sheet = tokenizer(chat_text(tokenizer, messages))["input_ids"]
    query = tokenizer(example.sql + tokenizer.eos_token)["input_ids"]
    return {"input_ids": sheet + query, "labels": [HIDDEN] * len(sheet) + query}


def encode_all(
    tokenizer, examples: Iterable[Example], prompt: PromptConfig, max_tokens: int
) -> list[dict[str, list[int]]]:
    """Todos los que entran en `max_tokens`. El que no entra se saca: cortado, enseñaría a dejar las
    consultas por la mitad."""
    rows = (encode(tokenizer, example, prompt) for example in examples)
    return [row for row in rows if len(row["input_ids"]) <= max_tokens]


def pick_study(study: Sequence[Example], count: int) -> list[Example]:
    """Los primeros `count` del estudio, que ya viene mezclado: los 500 están adentro de los 5.000."""
    if count > len(study):
        raise CourseError(f"examples={count}, pero en el estudio hay {len(study)}")
    return list(study[:count])


def check_unseen(study: Iterable[Example], reserved: Iterable[Example]) -> None:
    """Corta si en el estudio hay algo del examen o del simulacro: la nota no valdría nada."""
    reserved = list(reserved)
    questions = {same_text(e.question) for e in reserved}
    tables = set().union(*(tables_of(e.database) for e in reserved))
    for e in study:
        if same_text(e.question) in questions or tables & tables_of(e.database):
            raise CourseError(f"{e.id} usa una pregunta o una tabla del examen: no se estudia")


# --- la partida guardada -------------------------------------------------------------------------
def read_game(game: Path) -> dict | None:
    """Lo que anotó el celador al guardar esta partida. None si la partida no está entera.

    Drive sube los archivos de a uno y sin orden: si la sesión muere en el medio, puede faltar alguno.
    Por eso la nota dice qué archivos había y cuánto pesaba cada uno.
    """
    try:
        note = json.loads((game / GAME_NOTE).read_text(encoding="utf-8"))
        complete = all((game.parent / f).stat().st_size == n for f, n in note["files"].items())
    except (OSError, ValueError, KeyError):
        return None
    return note if complete else None


def saved_game(folder: Path) -> Path | None:
    """La última partida entera de un curso, si hay alguna."""
    games = sorted(folder.glob("checkpoint-*"), key=lambda p: -int(p.name.split("-")[1]))
    return next((game for game in games if read_game(game)), None)


# --- el curso ------------------------------------------------------------------------------------
def spoken(minutes: float) -> str:
    """Un tiempo dicho como lo diría una persona: `3 h 20 min`."""
    hours, rest = divmod(round(minutes), 60)
    return f"{hours} h {rest:02} min" if hours else f"{rest} min"


class Watcher(TrainerCallback):
    """Mira el curso desde afuera: para cada tanto, toma el simulacro y guarda el mejor momento.

    Con `game`, sigue desde esa partida: recupera las miradas, el mejor momento y el reloj.
    """

    def __init__(
        self,
        folder: Path,
        config: TrainConfig,
        per_epoch: int,
        score: Callable | None,
        game: Path | None = None,
    ):
        self.folder, self.config, self.per_epoch, self.score = folder, config, per_epoch, score
        self.looks: list[Look] = []
        self.best = math.inf
        self.best_step = 0
        self._study = math.nan  # el error en lo estudiado, que se mide justo antes del simulacro
        self._minutes_before = self._peak_before = 0.0  # lo de las sesiones anteriores
        if game:
            note = read_game(game)
            self.looks = [Look(**look) for look in note["looks"]]
            self.best, self.best_step = note["best"], note["best_step"]
            self._minutes_before, self._peak_before = note["minutes"], note["peak_gb"]
        self._start = time.perf_counter()
        self._first: tuple[int, float] | None = None  # en qué corrección y minuto arrancó hoy
        self._last_news = self.minutes()

    def minutes(self) -> float:
        """Cuánto lleva el curso, sumando todas las sesiones."""
        return self._minutes_before + (time.perf_counter() - self._start) / 60

    def peak_gb(self) -> float:
        now = torch.cuda.max_memory_allocated() / 1e9 if torch.cuda.is_available() else 0.0
        return max(self._peak_before, now)

    def on_step_begin(self, args, state, control, **_):
        if self._first is None:
            self._first = (state.global_step, self.minutes())

    def on_step_end(self, args, state, control, **_):
        every = state.max_steps / self.config.looks
        stops = {round(every * k) for k in range(1, self.config.looks + 1)}
        control.should_evaluate = state.global_step in stops
        self._tell_news(state.global_step, state.max_steps)

    def _tell_news(self, step: int, last: int) -> None:
        now = self.minutes()
        if now - self._last_news < NEWS_MINUTES or step == last:
            return
        self._last_news = now
        first, since = self._first
        left = (now - since) / (step - first) * (last - step)
        print(
            f"  corrección {step} de {last}, {spoken(now)}: falta más o menos {spoken(left)} "
            f"(pico de {self.peak_gb():.1f} GB)",
            flush=True,
        )

    def on_save(self, args, state, control, **_):
        """El Trainer ya guardó los post-its de este momento, el optimizador y el dado. Acá va lo que
        sabe el celador, y la lista de lo que tiene que haber para que la partida valga."""
        game = Path(args.output_dir) / f"checkpoint-{state.global_step}"
        files = [f for f in (*game.iterdir(), *self.folder.glob("adapter_*")) if f.is_file()]
        # Si esta partida ya estaba, a medio subir, su nota vieja no cuenta: se escribe de nuevo.
        files = [f for f in files if f.name != GAME_NOTE]
        note = {
            "looks": [asdict(look) for look in self.looks],
            "best": self.best,
            "best_step": self.best_step,
            "minutes": self.minutes(),
            "peak_gb": self.peak_gb(),
            "files": {f.relative_to(self.folder).as_posix(): f.stat().st_size for f in files},
        }
        (game / GAME_NOTE).write_text(json.dumps(note, indent=1), encoding="utf-8")
        print(f"  partida guardada en la corrección {state.global_step}", flush=True)

    def on_log(self, args, state, control, logs=None, **_):
        for name in ("loss", STUDY_ERROR, REHEARSAL_ERROR):
            if name in logs and not math.isfinite(logs[name]):
                raise CourseError(
                    f"el error dio {logs[name]} en la corrección {state.global_step}: las cuentas "
                    "se fueron de rango. Bajá lr (por ejemplo, a la mitad)"
                )

    def on_evaluate(self, args, state, control, model=None, metrics=None, **_):
        if STUDY_ERROR in metrics:  # en cada parada llegan las dos: primero esta
            self._study = metrics[STUDY_ERROR]
            return
        step, rehearsal = state.global_step, metrics[REHEARSAL_ERROR]
        if step > 0 and rehearsal < self.best:
            self.best, self.best_step = rehearsal, step
            self._save_best(model)
        score = self._take_exam(model) if self.score else None
        seen = round((state.epoch or 0) * self.per_epoch)
        self.looks.append(Look(step, seen, self._study, rehearsal, score))
        print(
            f"  {seen:>6} ejercicios: estudio {self._study:.3f}, simulacro {rehearsal:.3f}"
            + (f", nota {score:.0f}" if score is not None else "")
            + f"  ({self.minutes():.1f} min)",
            flush=True,
        )

    def _save_best(self, model) -> None:
        """Los post-its nuevos se escriben al lado y recién enteros reemplazan a los anteriores: si se
        corta en el medio, los anteriores siguen sanos."""
        fresh = self.folder / "mejor"
        fresh.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(fresh)
        for file in fresh.iterdir():
            file.replace(self.folder / file.name)
        fresh.rmdir()

    def _take_exam(self, model) -> float:
        was_training = model.training
        model.eval()
        try:
            return self.score(model)
        finally:
            model.train(was_training)
            if torch.cuda.is_available():
                torch.cuda.empty_cache()  # lo que usó para contestar vuelve a estar libre


def course_arguments(
    config: TrainConfig, folder: Path, steps: int, gpu: bool, resuming: bool = False
) -> SFTConfig:
    """Las perillas del curso, dichas en el idioma de TRL."""
    return SFTConfig(
        output_dir=str(folder),
        max_steps=steps,
        per_device_train_batch_size=config.batch_size,
        per_device_eval_batch_size=2
        * config.batch_size,  # para mirar no hay que corregir: entra más
        gradient_accumulation_steps=config.accumulate,
        # Arranca despacio (el 5 % del camino) y al final baja suave, como quien estaciona.
        learning_rate=config.lr,
        lr_scheduler_type="cosine",
        warmup_steps=0.05,
        # Números de 16 bits, el doble de rápido. GradScaler (la lupa del Proyecto 4) lo pone el
        # Trainer. bf16 va dicho a propósito: TRL lo prende solo, y la RTX 2060 no lo tiene.
        fp16=gpu,
        bf16=False,
        use_cpu=not gpu,
        # No guarda todas las cuentas intermedias, las rehace al corregir: más lento, pero entra.
        activation_checkpointing=True,
        max_length=None,  # los largos ya se sacaron, enteros
        pad_to_multiple_of=8,  # TRL rellena hasta 128: acá sería trabajo tirado
        eval_strategy="no",  # las paradas las pide Watcher
        eval_on_start=not resuming,  # si sigue de una partida, esa mirada ya está
        logging_steps=1,
        logging_nan_inf_filter=False,  # de fábrica esconde los nan, que son justo el síntoma
        # Esto guarda la partida, para seguir. El mejor momento, que es el resultado, lo guarda Watcher.
        save_strategy="steps" if config.save_every else "no",
        save_steps=config.save_every or 1,
        save_total_limit=GAMES_KEPT,
        report_to="none",
        disable_tqdm=True,
        seed=config.seed,  # los post-its arrancan al azar y el orden se sortea: siempre igual
    )


def train(
    model,
    tokenizer,
    study: Sequence[dict],
    rehearsal: Sequence[dict],
    config: TrainConfig,
    folder: Path,
    score: Callable | None = None,
    revision: str | None = None,
    resume: bool = False,
) -> Course:
    """Da el curso y deja en `folder` los post-its del mejor momento según el simulacro.

    `study` y `rehearsal` son ejercicios ya en fichas. `score(model)` devuelve la nota corriendo las
    consultas; si está, se toma en cada parada, pero para elegir manda el error del simulacro, que es
    más parejo. `revision` queda anotada en los post-its: solo sirven sobre esa versión del modelo.
    Con `resume`, si en `folder` hay una partida guardada sigue desde ahí. El resultado es casi el mismo
    que sin cortes, no idéntico: en una prueba corta, el error del simulacro cambió menos de 0,001.
    """
    game = saved_game(folder) if resume else None
    gpu = model.device.type == "cuda"
    per_epoch = math.ceil(math.ceil(len(study) / config.batch_size) / config.accumulate)
    watcher = Watcher(folder, config, len(study), score, game)
    if gpu:
        torch.cuda.set_per_process_memory_fraction(MEMORY_SHARE)
        torch.cuda.reset_peak_memory_stats()
    trainer = SFTTrainer(
        model=model,
        args=course_arguments(config, folder, per_epoch * config.epochs, gpu, game is not None),
        train_dataset=Dataset.from_list(list(study)),
        # Las dos medidas se toman igual y sobre la misma cantidad. Si la de lo estudiado baja y la
        # otra sube, está memorizando.
        eval_dataset={
            "study": Dataset.from_list(list(study[: len(rehearsal)])),
            "rehearsal": Dataset.from_list(list(rehearsal)),
        },
        processing_class=tokenizer,
        peft_config=LoraConfig(
            task_type="CAUSAL_LM",
            r=config.rank,
            # La fuerza con que se leen. Fija en el doble: así `rank` cambia el tamaño y nada más.
            lora_alpha=2 * config.rank,
            target_modules="all-linear",  # un post-it en cada capa
            revision=revision,
        ),
        callbacks=[watcher],
    )
    trainer.remove_callback(PrinterCallback)  # un renglón por corrección tapa lo que importa
    try:
        trainer.train(resume_from_checkpoint=str(game) if game else None)
    except torch.OutOfMemoryError:
        raise CourseError(
            "no entra en la placa. Bajá batch_size a la mitad y subí accumulate al doble (corrige "
            "igual, en más viajes), o bajá max_tokens. Si se cortó al tomarle la nota, bajá "
            "batch_tokens o poné score_sample=0"
        ) from None
    return Course(
        looks=watcher.looks,
        best_step=watcher.best_step,
        minutes=round(watcher.minutes(), 1),
        peak_gb=round(watcher.peak_gb(), 2) if gpu else 0.0,
    )
