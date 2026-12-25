"""Junta lo que se sube a Hugging Face: los post-its del modelo chico, con su ficha.

    python pack_adapter.py

Deja en `build/hub/` tres archivos: los post-its (`adapter_model.safetensors`, un formato que solo guarda
números), su configuración y la ficha, que se escribe en `hub/README.md`. No sube nada. Para subirlo:

    hf upload Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora build/hub . --private

La ficha dice qué notas sacó y con qué versión de Qwen: por eso acá se controla que los post-its sean de
esa misma versión. No usa la GPU ni carga el modelo.
"""

import argparse
import json
import shutil
from collections.abc import Sequence
from pathlib import Path

from text2sql.config import ModelConfig

PROJECT = Path(__file__).resolve().parent
CARD = PROJECT / "hub" / "README.md"
NOTES = Path("checkpoints/p05/quince-mil")  # los del curso de 15.000 ejercicios
FILES = ("adapter_config.json", "adapter_model.safetensors")
UNFINISHED = "OUTPUT_HERE"  # en la ficha, lo que falta completar con una salida de verdad
REPO = "Lucas-Arce6/qwen3-1.7b-text-to-sql-qlora"


def pack(adapter: Path, out: Path) -> None:
    """Deja todo en `out`, que tiene que estar vacía o no existir: nunca pisa otras cosas."""
    for name in FILES:
        if not (adapter / name).is_file():
            raise ValueError(f"falta {adapter / name}: primero corré train_lora.py")
    config = json.loads((adapter / FILES[0]).read_text(encoding="utf-8"))
    base = ModelConfig()
    for key, expected in (("base_model_name_or_path", base.name), ("revision", base.revision)):
        if config.get(key) != expected:
            raise ValueError(
                f"esos post-its son de {config.get(key)}, y la ficha habla de {expected}"
            )
    if UNFINISHED in CARD.read_text(encoding="utf-8"):
        raise ValueError(f"la ficha ({CARD.name}) está a medio escribir: dice {UNFINISHED}")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"{out} ya tiene cosas: borrala o elegí otra con --out")
    out.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(adapter / name, out / name)
    shutil.copyfile(CARD, out / "README.md")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--adapter", type=Path, default=NOTES, help="la carpeta de los post-its")
    parser.add_argument("--out", type=Path, default=Path("build/hub"), help="dónde dejarlo")
    args = parser.parse_args(argv)
    try:
        pack(args.adapter, args.out)
    except (OSError, ValueError) as error:
        raise SystemExit(f"No pude armarlo: {error}") from None
    print(f"Listo para subir a {REPO}: {args.out}")


if __name__ == "__main__":
    main()
