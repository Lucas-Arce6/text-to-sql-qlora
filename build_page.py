"""Arma la versión fija de la página, para GitHub Pages.

    python build_page.py --site https://lucas-arce6.github.io/text-to-sql-qlora/

Es la misma página de `serve.py` sin el modelo atrás, que necesita una placa de video: las respuestas
son las grabadas del examen, y lo dice. A cambio lleva un video corto del modelo contestando en vivo,
y las etiquetas con las que LinkedIn arma la vista previa cuando alguien comparte el link.

No instala ni calcula nada: copia archivos. La publica `.github/workflows/page.yml`.
"""

import argparse
import html
import re
import shutil
from collections.abc import Sequence
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
STATIC = PROJECT / "text2sql" / "app" / "static"
MEDIA = PROJECT / "docs" / "media"
PREVIEW, VIDEO = MEDIA / "preview.png", MEDIA / "live.mp4"
NO_VIDEO = '<meta name="video" content="">'
# La barra de arriba: la publica el portfolio (Lucas-Arce6.github.io) en el mismo dominio que esta
# página. Si el archivo no está, la página anda igual, con sus propios links.
FRAME = '<script src="/frame.js" data-project="text-to-sql-qlora"></script>'


def share_tags(page: str, site: str) -> list[str]:
    """Lo que se ve al compartir el link. El título y la descripción son los de la página."""
    content = {
        "og:type": "website",
        "og:url": site,
        "og:title": re.search(r"<title>(.+)</title>", page)[1],
        "og:description": re.search(r'<meta name="description" content="([^"]+)">', page)[1],
        "og:image": f"{site}{PREVIEW.name}",
    }
    tags = [f'<meta property="{name}" content="{value}">' for name, value in content.items()]
    return [*tags, '<meta name="twitter:card" content="summary_large_image">']


def build_page(site: str, out: Path) -> None:
    """Deja la página en `out`, que tiene que estar vacía o no existir: nunca pisa otras cosas."""
    if not re.fullmatch(r"https://[^\s\"<>]+", site):
        raise ValueError(f"la dirección tiene que empezar con https:// ({site})")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"{out} ya tiene cosas: borrala o elegí otra con --out")
    for extra in (PREVIEW, VIDEO):
        if not extra.is_file():
            raise ValueError(f"falta {extra}")
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    if page.count(NO_VIDEO) != 1:
        raise ValueError(f"no encuentro {NO_VIDEO} en index.html")
    site = html.escape(site.rstrip("/") + "/")
    tags = [NO_VIDEO.replace('content=""', f'content="{VIDEO.name}"'), *share_tags(page, site)]
    shutil.copytree(STATIC, out, dirs_exist_ok=True)
    for extra in (PREVIEW, VIDEO):
        shutil.copyfile(extra, out / extra.name)
    page = page.replace(NO_VIDEO, "\n  ".join(tags))
    page = page.replace("<body>", f"<body>\n  {FRAME}", 1)
    (out / "index.html").write_text(page, encoding="utf-8", newline="\n")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--site", required=True, help="la dirección donde va a quedar publicada")
    parser.add_argument("--out", type=Path, default=Path("build/page"), help="dónde dejarla")
    args = parser.parse_args(argv)
    try:
        build_page(args.site, args.out)
    except (OSError, ValueError) as error:
        raise SystemExit(f"No pude armar la página: {error}") from None
    print(f"La página quedó en {args.out}")


if __name__ == "__main__":
    main()
