"""Todas las perillas en un solo lugar.

Cada programa arranca con las de fábrica y se le tocan desde la línea de comandos:

    python ask.py --set shots=3 sample_rows=0

Hay una caja por tema: `PromptConfig` (qué ve el modelo antes de contestar), `ModelConfig` (cuál es y
cómo contesta), `TrainConfig` (cómo es el curso) y `AppConfig` (los topes de la página).
`with_settings` pone cada `campo=valor` en la caja que tiene esa perilla.
"""

from argparse import ArgumentParser
from collections.abc import Iterable
from dataclasses import dataclass, fields, replace

SHOTS = 3  # cuántos casos resueltos hay en exams/shots.jsonl
_YES_NO = {"true": True, "si": True, "sí": True, "false": False, "no": False}


def _require(ok: bool, name: str, rule: str, config) -> None:
    if not ok:
        raise ValueError(f'"{name}" tiene que ser {rule}, y vale {getattr(config, name)!r}')


@dataclass(frozen=True)
class PromptConfig:
    """Qué ve el modelo antes de contestar."""

    sample_rows: int = 3  # cuántas filas de cada tabla se le muestran
    shots: int = 0  # cuántos casos resueltos ve antes de la pregunta

    def __post_init__(self) -> None:
        _require(self.sample_rows >= 0, "sample_rows", "0 o más", self)
        _require(0 <= self.shots <= SHOTS, "shots", f"de 0 a {SHOTS}", self)


@dataclass(frozen=True)
class ModelConfig:
    """Cuál es el modelo, cómo se carga y cómo contesta."""

    name: str = "Qwen/Qwen3-1.7B"
    # La versión exacta: el mismo nombre puede cambiar de contenido, esta clave no.
    revision: str = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
    adapter: str = ""  # la carpeta con los post-its de un curso. Vacío: el modelo tal como viene
    four_bit: bool = True  # cada número en 4 bits: como una foto en baja calidad que se entiende
    # Cuántas fichas se procesan a la vez. Con 14.000 usa unos 4 GB de la placa; con 24.000 ya no
    # entra y Windows pasa lo que sobra a la memoria común: anda, pero mucho más lento.
    batch_tokens: int = 14_000
    max_new_tokens: int = 256  # el largo máximo de una respuesta
    thinking: bool = False  # el modo "pensar en voz alta" de Qwen3

    def __post_init__(self) -> None:
        _require(self.batch_tokens >= 1, "batch_tokens", "1 o más", self)
        _require(self.max_new_tokens >= 1, "max_new_tokens", "1 o más", self)


@dataclass(frozen=True)
class TrainConfig:
    """Cómo es el curso."""

    examples: int = 5000  # cuántos ejercicios del estudio hace
    epochs: int = 1  # cuántas veces pasa por los mismos ejercicios
    rank: int = 16  # el tamaño de los post-its: cuánto puede anotar en cada capa
    lr: float = 2e-4  # el tamaño de cada corrección
    batch_size: int = 4  # cuántos entran juntos en la placa. Si no hay lugar, es lo que se baja
    accumulate: int = 4  # cuántas tandas junta antes de corregir: 4 de a 4 corrigen como una de 16
    max_tokens: int = 512  # un ejercicio más largo que esto no se usa
    looks: int = 5  # cuántas veces para a mirar cómo le va en el simulacro
    score_sample: int = 200  # en cada parada, cuántas preguntas contesta de verdad (0: ninguna)
    # Cada cuántas correcciones guarda la partida, para seguir desde ahí si se corta (0: nunca). En la
    # compu no hace falta; en Colab, que puede cortar la sesión, sí.
    save_every: int = 0
    seed: int = 0

    def __post_init__(self) -> None:
        for name in ("examples", "epochs", "rank", "batch_size", "accumulate", "max_tokens"):
            _require(getattr(self, name) >= 1, name, "1 o más", self)
        _require(self.lr > 0, "lr", "más de 0", self)
        _require(self.looks >= 1, "looks", "1 o más", self)
        _require(self.score_sample >= 0, "score_sample", "0 o más", self)
        _require(self.save_every >= 0, "save_every", "0 o más", self)


@dataclass(frozen=True)
class AppConfig:
    """Los topes de la página."""

    max_question: int = 300  # cuántas letras puede tener una pregunta
    visitors: int = 4  # cuántos pedidos a la vez, con los que esperan. Al siguiente: "ocupado"
    shown_rows: int = 20  # cuántas filas del resultado viajan a la página (el total va siempre)

    def __post_init__(self) -> None:
        for name in ("max_question", "visitors", "shown_rows"):
            _require(getattr(self, name) >= 1, name, "1 o más", self)


def _read(name: str, raw: str, now):
    """El valor escrito en la terminal, con el tipo que tiene hoy esa perilla."""
    if isinstance(now, bool):
        if raw.lower() not in _YES_NO:
            raise ValueError(f'"{name}" se prende con true y se apaga con false, no con {raw!r}')
        return _YES_NO[raw.lower()]
    try:
        return type(now)(raw)
    except ValueError:
        kind = "un número entero" if isinstance(now, int) else "un número"
        raise ValueError(f'"{name}" tiene que ser {kind}, no {raw!r}') from None


def with_settings(pairs: Iterable[str], *configs) -> tuple:
    """Las mismas cajas, en el mismo orden, con cada `campo=valor` puesto en la suya."""
    homes = {f.name: i for i, config in enumerate(configs) for f in fields(config)}
    changes: list[dict] = [{} for _ in configs]
    for pair in pairs:
        name, equals, raw = (part.strip() for part in pair.partition("="))
        if not equals:
            raise ValueError(f'"{pair}": escribilo como campo=valor, por ejemplo shots=3')
        if name not in homes:
            raise ValueError(f'la perilla "{name}" no existe. Las que hay: {", ".join(homes)}')
        home = homes[name]
        changes[home][name] = _read(name, raw, getattr(configs[home], name))
    return tuple(replace(config, **new) for config, new in zip(configs, changes))


def add_settings(parser: ArgumentParser) -> None:
    """Le suma `--set` a un programa."""
    parser.add_argument(
        "--set",
        action="extend",
        nargs="+",
        default=[],
        metavar="campo=valor",
        help="tocar perillas, por ejemplo --set shots=3 sample_rows=0",
    )
