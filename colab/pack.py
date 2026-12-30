"""Arma lo que se sube a Google Colab para darle el curso al modelo grande.

    python colab/pack.py

Deja dos archivos en `runs/p05/colab/`: el cuaderno (`train_8b.ipynb`) y el paquete
(`text-to-sql-qlora-HUELLA.zip`), con el código, los exámenes y los ejercicios. Va en un .zip porque el
repo era privado cuando se dio el curso y porque lleva los ejercicios ya elegidos. La huella cambia con el contenido, y el cuaderno pide esa:
así nunca corre con un paquete viejo que haya quedado en Drive. No usa la GPU.
"""

import hashlib
import zipfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA = Path("data/p05")
OUT = Path("runs/p05/colab")
PACKAGE = "text-to-sql-qlora.zip"
NOTEBOOK = "train_8b.ipynb"
CODE = ("*.py", "*.toml", "*.txt", "text2sql/*.py", "exams/*", "tests/*.py", "colab/*.*")
PILES = ("study.jsonl", "rehearsal.jsonl")
# La página se queda en casa: allá no hay a quién mostrársela, ni están las librerías que usa.
PAGE = {
    "serve.py",
    "record_exam.py",
    "build_page.py",
    "pack_adapter.py",
    "requirements-ci.txt",
    "tests/test_p05_app.py",
    "tests/test_p05_serve.py",
    "tests/test_p05_recorded.py",
    "tests/test_p05_page.py",
    "tests/test_p05_screen.py",
    "tests/test_p05_hub.py",
}


def main() -> None:
    missing = [DATA / pile for pile in PILES if not (DATA / pile).exists()]
    if missing:
        raise SystemExit(f"Falta {missing[0]}: primero corré get_data.py")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.zip"):
        old.unlink()
    files = {
        path.relative_to(PROJECT).as_posix(): path.read_bytes()
        for pattern in CODE
        for path in sorted(PROJECT.glob(pattern))
        if path.relative_to(PROJECT).as_posix() not in PAGE
    }
    files |= {(DATA / pile).as_posix(): (DATA / pile).read_bytes() for pile in PILES}
    mark = hashlib.sha256()
    for name, content in files.items():
        mark.update(name.encode() + content)
    package = OUT / PACKAGE.replace(".zip", f"-{mark.hexdigest()[:6]}.zip")
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as box:
        for name, content in files.items():
            box.writestr(name, content)
    notebook = (PROJECT / "colab" / NOTEBOOK).read_text(encoding="utf-8")
    (OUT / NOTEBOOK).write_text(
        notebook.replace(PACKAGE, package.name), encoding="utf-8", newline="\n"
    )
    print(f"Listo: {OUT / NOTEBOOK} y {package} ({package.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
