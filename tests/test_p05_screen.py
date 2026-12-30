"""La página en un navegador de verdad: lo que solo se sabe midiéndola.

Un Chrome (o Edge) sin ventana abre una página en blanco, la sala de pruebas, que le va pidiendo
trabajos a este archivo: abrir la página en un marco del tamaño de un celular o de una compu, tocarla y
contestar con lo que midió. Es un control remoto con un solo botón: "hacé esto y contame". Sin librerías
nuevas: el navegador ya está en la compu y en las máquinas de GitHub. Donde no hay, estos tests se saltean.

El examen es el de verdad (exam.json). El modelo que contesta en vivo es de mentira: cada test dice qué
contesta.
"""

import json
import mimetypes
import os
import queue
import re
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "text2sql" / "app" / "static"
EXAM = json.loads((STATIC / "exam.json").read_text(encoding="utf-8"))
PARTS = ["common", "hard", "shop"]  # el orden en la hoja
QUESTIONS = {part["key"]: part["questions"] for part in EXAM["parts"]}
PROGRAMS = ["google-chrome", "google-chrome-stable", "chromium", "chrome", "msedge"]
FOLDERS = [
    os.environ.get(name, "") for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
]
WINDOWS = ["Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"]
MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Lo que corre en la sala de pruebas. `open` abre la página en un marco.
ROOM = r"""<!doctype html><meta charset="utf-8"><title>sala de pruebas</title><script>
const until = async (ask, what, ms = 15000) => {
  for (const end = performance.now() + ms; performance.now() < end; ) {
    const answer = ask();
    if (answer) return answer;
    await new Promise((done) => setTimeout(done, 15));
  }
  throw new Error(`esperaba ${what}`);
};
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
// `calm`: como quien pidió menos movimiento; la regla no pasa sola, va derecho al final.
// `answer(question, notes)`: un modelo prendido que contesta eso. `lost`: el examen no llega.
const open = async ({ width = 1440, height = 900, lang = "es", framed = false, calm = true, answer = null, lost = false } = {}) => {
  document.querySelector("iframe")?.remove();
  localStorage.clear(); // como alguien que entra por primera vez
  window.prepare = (page) => {
    if (framed) {
      page.document.documentElement.dataset.framed = "";
      page.document.head.insertAdjacentHTML("beforeend", "<style>:root { --frame-bar: 60px } body { padding-top: 60px }</style>"); // la barra
    }
    const media = page.matchMedia.bind(page), go = page.fetch.bind(page);
    page.matchMedia = (query) => (query.includes("reduced-motion") ? { matches: calm } : media(query));
    page.fetch = async (path, options) => {
      const reply = (body, status = 200) => new page.Response(JSON.stringify(body), { status });
      if (path === "exam.json" && lost) throw new Error("sin internet");
      if (path === "exam.json") return go(path);
      if (path === "api/live") return answer ? reply({ model: "Qwen3-1.7B", notes: "quince-mil", as_in_exam: true, max_question: 300 }) : reply({}, 404);
      const { question, notes } = JSON.parse(options.body);
      const said = await answer(question, notes);
      return typeof said === "number" ? reply({}, said) : reply(said);
    };
  };
  const box = Object.assign(document.createElement("iframe"), { width, height, src: `/app/index.html?lang=${lang}` });
  box.style.border = 0;
  document.body.append(box);
  await new Promise((done) => (box.onload = done));
  const page = box.contentWindow;
  const $ = (one) => page.document.querySelector(one);
  const $$ = (many) => [...page.document.querySelectorAll(many)];
  await until(() => (lost ? $("#said").textContent : "ready" in page.document.documentElement.dataset), "el examen");
  // Los dedos de mentira no se pueden "capturar": sin esto, el navegador protesta.
  $("#ruler").setPointerCapture = () => {};
  await page.document.fonts.ready;
  if (calm && !lost) await until(() => $("#ruler").getAttribute("aria-valuenow") === "10", "la regla abajo");
  const press = (one, key) => one.dispatchEvent(new page.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  const finger = (kind, y) => $("#ruler").dispatchEvent(new page.PointerEvent(kind, { clientY: y, pointerId: 7, bubbles: true, cancelable: true }));
  const line = () => Number($("#ruler").getAttribute("aria-valuenow"));
  // Las marcas a la vista, en el orden de la hoja: "✓" o "✗", con "+" si está resaltada.
  const marks = () => $$(".cell").filter((one) => one.checkVisibility()).map((one) => {
    const [mark, ...more] = [...one.querySelectorAll(".mark")].filter((it) => it.checkVisibility());
    if (more.length) throw new Error("dos marcas en la misma pregunta");
    return (mark.classList.contains("ok") ? "✓" : "✗") + (page.getComputedStyle(one).backgroundColor === "rgba(0, 0, 0, 0)" ? "" : "+");
  });
  return { page, $, $$, press, finger, line, marks };
};
(async () => {
  for (;;) {
    const { code } = await (await fetch("/room/next")).json();
    let answer;
    try {
      answer = { value: await new (async () => {}).constructor("open", code)(open) };
    } catch (error) {
      answer = { error: String(error?.stack ?? error) };
    }
    await fetch("/room/answer", { method: "POST", body: JSON.stringify(answer) });
  }
})();
</script>"""


def find_browser() -> str | None:
    paths = [Path(folder) / one for folder in FOLDERS if folder for one in WINDOWS] + [Path(MAC)]
    found = [shutil.which(name) for name in PROGRAMS] + [str(p) for p in paths if p.is_file()]
    return next(filter(None, found), None)


@pytest.fixture(scope="module")
def ask(tmp_path_factory):
    """`ask(código)`: lo corre en la sala de pruebas y devuelve lo que contestó."""
    program = find_browser()
    if program is None:
        pytest.skip("no hay Chrome ni Edge para mirar la página")
    jobs: queue.Queue[str] = queue.Queue()
    answers: queue.Queue[dict] = queue.Queue()

    class Desk(BaseHTTPRequestHandler):
        def send(self, body: bytes, kind: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.partition("?")[0]
            file = STATIC / path.removeprefix("/app/")
            if path == "/room":
                self.send(ROOM.encode(), "text/html; charset=utf-8")
            elif path == "/room/next":
                self.send(json.dumps({"code": jobs.get()}).encode(), "application/json")
            elif path == "/app/index.html":
                # La página tal cual, más un aviso a la sala antes de que arranque app.js.
                hook = "<script>parent.prepare(window)</script></head>"
                html = file.read_text(encoding="utf-8").replace("</head>", hook)
                self.send(html.encode(), "text/html; charset=utf-8")
            elif path.startswith("/app/") and file.is_file():
                self.send(file.read_bytes(), mimetypes.guess_type(file)[0] or "font/woff2")
            else:
                self.send(b"", "text/plain", 404)

        def do_POST(self) -> None:
            answers.put(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send(b"", "text/plain")

        def log_message(self, *args) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Desk)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    chrome = subprocess.Popen(
        [
            program,
            "--headless=new",
            "--hide-scrollbars",  # como en un celular: no ocupan ancho
            "--window-size=1960,1100",
            "--no-first-run",
            "--disable-gpu",
            f"--user-data-dir={tmp_path_factory.mktemp('chrome')}",
            *(["--no-sandbox"] if os.name == "posix" else []),
            f"http://127.0.0.1:{server.server_port}/room",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    def run(code: str):
        jobs.put(code)
        try:
            answer = answers.get(timeout=60)
        except queue.Empty:
            pytest.fail("el navegador no contestó en un minuto")
        assert "error" not in answer, answer["error"]
        return answer.get("value")

    yield run
    chrome.terminate()
    try:
        chrome.wait(timeout=10)
    except subprocess.TimeoutExpired:
        chrome.kill()
    jobs.put("")  # el pedido que quedó esperando
    server.shutdown()


def graded(model: int, line: int, parts: list[str] = PARTS) -> list[str]:
    """Las marcas que tiene que haber con la regla debajo del renglón `line`, según el examen."""
    marks = []
    for part in parts:
        for i, question in enumerate(QUESTIONS[part]):
            answers = question["answers"][model]
            before, after = (answers[side]["kind"] == "right" for side in ("before", "after"))
            done = i // 10 < line
            changed = "+" if done and before != after else ""
            marks.append(("✓" if (after if done else before) else "✗") + changed)
    return marks


# --- La hoja y la regla ---------------------------------------------------------------------------
@pytest.mark.parametrize("model", [0, 1])
def test_each_side_of_the_ruler_is_what_the_exam_gave(ask, model):
    # Arriba de la regla, la hoja como quedó con el curso y lo que cambió, resaltado. Abajo, el antes.
    seen = ask(
        f"""
        const {{ $, $$, press, line, marks }} = await open({{}});
        $('[data-model="{model}"]').click();
        await until(() => line() === 10, "que pase la regla");
        const seen = {{ 10: marks() }};
        press($("#ruler"), "Home");
        seen[0] = marks();
        for (let i = 0; i < 4; i++) press($("#ruler"), "ArrowDown");
        seen[4] = marks();
        const scores = $$(".part").map((one) => [...one.querySelectorAll(".score b")].map((it) => it.textContent));
        return {{ seen, scores, changed: $$(".part footer p:last-child").map((one) => one.textContent), chips: $$(".filters b").map((one) => one.textContent) }};
        """
    )
    for line in (0, 4, 10):
        assert seen["seen"][str(line)] == graded(model, line), line
    marks = EXAM["models"][model]["scores"]
    assert seen["scores"] == [
        [str(marks[side][part][0]) for side in ("before", "after")] for part in PARTS
    ]
    ends = [graded(model, 10, [part]) for part in PARTS]
    counts = [(end.count("✓+"), end.count("✗+")) for end in ends]
    assert seen["changed"] == [f"Arregló {fixed}, rompió {broken}" for fixed, broken in counts]
    every = graded(model, 10)
    assert seen["chips"] == [str(every.count(kind)) for kind in ("✓+", "✗+", "✓", "✗")]


def test_the_ruler_goes_down_by_itself_once(ask):
    seen = ask(
        """
        const { $, line } = await open({ calm: false });
        const says = () => $("#rulerSays").textContent;
        const steps = [line()], texts = [says()];
        await until(() => { if (line() !== steps.at(-1)) { steps.push(line()); texts.push(says()); } return line() === 10; }, "que baje");
        await pause(400);
        return { steps, texts: [...new Set(texts)], after: line(), voice: $("#ruler").getAttribute("aria-valuetext") };
        """
    )
    assert seen["steps"] == list(range(11)) and seen["after"] == 10
    assert seen["texts"] == [
        "Antes del curso. Bajá la regla",
        "Arriba, después del curso. Abajo, antes",
        "Después del curso. Subila para comparar",
    ]
    assert seen["voice"] == "Después del curso"


def test_the_ruler_moves_with_a_finger_a_tap_and_the_keyboard(ask):
    seen = ask(
        """
        const { $, press, finger, line } = await open({});
        const row = $(".row").offsetHeight, at = () => $("#ruler").getBoundingClientRect().top + 10;
        const drag = (...ways) => { const y = at(); finger("pointerdown", y); for (const way of ways) finger("pointermove", y + way * row); finger("pointerup", y); return line(); };
        const seen = { drag: [drag(-1, -3.2), drag(-20), drag(2.4), drag(50)] };
        finger("pointermove", 0); // sin agarrarla, pasar por arriba no la mueve
        seen.loose = line();
        finger("pointerdown", at()); finger("pointerup", at());
        seen.tap = line();
        press($("#ruler"), "Enter");
        seen.enter = line();
        seen.keys = ["ArrowUp", "ArrowLeft", "ArrowDown", "Home", "ArrowUp", "End", "ArrowDown", "a"].map((key) => (press($("#ruler"), key), line()));
        return { ...seen, touch: getComputedStyle($("#ruler")).touchAction, sheet: getComputedStyle($(".rows")).touchAction };
        """
    )
    assert seen["drag"] == [7, 0, 2, 10] and seen["loose"] == 10
    assert seen["tap"] == 0 and seen["enter"] == 10
    assert seen["keys"] == [9, 8, 9, 0, 0, 10, 10, 10]
    # Con el dedo en la regla la página no se mueve; en la hoja, sí.
    assert (seen["touch"], seen["sheet"]) == ("none", "auto")


def test_grabbing_the_ruler_stops_it(ask):
    seen = ask(
        """
        const { $, press, finger, line } = await open({ calm: false });
        await until(() => line() === 2, "que empiece a bajar");
        finger("pointerdown", 300); finger("pointermove", 200); finger("pointerup", 200);
        const held = line();
        await pause(600);
        return [held, line()];
        """
    )
    assert seen == [0, 0]


@pytest.mark.parametrize("width", [390, 1100, 1440])
def test_the_ruler_never_covers_a_mark(ask, width):
    # Entra entre dos renglones: los de abajo le hacen lugar.
    seen = ask(
        f"""
        const {{ page, $, $$, press }} = await open({{ width: {width} }});
        page.document.head.insertAdjacentHTML("beforeend", "<style>* {{ transition: none !important }}</style>");
        const rows = () => $$(".part:not([hidden]) .row").map((one) => one.getBoundingClientRect());
        const seen = [];
        for (const part of {width} < 940 ? ["common", "hard", "shop"] : ["common"]) {{
        $(`[data-part=${{part}}]`).click();
        press($("#ruler"), "Home");
        for (let line = 0; line <= 10; line++, press($("#ruler"), "ArrowDown")) {{
          const ruler = $("#ruler").getBoundingClientRect();
          const over = rows().filter((one) => Math.min(one.bottom, ruler.bottom) - Math.max(one.top, ruler.top) > 1.6).length;
          const above = rows().filter((one) => one.top < ruler.top).length;
          const [first, last] = [rows()[0], rows().at(-1)];
          seen.push({{ over, above, wide: ruler.left < first.left && ruler.right > last.right, inside: ruler.right <= {width} }});
        }} }}
        return {{ seen, grids: $$(".part:not([hidden])").length }};
        """
    )
    assert seen["grids"] == (1 if width < 940 else 3)
    assert len(seen["seen"]) == (33 if width < 940 else 11)
    for i, one in enumerate(seen["seen"]):
        above = i % 11 * seen["grids"]
        assert one == {"over": 0, "above": above, "wide": True, "inside": True}


# --- Las preguntas ---------------------------------------------------------------------------------
def test_picking_a_question_opens_it_in_sight(ask):
    seen = ask(
        """
        const seen = [];
        for (const [width, height] of [[1440, 900], [390, 844]]) {
          const { page, $, $$ } = await open({ width, height, framed: true });
          if (width < 940) $("[data-part=shop]").click();
          $$('[data-open="shop-003"]')[0].click();
          const book = $("#book").getBoundingClientRect();
          seen.push({ title: $("#asked").textContent, where: $("#book header span").textContent, focus: page.document.activeElement.id,
            marks: $$("#book .page > .mark").map((one) => one.ariaLabel), notes: $$("#book .pen").map((one) => one.textContent), circled: $("#book .under, #book .ring").textContent,
            here: $$(".cell[aria-current]").map((one) => one.dataset.open), top: book.top, bottom: book.bottom, height, moved: page.scrollY });
        }
        return seen;
        """
    )
    for one in seen:
        assert one["title"] == "What are the names of the customers from Argentina?"
        assert one["where"] == "El café, pregunta 3 de 100"
        assert one["focus"] == "asked" and one["here"] == ["shop-003"]
        assert one["marks"] == ["Bien", "Mal"]
        assert one["notes"] == ["Bien", "43 filas, y la respuesta tiene 4"]
        assert one["circled"] == "INNER JOIN orders ON customers.id = orders.customer_id"
        assert one["top"] >= 60 and one["moved"] > 0
    assert seen[0]["bottom"] <= seen[0]["height"]  # en una compu entra entero


def test_highlighting_dims_the_rest_and_rules_the_next_one(ask):
    seen = ask(
        """
        const { page, $, $$, press } = await open({});
        const bright = () => $$(".cell").filter((one) => Number(getComputedStyle(one).opacity) === 1 || one.hasAttribute("aria-current")).length;
        const next = () => { $("#book nav button:last-child").click(); return $(".cell[aria-current]").dataset.open; };
        const seen = { all: bright() };
        $('[data-filter="rw"]').click();
        Object.assign(seen, { broken: bright(), pressed: $$('.filters [aria-pressed="true"]').length, first: $(".cell[aria-current]").dataset.open, around: Array.from({ length: 21 }, next) });
        const back = $("#book nav button:first-child");
        back.focus(); back.click();
        Object.assign(seen, { back: $(".cell[aria-current]").dataset.open, held: page.document.activeElement.textContent });
        const dim = $$(".cell.dim:not([aria-current])")[0];
        dim.focus({ focusVisible: true });
        seen.lit = getComputedStyle(dim).opacity;
        $('[data-filter="rw"]').click();
        seen.off = [bright(), $$('.filters [aria-pressed="true"]').length];
        return seen;
        """
    )
    marks = graded(0, 10)
    ids = [question["id"] for part in PARTS for question in QUESTIONS[part]]
    broken = [id for id, mark in zip(ids, marks, strict=True) if mark == "✗+"]
    assert seen["all"] == 300 and seen["broken"] == len(broken) == 21 and seen["pressed"] == 1
    # "Siguiente" da la vuelta por las que rompió, en el orden de la hoja.
    assert seen["first"] == broken[0] and seen["around"] == [*broken[1:], broken[0]]
    assert seen["back"] == broken[-1] and seen["off"] == [300, 0]
    # El teclado no pierde el botón que apretó, y al caminar por la hoja se ve dónde está.
    assert seen["held"] == "Anterior" and seen["lit"] == "1"


def test_highlighting_keeps_the_open_question_when_it_can(ask):
    # La abierta (la 53 del café) es de las que arregló: sigue abierta, y "siguiente" ya es la próxima arreglada.
    # Al apagar el resaltado, "siguiente" vuelve a ser la de al lado.
    seen = ask(
        """
        const { $ } = await open({});
        const here = () => $(".cell[aria-current]").dataset.open, next = () => $("#book nav button:last-child").dataset.open;
        const seen = [here(), next()];
        $('[data-filter="wr"]').click();
        seen.push(here(), next());
        $("#book nav button:last-child").click();
        seen.push(here(), $('[data-filter="wr"]').ariaPressed);
        $('[data-filter="wr"]').click();
        return [...seen, here(), next()];
        """
    )
    assert seen[:2] == ["shop-053", "shop-054"]
    fixed = [i for i, mark in enumerate(graded(0, 10, ["shop"]), 1) if mark == "✓+"]
    after = next(f"shop-{i:03}" for i in fixed if i > 53)
    assert seen[2:6] == ["shop-053", after, after, "true"]
    assert seen[6:] == [after, f"shop-{int(after[-3:]) + 1:03}"]


def test_the_marks_are_drawn_only_when_the_ruler_passes(ask):
    seen = ask(
        """
        const { page, $, $$, press, line } = await open({ calm: false });
        await until(() => line() === 10, "que baje");
        const drawing = () => $$("#exam .mark path").filter((one) => one.getAnimations().length).length;
        const seen = [drawing() > 0];
        await until(() => !drawing(), "que termine de dibujar");
        $$('[data-open="shop-003"]')[0].click();
        seen.push(drawing());
        $('[data-filter="rw"]').click();
        seen.push(drawing());
        press($("#ruler"), "ArrowUp"); press($("#ruler"), "ArrowDown");
        return [...seen, drawing() > 0];
        """
    )
    assert seen == [True, 0, 0, True]


def test_turning_the_tablet_keeps_what_was_open(ask):
    # De tres cuadros a uno: la solapa es la de la pregunta abierta. Lo que se preguntó en vivo no se pierde.
    seen = ask(
        """
        const { page, $, $$ } = await open({ width: 1180, answer: () => ({ sql: "SELECT 1", seconds: 1, kind: null, strict: null, columns: ["1"], rows: [[1]], total: 1 }) });
        const box = document.querySelector("iframe");
        const turn = async (width) => { box.width = width; await until(() => $$(".part").filter((one) => one.checkVisibility()).length === (width < 940 ? 1 : 3), "que gire"); };
        const look = () => [$("#asked").textContent, $('#tabs [aria-pressed="true"]').dataset.part, $$("#book pre").length];
        $$('[data-open="hard-001"], #part-hard .cell')[0].click();
        const title = $("#asked").textContent;
        await turn(820);
        const seen = [look()];
        await turn(1180);
        $("#question").value = "How many?";
        $("#go").click();
        await until(() => !$("#go").disabled, "que conteste");
        await turn(820);
        return { title, seen: [...seen, look()] };
        """
    )
    assert seen["seen"] == [[seen["title"], "hard", 2], ["How many?", "hard", 2]]


def test_on_a_phone_each_part_has_its_tab(ask):
    seen = ask(
        """
        const { $, $$, line, marks } = await open({ width: 390, height: 844 });
        const look = () => ({ tab: $('#tabs [aria-pressed="true"]').textContent, marks: marks(), chips: $$(".filters b").map((one) => one.textContent),
          title: $("#asked").textContent, doors: $$('.part:not([hidden]) .cell[tabindex="0"]').length });
        const seen = [look()];
        $("[data-part=shop]").click();
        await until(() => line() === 10, "que pase la regla");
        seen.push(look());
        return seen;
        """
    )
    first, second = seen
    assert (first["tab"], second["tab"]) == ("Comunes", "El café")
    assert first["marks"] == graded(0, 10, ["common"]) and second["marks"] == graded(
        0, 10, ["shop"]
    )
    assert first["chips"] == ["16", "2", "78", "4"] and second["chips"] == ["26", "16", "36", "22"]
    # Cambiar de solapa no cambia la pregunta abierta, y con Tab siempre se entra a la hoja.
    assert first["title"] == second["title"] and first["doors"] == second["doors"] == 1


def test_the_arrows_walk_the_whole_sheet(ask):
    seen = ask(
        """
        const { page, $, press } = await open({});
        const cell = (part, n) => $(`#part-${part} .row:nth-child(${Math.ceil(n / 10)}) .cell:nth-child(${(n - 1) % 10 + 1})`);
        const at = () => { const one = page.document.activeElement; return `${one.closest(".part").id.slice(5)} ${one.querySelector("span").textContent}`; };
        cell("common", 10).focus();
        return ["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp", "ArrowUp"].map((key) => (press(page.document.activeElement, key), at()));
        """
    )
    assert seen == ["hard 1", "hard 11", "common 20", "common 10", "common 10"]


def test_the_why_opens_its_question_with_the_small_model(ask):
    seen = ask(
        """
        const { $, $$ } = await open({});
        $('[data-model="1"]').click();
        const closed = $$("#answers details").map((one) => one.open);
        $$("#answers summary")[3].click();
        await pause(50);
        $("#answers [data-pick]").click();
        await pause(50);
        return { closed, open: $$("#answers details").map((one) => one.open), model: $('#models [aria-pressed="true"]').textContent, title: $("#asked").textContent };
        """
    )
    assert seen["closed"] == [True, False, False, False, False]
    assert seen["open"] == [True, False, False, True, False]
    assert seen["model"] == "Qwen3-1.7B" and "Argentina" in seen["title"]


# --- Con el modelo prendido ----------------------------------------------------------------------------
def test_live_it_answers_before_and_after(ask):
    seen = ask(
        """
        const heard = [];
        const answer = (question, notes) => { heard.push([question, notes]); return { sql: notes ? "SELECT '<b>hola</b>'" : "SELECT town", seconds: 1.2, kind: null, strict: null,
          ...(notes ? { columns: ["<i>x</i>"], rows: [["<img src=x onerror=alert(1)>"]], total: 1 } : { error: { reason: "sqlite", message: "no such column: town" } }) }; };
        const { page, $, $$ } = await open({ answer });
        const form = $("#ask").checkVisibility();
        $("#question").value = "Is <u>this</u> safe?";
        $("#go").click();
        const during = [$("#go").disabled, $$("#book .writing").length];
        const focus = [page.document.activeElement.id];
        await until(() => !$("#go").disabled, "que conteste");
        focus.push(page.document.activeElement.id);
        const seen = { form, during, focus, heard: [...heard], title: $("#asked").textContent, pages: $$("#book pre").map((one) => one.textContent), cells: $$("#book td").map((one) => one.textContent),
          tags: $$("#book :is(b, i, u, img)").filter((one) => !one.closest(".tables")).length, circled: $("#book .ring").textContent, key: $("#book .key p").textContent, status: $("#status").textContent, here: $$(".cell[aria-current]").length };
        $("#book [data-back]").click();
        return { ...seen, back: $("#asked").textContent };
        """
    )
    assert seen["form"] is True and seen["during"] == [True, 1]
    assert seen["focus"] == [
        "asked",
        "asked",
    ]  # la hoja se vuelve a dibujar, y el teclado sigue ahí
    question = "Is <u>this</u> safe?"
    assert seen["heard"] == [[question, False], [question, True]] and seen["title"] == question
    # Lo que viene de afuera se ve escrito: ni una etiqueta se ejecuta.
    assert seen["pages"] == ["SELECT town", "SELECT '<b>hola</b>'"]
    assert "<img src=x onerror=alert(1)>" in seen["cells"] and seen["tags"] == 0
    assert seen["circled"] == "town" and "62 de cada 100" in seen["key"]
    assert seen["status"] == "Ya están las dos respuestas" and seen["here"] == 0
    assert seen["back"] == "Which country has the most customers? Give only its name."


@pytest.mark.parametrize(
    ("status", "said"),
    [(429, "Hay otros preguntando"), (503, "sin memoria"), (500, "perdió al modelo")],
)
def test_when_the_model_cannot_answer_the_page_says_why(ask, status, said):
    seen = ask(
        f"""
        const {{ $, $$ }} = await open({{ answer: () => {status} }});
        $("#fresh button").click();
        await until(() => !$("#go").disabled, "que avise");
        return $$("#book .page p").map((one) => one.textContent);
        """
    )
    assert said in seen[0] and seen[1] == "Esta vez no contestó."


# --- Las notas y la suerte -----------------------------------------------------------------------------
@pytest.mark.parametrize("model", [0, 1])
def test_each_stroke_covers_what_the_numbers_say(ask, model):
    seen = ask(
        f"""
        const {{ $, $$ }} = await open({{}});
        $('[data-model="{model}"]').click();
        return $$(".stroke").map((one) => {{
          const track = one.querySelector(".track").getBoundingClientRect(), part = (x) => (x - track.left) / track.width;
          const line = one.querySelector("i"), left = part(track.left + parseFloat(line.style.left) / 100 * track.width);
          return {{ ends: [left, left + parseFloat(line.style.width) / 100], dot: parseFloat(one.querySelector(".dot").style.left) / 100, note: one.querySelector(".pen").textContent, says: one.querySelector("p span").textContent }};
        }});
        """
    )
    margins = EXAM["models"][model]["margins"]
    expected = [
        margins[rival][exam] for rival in ("before", "shots") for exam in ("official", "shop")
    ]
    assert len(seen) == 4
    for one, (change, low, high) in zip(seen, expected, strict=True):
        ends = [(n + 20) / 45 for n in (low, high)]
        assert one["ends"] == pytest.approx(ends, abs=0.002) and 0 <= ends[0] < ends[1] <= 1
        assert one["dot"] == pytest.approx((change + 20) / 45, abs=0.002)
        assert one["note"] == ("puede ser suerte" if low <= 0 <= high else "no parece suerte")
    if model == 0:
        assert seen[0]["says"] == "+16, entre +10 y +22"
        assert seen[1]["says"] == "+10, entre −3 y +22"


# --- En cada pantalla ------------------------------------------------------------------------------------
SIZES = [
    (320, 640),
    (390, 844),
    (768, 1024),
    (939, 700),
    (940, 700),
    (1024, 768),
    (1366, 768),
    (1431, 800),
    (1440, 900),
    (1920, 1080),
]


@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_screen_fits(ask, lang):
    seen = ask(
        f"""
        const seen = [];
        for (const [width, height] of {json.dumps(SIZES)}) for (const framed of [true, false]) {{
          const {{ page, $, $$, press }} = await open({{ width, height, lang: "{lang}", framed, answer: () => 429 }});
          press($("#ruler"), "ArrowUp"); // con la regla a mitad de camino, que dice lo más largo
          $$("details").forEach((one) => (one.open = true));
          const root = page.document.documentElement;
          const box = (one) => one.getBoundingClientRect();
          const shown = $$("body *").filter((one) => one.checkVisibility() && !one.closest("svg"));
          const inside = (one) => one.closest(".scroll, pre") && !one.matches(".scroll, pre"); // esos se corren para el costado
          const out = shown.filter((one) => box(one).width && !inside(one) && (box(one).right > width + 0.5 || box(one).left < -0.5)).map((one) => one.className || one.tagName);
          const cut = shown.filter((one) => one.matches("button, a, h1, h2, h3, p, span, b, li, label") && !inside(one) && one.scrollWidth > one.clientWidth + 1 && one.clientWidth > 1 && page.getComputedStyle(one).display !== "inline").map((one) => one.textContent.trim().slice(0, 50));
          const small = shown.filter((one) => one.matches("button:not(.cell, .choice button)") && one.offsetHeight < 38).map((one) => one.textContent);
          // En cada casillero, el número y su marca, uno al lado del otro o uno arriba del otro.
          const mixed = $$(".part:not([hidden]) .cell").filter((one) => {{
            const range = page.document.createRange();
            range.selectNodeContents(one.querySelector("span"));
            const a = range.getBoundingClientRect(), b = box([...one.querySelectorAll(".mark")].find((it) => it.checkVisibility()));
            return Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 3.5;
          }}).length;
          const lines = $("h1").offsetHeight / parseFloat(page.getComputedStyle($("h1")).lineHeight);
          const cell = Math.min(...$$(".part:not([hidden]) .cell").map((one) => Math.min(one.offsetWidth, one.offsetHeight)));
          seen.push({{ at: [width, height, framed], extra: Math.max(0, root.scrollWidth - width), out, cut, small, mixed, cell: cell >= 24, title: lines < (width < 700 ? 3.5 : 2.5) }});
        }}
        return seen;
        """
    )
    assert len(seen) == 2 * len(SIZES)
    fine = {"extra": 0, "out": [], "cut": [], "small": [], "mixed": 0, "cell": True, "title": True}
    for one in seen:
        assert one == {"at": one["at"], **fine}


@pytest.mark.parametrize("lang", ["en", "es"])
def test_the_whole_sheet_and_the_question_meet_on_the_first_screen(ask, lang):
    # En una compu y con la barra: la hoja entera, y asomando abajo la pregunta abierta.
    seen = ask(
        f"""
        const {{ $ }} = await open({{ lang: "{lang}", framed: true }});
        return [$("#sheet").getBoundingClientRect().bottom, $("#asked").getBoundingClientRect().bottom];
        """
    )
    assert seen[0] < seen[1] <= 900


CONTRAST = """
    const paint = Object.assign(page.document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d", { willReadFrequently: true });
    // El color que llega a la pantalla: `color` pintado arriba de `back`.
    const over = (color, back) => {
      for (const one of [back, color]) { paint.fillStyle = one; paint.fillRect(0, 0, 1, 1); }
      const [r, g, b] = paint.getImageData(0, 0, 1, 1).data;
      return `rgb(${r} ${g} ${b})`;
    };
    const light = (color) => color.match(/[\\d.]+/g).map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
      .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    const behind = (node) => !node ? "rgb(255 255 255)" : over(page.getComputedStyle(node).backgroundColor, behind(node.parentElement));
    const ratio = (front, back) => { const [a, b] = [light(front), light(back)]; return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); };
"""


def test_every_text_can_be_read(ask):
    # Contraste de cada texto con el fondo que tiene atrás: 4,5 como mínimo (nivel AA). De las marcas, 3.
    seen = ask(
        f"""
        const {{ page, $, $$ }} = await open({{ answer: () => 429 }});
        {CONTRAST}
        $$("details").forEach((one) => (one.open = true));
        const seen = [];
        const walker = page.document.createTreeWalker(page.document.body, 4);
        for (let text; (text = walker.nextNode()); ) {{
          const node = text.parentElement;
          if (!text.data.trim() || !node.checkVisibility() || node.closest("script, noscript")) continue;
          const back = behind(node);
          seen.push([ratio(over(page.getComputedStyle(node).color, back), back), text.data.trim().slice(0, 40)]);
        }}
        const marks = $$(".cell").map((one) => {{ const back = behind(one); return ratio(over(page.getComputedStyle([...one.querySelectorAll(".mark")].at(-1)).color, back), back); }});
        return {{ seen, marks: Math.min(...marks) }};
        """
    )
    texts = {text for _, text in seen["seen"]}
    assert {"100", "Es France", "SELECT name", "Las que rompió", "no parece suerte"} <= {
        text.partition("\n")[0] for text in texts
    }
    assert [one for one in seen["seen"] if one[0] < 4.5] == [] and seen["marks"] >= 3


def test_a_button_can_be_read_with_the_mouse_on_it(ask):
    # Un mouse de mentira: la misma hoja de estilos con `.hover` donde dice `:hover`, que pesa igual.
    seen = ask(
        f"""
        const {{ page, $, $$ }} = await open({{ answer: () => 429 }});
        {CONTRAST}
        const css = await (await fetch("/app/styles.css")).text();
        page.document.head.append(Object.assign(page.document.createElement("style"), {{ textContent: css.replaceAll(":hover", ".hover") }}));
        $('link[rel="stylesheet"]').remove();
        $('[data-filter="rw"]').click();
        return $$("button:not(.cell)").filter((one) => one.checkVisibility()).map((one) => {{
          one.classList.add("hover");
          const back = behind(one), seen = ratio(over(page.getComputedStyle(one).color, back), back);
          one.classList.remove("hover");
          return [seen, one.textContent.slice(0, 40)];
        }});
        """
    )
    assert len(seen) >= 15 and [one for one in seen if one[0] < 4.5] == []


def test_the_keyboard_focus_can_be_seen(ask):
    seen = ask(
        f"""
        const {{ page, $$ }} = await open({{ answer: () => 429 }});
        {CONTRAST}
        return $$('button:not([tabindex="-1"]), a, summary, #ruler, #question').filter((one) => one.checkVisibility()).map((one) => {{
          one.focus({{ focusVisible: true, preventScroll: true }});
          const look = page.getComputedStyle(one), back = behind(one.parentElement);
          return [look.outlineStyle === "none" ? 0 : ratio(over(look.outlineColor, back), back), one.id || one.textContent.slice(0, 40)];
        }});
        """
    )
    assert len(seen) >= 25
    assert [one for one in seen if one[0] < 3] == []


def test_two_voices(ask):
    # Archivo es la página; la letra de máquina y la birome, solo el examen.
    seen = ask(
        """
        const { page, $, $$ } = await open({});
        const letter = (one) => page.getComputedStyle(one).fontFamily.split(",")[0].replaceAll('"', "");
        const all = (many) => [...new Set($$(many).map(letter))];
        return { page: all("h1, h2, h3, .lead, .filters button, .key button, #answers p, .notes p"), typed: all("#book pre, #book td, .key code, #models button"), pen: all(".pen"),
          loaded: [...page.document.fonts].filter((one) => one.status === "loaded").map((one) => one.family.replaceAll('"', "")).sort() };
        """
    )
    assert seen["page"] == ["Archivo"]
    assert seen["typed"] == ["Courier Prime"] and seen["pen"] == ["Reenie Beanie"]
    assert set(seen["loaded"]) == {"Archivo", "Courier Prime", "Reenie Beanie"}


def test_with_the_frame_nothing_is_said_twice(ask):
    seen = ask(
        """
        const looks = {};
        for (const framed of [true, false]) {
          const { page, $ } = await open({ framed });
          looks[framed] = { bar: $(".masthead").checkVisibility(), letter: page.getComputedStyle(page.document.body).fontFamily.split(",")[0] };
        }
        return looks;
        """
    )
    # Sola, la página dice de quién es, cambia el idioma y trae su letra. Con la barra, usa la de ella.
    assert seen["false"] == {"bar": True, "letter": "Archivo"}
    assert seen["true"] == {"bar": False, "letter": '"Archivo Frame"'}


def test_the_page_changes_language_without_losing_its_place(ask):
    seen = ask(
        """
        const { page, $, $$, press, line } = await open({ lang: "en" });
        $$('[data-open="shop-064"]')[0].click();
        for (let i = 0; i < 3; i++) press($("#ruler"), "ArrowUp");
        const say = () => [page.document.documentElement.lang, page.document.title, $("h1").textContent.replaceAll("\\u00a0", " "), $("#part-shop h3").textContent, $("#rulerSays").textContent, $("#course").textContent, $("#asked").textContent, line()];
        const english = say();
        page.dispatchEvent(new page.CustomEvent("demo:lang", { detail: "es" }));
        const spanish = say();
        $("#lang").click();
        return { english, spanish, back: say(), missing: page.eval("Object.entries(TEXTS).filter(([, both]) => both.length !== 2 || both.some((one) => !one)).map(([name]) => name)") };
        """
    )
    asked = "How many orders were placed in each month of 2025? Show the month as YYYY-MM."
    assert seen["english"] == [
        "en",
        "The same SQL exam, before and after fine-tuning",
        "The same SQL exam, before and after",
        "Coffee shop",
        "Above, after the course. Below, before",
        "15,000 questions, 64 minutes, on an RTX 2060 gaming card",
        *[asked, 7],
    ]
    assert seen["spanish"] == [
        "es",
        "El mismo examen de SQL, antes y después del fine-tuning",
        "El mismo examen de SQL, antes y después",
        "El café",
        "Arriba, después del curso. Abajo, antes",
        "15.000 ejercicios, 64 minutos, en una placa de juegos RTX 2060",
        *[asked, 7],
    ]
    assert seen["back"] == seen["english"] and seen["missing"] == []


def test_without_the_exam_the_page_says_so(ask):
    seen = ask(
        """
        const { page, $, $$, press, line } = await open({ lost: true });
        press($("#ruler"), "ArrowDown");
        $("#lang").click(); // y cambiar de idioma no la rompe
        return { said: $("#said").textContent, blank: $$(".cell").filter((one) => one.checkVisibility()).length, marks: $$(".cell .mark").length, line: line(), report: page.getComputedStyle($(".grades")).visibility, lang: page.document.documentElement.lang };
        """
    )
    assert seen["blank"] == 300 and seen["marks"] == 0 and seen["line"] == 1
    assert seen["report"] == "hidden" and seen["lang"] == "en"
    assert seen["said"] == "The exam did not load. Reload the page."


# --- Lo que se ve leyendo los archivos -------------------------------------------------------------------
PAGE = (STATIC / "index.html").read_text(encoding="utf-8")
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")


def test_the_browser_paints_its_edges_like_the_room():
    room = re.search(r"--room: (#\w{6});", CSS).group(1)
    assert f'<meta name="theme-color" content="{room}">' in PAGE


def test_the_letters_travel_with_the_page():
    # Nada se le pide a otro sitio, y cada letra va con su licencia al lado.
    fonts = re.findall(r'url\("([^"]+)"\)', CSS)
    assert len(fonts) == 4 and not re.search(r'(?:src|href)="https://fonts\.', PAGE)
    for font in fonts:
        path = STATIC / font
        family = path.stem.partition("-")[0]
        assert path.is_file() and path.stat().st_size < 120_000
        assert (path.parent / f"{family}-OFL.txt").is_file()
