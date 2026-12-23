"""La curva de aprendizaje, para el README: cuánto le erra en lo que estudia y en lo que no.

Dos líneas por curso, medidas igual. Si bajan juntas, aprende. Si la del estudio sigue bajando y la
del simulacro sube, está memorizando los ejercicios. Los textos van en inglés porque los lee quien entre al repo.
"""

from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja en un archivo, sin abrir ventanas
import matplotlib.pyplot as plt

PAPER, INK, FAINT = "#fbf9f4", "#2b2a27", "#6f6b62"
STUDY, REHEARSAL = "#c2691c", "#2456a6"  # validados: se distinguen también con daltonismo


def training_curves(courses: Sequence[tuple[str, dict]], path: Path) -> None:
    """Un panel por curso, con la misma escala: `courses` son pares (título, historia guardada)."""
    figure, panels = plt.subplots(
        1, len(courses), figsize=(4.6 * len(courses), 3.7), sharey=True, squeeze=False
    )
    figure.set_facecolor(PAPER)
    for panel, (title, record) in zip(panels[0], courses):
        looks = record["course"]["looks"]
        lines = (
            ("Questions it studies", STUDY, "study"),
            ("Questions it never sees", REHEARSAL, "rehearsal"),
        )
        for name, color, field in lines:
            points = [(look["seen"], look[field]) for look in looks]
            x, y = zip(*points)
            panel.plot(
                x, y, color=color, linewidth=2, marker="o", markersize=5, label=name, clip_on=False
            )
            # Las dos líneas pueden terminar casi juntas: un número va apenas arriba y el otro abajo.
            higher = looks[-1][field] == max(looks[-1]["study"], looks[-1]["rehearsal"])
            panel.annotate(
                f"{y[-1]:.2f}",
                points[-1],
                xytext=(8, 5 if higher else -5),
                textcoords="offset points",
                va="center",
                color=INK,
                fontsize=9,
            )
        panel.set_title(title, loc="left", color=INK, fontsize=11, pad=10)
        panel.set_xlabel("Exercises done", color=FAINT, fontsize=9)
        panel.set_facecolor(PAPER)
        panel.set_xlim(left=0)
        panel.margins(x=0.08)
        panel.xaxis.set_major_locator(plt.MaxNLocator(5, steps=[1, 2, 5, 10], integer=True))
        panel.xaxis.set_major_formatter(plt.FuncFormatter(lambda n, _: f"{n:,.0f}"))
        panel.grid(axis="y", color="#e4dfd3", linewidth=0.8)
        panel.set_axisbelow(True)
        panel.tick_params(colors=FAINT, labelsize=9, length=0)
        for side in panel.spines.values():
            side.set_visible(False)
    first = panels[0][0]
    first.set_ylim(bottom=0)
    first.set_ylabel("Error (lower is better)", color=FAINT, fontsize=9)
    first.legend(frameon=False, fontsize=9, labelcolor=INK, loc="best")
    figure.tight_layout(w_pad=2.5)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=170, facecolor=PAPER)
    plt.close(figure)
