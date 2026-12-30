/* La página del antes y después.

   Sin framework, en ocho partes:
   1. Los textos, en inglés y en castellano.
   2. El estado: qué pregunta está abierta, hasta dónde bajó la regla, y en qué idioma.
   3. La birome: las marcas, los círculos y la nota al margen, que sale de comparar los resultados.
   4. La hoja: las 300 preguntas, de a una marca, y la regla que separa el después del antes.
   5. El cuadernillo: una pregunta con sus dos respuestas, grabadas o recién contestadas.
   6. Las notas, y cuánto de la mejora puede ser suerte.
   7. El porqué: cinco preguntas para quien los entrenó.
   8. Preguntar en vivo, y el arranque.

   Todo lo que viene del modelo o de quien pregunta pasa por `esc` antes de ir a la página: se ve
   escrito, nunca se ejecuta. */

"use strict";

const $ = (id) => document.getElementById(id);
const esc = (text) => String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt()};`);
const LANG_KEY = "text-to-sql-lang";
const ROWS = 10; // cada cuadro es de diez por diez: se lee como una nota sobre 100
const PARTS = ["common", "hard", "shop"]; // de lo que se parece al curso a lo que no
const PASS = 170; // milisegundos por renglón cuando la regla baja sola
const SCALE = [-20, 25]; // puntos, de punta a punta del dibujo de la suerte

// --- 1. Textos --------------------------------------------------------------------------------
const TEXTS = {
  page: ["The same SQL exam, before and after fine-tuning", "El mismo examen de SQL, antes y después del fine-tuning"],
  title: ["The same SQL exam, before\u00a0and\u00a0after", "El mismo examen de\u00a0SQL, antes\u00a0y\u00a0después"], // que no se corte en cualquier lado
  lead: [
    "I gave an open language model a short course on turning questions into SQL (fine-tuning with QLoRA), and it took the same exam again. Drag the ruler to see what changed.",
    "Le di a un modelo de lenguaje abierto un curso corto para pasar preguntas a SQL (fine-tuning con QLoRA), y rindió otra vez el mismo examen. Mové la regla y mirá qué cambió.",
  ],
  code: ["Code on GitHub", "El código, en GitHub"],
  weights: ["The trained 1.7B, on Hugging Face", "El 1.7B ya entrenado, en Hugging Face"],
  sheet: ["The whole exam", "El examen entero"],
  name: ["Name", "Nombre"],
  course: ["Course", "Curso"],
  parts: ["Part of the exam", "Parte del examen"],
  common: ["Public, common", "Públicas, comunes"],
  hard: ["Public, hard", "Públicas, difíciles"],
  shop: ["Coffee shop", "El café"],
  commonTab: ["Common", "Comunes"],
  hardTab: ["Hard", "Difíciles"],
  shopTab: ["Coffee shop", "El café"],
  commonIs: ["The same kind it studied", "Del mismo tipo que las que estudió"],
  hardIs: ["Several tables at once, groups, nested queries", "Varias tablas a la vez, grupos, consultas anidadas"],
  shopIs: ["A database unlike the ones it studied", "Una base distinta a las que estudió"],
  ruler: ["Ruler: how far down the course has gone", "La regla: hasta qué renglón pasó el curso"],
  onTop: ["Before the course. Slide the ruler down", "Antes del curso. Bajá la regla"],
  halfway: ["Above, after the course. Below, before", "Arriba, después del curso. Abajo, antes"],
  atTheEnd: ["After the course. Slide it up to compare", "Después del curso. Subila para comparar"],
  filters: ["Highlight", "Resaltar"],
  wr: ["Fixed by the course", "Las que arregló"],
  rw: ["Broken by the course", "Las que rompió"],
  rr: ["Right both times", "Bien las dos veces"],
  ww: ["Wrong both times", "Mal las dos veces"],
  smallBefore: ["before", "antes"],
  smallAfter: ["after", "después"],
  right: ["Right", "Bien"],
  wrong: ["Wrong", "Mal"],
  otherColumns: ["Right, but the columns differ", "Bien, pero con otras columnas"],
  askLabel: ["Ask the coffee shop database a question", "Hacele una pregunta a la base del café, en inglés"],
  askGo: ["Ask", "Preguntar"],
  tryThese: ["New ones to try:", "Para probar, nuevas:"],
  recordedOnly: [
    "The model is not running here, so these are the answers it gave in the exam.",
    "Acá el modelo no está prendido: estas son las respuestas que dio en el examen.",
  ],
  watch: ["Watch a video of Qwen3-1.7B answering", "Mirá un video de Qwen3-1.7B contestando"],
  writing: ["Writing", "Escribiendo"],
  waiting: ["Waiting for its turn", "Espera su turno"],
  noAnswer: ["No answer this time.", "Esta vez no contestó."],
  done: ["Both answers are ready", "Ya están las dos respuestas"],
  busy: ["Other people are asking right now. Try again in a few seconds.", "Hay otros preguntando. Probá de nuevo en unos segundos."],
  noRoom: [
    "The graphics card ran out of memory. Close other programs that use it and ask again.",
    "La placa se quedó sin memoria. Cerrá otros programas que la usen y preguntá de nuevo.",
  ],
  offline: ["The page lost the model. Check that serve.py is still running.", "La página perdió al modelo. Fijate si serve.py sigue corriendo."],
  noExam: ["The exam did not load. Reload the page.", "No se pudo abrir el examen. Recargá la página."],
  before: ["Before the course", "Antes del curso"],
  after: ["After the course", "Después del curso"],
  live: ["Live answer", "Respuesta en vivo"],
  otherKnobs: ["not set up as in the exam", "con otras perillas que en el examen"],
  key: ["Correct query", "Consulta correcta"],
  askLive: ["Ask it live", "Preguntársela en vivo"],
  previous: ["Previous", "Anterior"],
  next: ["Next question", "Siguiente"],
  back: ["Back to the exam", "Volver al examen"],
  tables: ["The tables the model can read", "Las tablas que puede leer el modelo"],
  picks: ["Good ones to look at", "Para mirar primero"],
  itFixed: ["fixed by the course", "la arregló el curso"],
  itBroke: ["broken by the course", "la rompió el curso"],
  report: ["Report card", "Boletín"],
  outOf: ["Right answers out of 100", "Bien, sobre 100"],
  asIs: ["as it comes", "como viene"],
  shots: ["with 3 solved examples", "con 3 ejemplos a la vista"],
  trained: ["after the course", "después del curso"],
  pending: ["Pending", "Pendiente"],
  sure: ["How much could be luck?", "¿Cuánto puede ser suerte?"],
  againstBefore: ["Compared with before the course", "Comparado con antes del curso"],
  againstShots: ["Compared with showing it 3 solved examples", "Comparado con mostrarle 3 ejemplos resueltos"],
  inPublic: ["The 200 public questions", "Las 200 preguntas públicas"],
  inShop: ["The coffee shop", "El café"],
  maybe: ["could be luck", "puede ser suerte"],
  unlikely: ["probably not luck", "no parece suerte"],
  noQuery: ["It did not write a query", "No escribió una consulta"],
  notAllowed: ["Blocked: a query here can only read", "Frenada: acá una consulta solo puede leer"],
  tooSlow: ["Stopped: it took too long", "Cortada: tardaba demasiado"],
  tooBig: ["Stopped: the result is too big", "Cortada: el resultado es demasiado grande"],
  doesNotRun: ["It does not run", "No corre"],
  otherResult: ["It runs, but the result is wrong", "Corre, pero el resultado está mal"],
  noRows: ["No rows", "Ninguna fila"],
  why: ["Questions for Lucas, who trained them", "Preguntas para Lucas, que los entrenó"],
  made: [
    "Built with Claude Code: I direct, review the results and decide; Claude writes the code.",
    "Hecho con Claude Code: yo dirijo, reviso los resultados y decido; Claude escribe el código.",
  ],
};
// Dónde hizo el curso cada modelo, contado para quien no conoce la placa.
const PLACES = {
  "RTX 2060": ["on an RTX 2060 gaming card", "en una placa de juegos RTX 2060"],
  "Colab T4": ["on a free Google Colab card", "en una placa gratis de Google Colab"],
};
// Preguntas que no están en el examen, para probar en vivo.
const FRESH = [
  "Which city placed the most orders?",
  "How much did customers from France spend on equipment?",
  "Which roast do customers from Germany buy the most?",
];
// Para mirar primero. Dos (la 3 y la 64) las empeoró el curso.
const PICKS = ["shop-053", "shop-002", "shop-072", "shop-003", "shop-085", "shop-089", "shop-064"];
// Qué parte de una respuesta equivocada del Qwen3-1.7B marcar en birome. Las demás se marcan solas
// cuando la base dice qué columna no existe.
const RINGS = {
  "shop-002": { before: "'2024-05-16'" },
  "shop-003": { after: "INNER JOIN orders ON customers.id = orders.customer_id" },
  "shop-018": { after: "INNER JOIN orders ON order_items.order_id = orders.id" },
  "shop-042": { before: "= 9" },
  "shop-064": { after: "GROUP BY o.ordered_on" },
  "shop-085": { before: "JOIN order_items oi ON o.id = oi.order_id" },
  "shop-087": { before: "= 'Colombia'" },
  "shop-089": { before: "NOT IN" },
};
// El que corre en la placa de casa. RINGS y WHY hablan de él, aunque en la hoja se elija otro.
const SMALL = "Qwen3-1.7B";
const BIG = "Qwen3-8B";
// El porqué: cada pregunta con sus párrafos. Las notas entran desde el examen: {shots} y {after} son
// las del chico en palabras, y {big before shop} es cuántas acertó el grande, antes, en el café.
const WHY = [
  {
    ask: ["What is it for, and why a small model?", "¿Para qué sirve, y por qué un modelo chico?"],
    tell: [
      [
        "It lets someone ask a database in plain English and see the query that ran. It is still wrong often enough that a person who knows SQL has to check the query before using the answer.",
        "Para preguntarle a una base con tus palabras, en inglés, y ver qué consulta se corrió. Todavía se equivoca lo suficiente como para que alguien que sepa SQL revise la consulta antes de usar la respuesta.",
      ],
      [
        "Qwen3-1.7B fits on one gaming card, so the data stays on your computer and there is no charge per question. The cheap alternative was to show it three solved examples with every question, so I measured that too. On the public exam it got {shots} right that way, and {after} after the course.",
        "Qwen3-1.7B entra en una placa para juegos: los datos no salen de tu compu y no se paga por pregunta. Lo barato era mostrarle tres ejemplos resueltos con cada pregunta, así que también lo medí. En el examen público sacó {shots} de esa forma, y {after} después del curso.",
      ],
    ],
  },
  {
    ask: ["Is it better to train a small model or to use a bigger one?", "¿Conviene entrenar uno chico o usar uno más grande?"],
    tell: [
      [
        "I gave Qwen3-8B, almost five times the size, the same course and the same exams. On the public exam the small one, once trained, got {small after public} of 200 right, close to the {big before public} the big one got without any training. In the coffee shop, a database unlike the ones they studied, size won: {big before shop} for the big one without training, {small after shop} for the small one after the course.",
        "Le di a Qwen3-8B, casi cinco veces más grande, el mismo curso y los mismos exámenes. En el examen público el chico, ya entrenado, acertó {small after public} de 200, cerca de las {big before public} del grande sin entrenar. En el café, una base distinta a las que estudiaron, ganó el tamaño: {big before shop} el grande sin entrenar, {small after shop} el chico después del curso.",
      ],
      [
        "For the big one the course is not worth it. Showing it three solved examples with each question needs no training and came close on the public exam: {big shots public} right, against {big after public} after the course, a gap that could be luck. In the coffee shop it did better, {big shots shop} against {big after shop}. With a card that fits it, I would use the big one with examples. My 6 GB card only fits the small one.",
        "Al grande el curso no le conviene. Mostrarle tres ejemplos resueltos con cada pregunta no necesita entrenamiento y quedó cerca en el examen público: {big shots public} bien, contra {big after public} después del curso, una diferencia que puede ser suerte. En el café le fue mejor: {big shots shop} contra {big after shop}. Con una placa donde entre, usaría el grande con ejemplos. En la mía, de 6 GB, entra solo el chico.",
      ],
    ],
  },
  {
    ask: ["How do you know the grades are fair?", "¿Cómo sabés que las notas son justas?"],
    tell: [
      [
        "The grade does not compare text. It runs both queries, the model's and the correct one, and compares what they return. Both exams were closed before any model answered them, and I chose the training recipe on a separate rehearsal.",
        "La nota no compara textos. Corre las dos consultas, la del modelo y la correcta, y compara lo que devuelven. Los dos exámenes se cerraron antes de que un modelo los contestara, y la receta del curso la elegí en un simulacro aparte.",
      ],
      [
        "The public dataset has mistakes in its own answers. Claude read 337 of its questions one by one and dropped 137, each with its reason.",
        "El conjunto de datos público viene con errores en sus propias respuestas. Claude leyó 337 de sus preguntas una por una y descartó 137, cada una con su motivo.",
      ],
      [
        "The public exam has two limits. Its questions were not in the course, but they come from the same synthetic dataset it studied. And many of its databases are so small that a wrong query can be right by luck. That is one reason for the coffee shop exam.",
        "El examen público tiene dos límites. Sus preguntas no estaban en el curso, pero salen del mismo conjunto de datos sintético que estudió. Y muchas de sus bases son tan chicas que una consulta mal hecha puede acertar de suerte. Por eso, entre otras cosas, está el examen del café.",
      ],
    ],
  },
  {
    ask: ["What does it still get wrong?", "¿Qué sigue haciendo mal?"],
    tell: [
      [
        "After the course, Qwen3-1.7B joins tables it does not need. Asked for the customers from Argentina, it returns 43 rows, and only 4 customers are from there. It probably learned that from the practice questions: when they come with several tables, 89% of the solutions use them all.",
        "Después del curso, Qwen3-1.7B cruza tablas que no necesita. Si le pedís los clientes de Argentina devuelve 43 filas, y de ahí son solo 4. Es probable que lo haya sacado de los ejercicios: cuando traen varias tablas, el 89 % de las soluciones las usa todas.",
      ],
      [
        "It also lost something it knew. The coffee shop exam has four questions that add things up by month: it got all of them right before the course, and none after.",
        "También perdió algo que sabía. El examen del café tiene cuatro preguntas que suman por mes: antes del curso las contestó todas bien, y después ninguna.",
      ],
    ],
    see: ["shop-003", "See the Argentina question", "Ver la pregunta de Argentina"],
  },
  {
    ask: ["What would you do next?", "¿Qué harías después?"],
    tell: [
      [
        "Give it more practice where one table is enough, and write a second shop to grade it. Fixing the course while looking at this shop would be studying with the exam in hand.",
        "Darle más ejercicios donde alcance con una tabla, y escribir una segunda tienda para tomarle examen. Arreglar el curso mirando esta tienda sería estudiar con el examen en la mano.",
      ],
      [
        "I would also give this exam to a large commercial model. I have not measured one yet, and it would show whether running an open one yourself costs right answers.",
        "También le tomaría este examen a un modelo comercial grande. Todavía no medí ninguno, y mostraría si por correr uno abierto por tu cuenta se pierden respuestas bien.",
      ],
    ],
  },
];

// --- 2. El estado -----------------------------------------------------------------------------
let exam = null; // exam.json: modelos, preguntas y tablas (lo arma record_exam.py)
let live = null; // qué modelo contesta en vivo, o nada
let lost = false; // el examen no llegó
let passing = 0; // el reloj de la regla, cuando se mueve sola
const VIDEO = document.querySelector('meta[name="video"]').content; // solo en la página publicada
const CALM = matchMedia("(prefers-reduced-motion: reduce)");
const NARROW = matchMedia("(max-width: 939px)"); // no entran los tres cuadros: se ve uno por vez
// `line`: cuántos renglones quedaron arriba de la regla, o sea, ya con el curso hecho. `part`: la solapa.
const S = { es: false, model: 0, line: 0, part: "common", filter: "all", id: PICKS[0], asked: null, turn: 0, tables: false, answers: [0] };

const t = (name) => TEXTS[name][S.es ? 1 : 0];
const say = (en, es) => (S.es ? es : en);
const count = (n) => n.toLocaleString(S.es ? "es-AR" : "en-US");
const model = () => exam.models[S.model];
const questions = (part) => exam.parts.find((p) => p.key === part).questions;
const partOf = (id) => PARTS.find((part) => questions(part).some((q) => q.id === id));
const current = () => questions(partOf(S.id)).find((q) => q.id === S.id);
const answersOf = (q) => q.answers[S.model];
const kindOf = (q) => ["before", "after"].map((side) => (answersOf(q)[side].kind === "right" ? "r" : "w")).join("");
/** Las que están a la vista: las 300, o las 100 de la solapa abierta. */
const inSight = () => (NARROW.matches ? questions(S.part) : PARTS.flatMap((part) => questions(part)));
const filtered = () => inSight().filter((q) => S.filter === "all" || kindOf(q) === S.filter);
const ready = (m) => Object.values(m.scores.before).concat(Object.values(m.scores.after)).every(Boolean);

// --- 3. La birome -----------------------------------------------------------------------------
const STROKES = {
  true: '<path d="M4 18C7 21 9 25 12 30C16 18 23 9 33 3"/>',
  false: '<path d="M5 5C12 11 21 21 29 30"/><path d="M29 4C21 12 12 21 4 31"/>',
};
/** Un ✓ o un ✗ a mano. `n` lo tuerce apenas, para que no haya dos iguales al lado. */
function mark(ok, n, label = "") {
  const read = label ? `role="img" aria-label="${esc(label)}"` : 'aria-hidden="true"';
  return `<svg class="mark ${ok ? "ok" : "no"}" viewBox="0 0 34 34" ${read} style="rotate:${((n * 7) % 13) - 6}deg">${STROKES[ok]}</svg>`;
}

/** La consulta con un renglón por cada parte. Solo cambia espacios, y nunca adentro de un texto. */
function lines(sql) {
  if (/--|\/\*/.test(sql)) return sql.trim(); // con comentarios, los renglones importan
  const clause = /^(FROM|WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|LIMIT|UNION|((INNER|CROSS|(LEFT|RIGHT|FULL)(\s+OUTER)?)\s+)?JOIN)\b/i;
  const text = sql.trim();
  let out = "", depth = 0, quote = "";
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quote) {
      if (c === quote) quote = "";
      out += c;
      continue;
    }
    if (/\s/.test(c)) {
      const rest = text.slice(i).trimStart(), start = clause.exec(rest)?.[0];
      i = text.length - rest.length - 1; // una sola separación, haya lo que haya
      if (start) { // entera, para no cortar "INNER JOIN" en dos
        out += `\n${"  ".repeat(depth)}${start.replace(/\s+/g, " ")}`;
        i += start.length;
      } else if (!out.endsWith("(") && rest[0] !== ")") out += " ";
      continue;
    }
    if (c === "'" || c === '"') quote = c;
    else depth = Math.max(0, depth + (c === "(") - (c === ")"));
    out += c;
  }
  return out;
}

/** Lo que hay que marcar en rojo de una respuesta equivocada. */
function toRing(answer, id, side) {
  if (answer.kind === "right") return "";
  if (id && model().name === SMALL && RINGS[id]?.[side]) return RINGS[id][side];
  return /^no such column: (.+)$/.exec(answer.error?.message || "")?.[1] || "";
}

function query(answer, id, side) {
  if (answer.sql === null) return "";
  const text = lines(answer.sql), piece = toRing(answer, id, side), at = piece ? text.indexOf(piece) : -1;
  if (at < 0) return `<pre tabindex="0">${esc(text)}</pre>`;
  const pen = piece.length > 18 ? "under" : "ring";
  return `<pre class="has">${esc(text.slice(0, at))}<span class="${pen}">${esc(piece)}</span>${esc(text.slice(at + piece.length))}</pre>`;
}

/** Un valor de la base, corto: 12.3456 se lee 12.35. */
function cell(value) {
  if (value === null) return "NULL";
  if (typeof value !== "number" || Number.isInteger(value)) return String(value);
  return String(Math.abs(value) >= 1 ? Math.round(value * 100) / 100 : Number(value.toPrecision(3)));
}
const short = (text, most) => (text.length > most ? `${text.slice(0, most - 1)}…` : text);

function problem({ reason, message }) {
  const known = { no_query: "noQuery", not_allowed: "notAllowed", too_slow: "tooSlow", too_big: "tooBig" }[reason];
  return known ? t(known) : `Error: ${message}`;
}

function returned(answer, most = 4) {
  if (answer.error) return `<div class="returned">${esc(problem(answer.error))}</div>`;
  const rows = answer.rows.slice(0, most), left = answer.total - rows.length;
  const head = answer.columns.map((c) => `<th>${esc(short(c, 22))}</th>`).join("");
  const body = rows.map((row) => `<tr>${row.map((v) => `<td>${esc(short(cell(v), 40))}</td>`).join("")}</tr>`).join("");
  const rest = left > 0 ? `<div>${say(`and ${count(left)} more`, `y ${count(left)} más`)}</div>` : "";
  return `<div class="returned scroll" tabindex="0"><table><tr>${head}</tr>${body}</table>${answer.total ? rest : t("noRows")}</div>`;
}

const rowsOf = (n) => say(`${count(n)} ${n === 1 ? "row" : "rows"}`, `${count(n)} ${n === 1 ? "fila" : "filas"}`);
/** La nota al margen. Sale de comparar los dos resultados: nadie la escribe a mano. */
function note(answer, key) {
  if (answer.kind === "right") return answer.strict ? t("right") : t("otherColumns");
  if (answer.kind === "no_query") return t("noQuery");
  if (answer.error) return t("doesNotRun");
  if (answer.total !== key.total) {
    return say(`${rowsOf(answer.total)}, and the answer has ${count(key.total)}`, `${rowsOf(answer.total)}, y la respuesta tiene ${count(key.total)}`);
  }
  const one = (table) => table.total === 1 && table.columns.length === 1;
  if (one(key) && one(answer)) return say(`It is ${cell(key.rows[0][0])}`, `Es ${cell(key.rows[0][0])}`);
  return t("otherResult");
}

// --- 4. La hoja y la regla --------------------------------------------------------------------
const pressed = (on) => `aria-pressed="${on}"`;

/** Una pregunta en la hoja, con sus dos marcas: el CSS muestra la que toca según de qué lado de la
    regla quedó el renglón. Sin el examen todavía, el casillero va vacío. */
function square(q, i, part) {
  if (!q) return `<span class="cell"><span>${i + 1}</span></span>`;
  const kind = kindOf(q), [before, after] = [...kind].map((k) => k === "r");
  const shown = S.filter === "all" || S.filter === kind;
  // Con Tab se entra por la que está abierta; si está en otra solapa, por la primera.
  const door = NARROW.matches && partOf(S.id) !== part ? i === 0 : q.id === S.id;
  const spoken = `${i + 1}. ${q.question} ${t("before")}: ${t(before ? "right" : "wrong")}. ${t("after")}: ${t(after ? "right" : "wrong")}.`;
  return `<button type="button" class="cell ${kind}${shown ? "" : " dim"}" data-open="${q.id}" data-go tabindex="${door ? 0 : -1}"
    ${!S.asked && q.id === S.id ? 'aria-current="true"' : ""} title="${esc(q.question)}" aria-label="${esc(spoken)}"><span>${i + 1}</span>${mark(before, i).replace("mark", "mark was")}${mark(after, i + 5).replace("mark", "mark is")}</button>`;
}

function drawPart(part) {
  const list = exam ? questions(part) : Array(100).fill(null);
  const rows = Array.from({ length: ROWS }, (_, r) =>
    `<div class="row${r < S.line ? " done" : ""}">${list.slice(r * 10, r * 10 + 10).map((q, c) => square(q, r * 10 + c, part)).join("")}</div>`).join("");
  let foot = "";
  if (exam) {
    const { before, after } = model().scores;
    const [fixed, broken] = ["wr", "rw"].map((kind) => list.filter((q) => kindOf(q) === kind).length);
    foot = `<p class="score">${t("smallBefore")} <b class="pen">${before[part][0]}</b> ${t("smallAfter")} <b class="pen">${after[part][0]}</b></p>
      <p>${say(`Fixed ${fixed}, broke ${broken}`, `Arregló ${fixed}, rompió ${broken}`)}</p>`;
  }
  const box = $(`part-${part}`);
  box.hidden = NARROW.matches && part !== S.part;
  box.innerHTML = `<header><h3>${t(part)}</h3><p>${t(`${part}Is`)}</p></header><div class="rows">${rows}</div><footer>${foot}</footer>`;
}

function drawSheet() {
  $("tabs").innerHTML = PARTS.map((part) => `<button type="button" data-part="${part}" ${pressed(part === S.part)}>${t(`${part}Tab`)}</button>`).join("");
  PARTS.forEach(drawPart);
  $("ruler").setAttribute("aria-label", t("ruler"));
  setLine(S.line);
  if (!exam) return;
  const chip = (kind) => {
    const n = inSight().filter((q) => kindOf(q) === kind).length;
    return `<button type="button" class="${kind}" data-filter="${kind}" ${pressed(kind === S.filter)}${n ? "" : " disabled"}>${t(kind)} <b>${n}</b></button>`;
  };
  $("filters").innerHTML = `<span>${t("filters")}</span>${["wr", "rw", "rr", "ww"].map(chip).join("")}`;
}

/** Deja la regla debajo del renglón `line`: de ahí para arriba, la hoja como quedó con el curso. */
function setLine(line) {
  S.line = Math.max(0, Math.min(ROWS, line));
  $("exam").style.setProperty("--line", S.line);
  document.querySelectorAll(".rows").forEach((rows) =>
    [...rows.children].forEach((row, i) => {
      const done = i < S.line;
      if (done === row.classList.contains("done")) return;
      row.classList.toggle("done", done);
      row.classList.toggle("passed", done); // la birome corrige cuando pasa la regla, no cada vez que se redibuja la hoja
    }));
  const says = t(S.line === 0 ? "onTop" : S.line === ROWS ? "atTheEnd" : "halfway");
  $("rulerSays").textContent = says;
  $("ruler").setAttribute("aria-valuenow", S.line);
  $("ruler").setAttribute("aria-valuetext", S.line % ROWS ? say(`${S.line} of 10 rows after the course`, `${S.line} de 10 renglones, después del curso`) : t(S.line ? "after" : "before"));
}

const hold = () => clearTimeout(passing);
/** La regla recorre la hoja sola, renglón por renglón, hasta `end`. */
function pass(end, wait = 0) {
  hold();
  if (CALM.matches) return setLine(end);
  const step = () => {
    if (S.line === end) return;
    setLine(S.line + Math.sign(end - S.line));
    passing = setTimeout(step, PASS);
  };
  passing = setTimeout(step, wait);
}
/** Otra hoja (otro modelo, otra solapa): sin el curso, y enseguida se lo pasa. */
function passAgain(wait = 450) {
  hold();
  setLine(0);
  pass(ROWS, wait);
}
const passBack = () => pass(S.line === ROWS ? 0 : ROWS);

{
  const ruler = $("ruler");
  let grip = null; // de dónde se la agarró, y si ya se movió
  ruler.addEventListener("pointerdown", (event) => {
    if (event.button) return;
    hold();
    grip = { from: event.clientY, line: S.line, moved: false };
    ruler.setPointerCapture(event.pointerId);
  });
  ruler.addEventListener("pointermove", (event) => {
    if (!grip) return;
    const way = event.clientY - grip.from;
    grip.moved ||= Math.abs(way) > 5;
    if (grip.moved) setLine(Math.round(grip.line + way / $("exam").querySelector(".part:not([hidden]) .row").offsetHeight));
  });
  ruler.addEventListener("pointerup", () => {
    if (grip && !grip.moved) passBack(); // un toque, sin arrastrar: va sola hasta la otra punta
    grip = null;
  });
  ruler.addEventListener("pointercancel", () => { grip = null; });
  ruler.addEventListener("keydown", (event) => {
    const to = { ArrowDown: S.line + 1, ArrowRight: S.line + 1, ArrowUp: S.line - 1, ArrowLeft: S.line - 1, Home: 0, End: ROWS }[event.key];
    if (to === undefined && event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    hold();
    if (to === undefined) passBack();
    else setLine(to);
  });
}

// --- 5. El cuadernillo ------------------------------------------------------------------------
/** Una hoja. Mientras no hay respuesta, `answer` es el nombre del texto que dice por qué. */
function page(side, answer, key, id, n) {
  const seconds = answer.seconds === undefined ? "" : ` <small>${answer.seconds} s</small>`;
  const title = `<h3>${t(side)}${seconds}</h3>`;
  if (typeof answer === "string") {
    return `<div class="page">${title}<p class="${answer === "writing" ? "writing" : ""}">${t(answer)}</p></div>`;
  }
  const ok = answer.kind === "right";
  const sign = answer.kind ? mark(ok, n + (side === "after"), t(ok ? "right" : "wrong")) : "";
  const margin = answer.kind ? `<p class="pen ${ok ? "ok" : "no"}">${esc(note(answer, key))}</p>` : "";
  return `<div class="page fresh">${sign}${title}${query(answer, id, side)}${returned(answer)}${margin}</div>`;
}

function tablesOf(list) {
  const one = (table) => {
    const head = table.columns.map((c) => `<th>${esc(c)}</th>`).join("");
    const body = table.rows.map((row) => `<tr>${row.map((v) => `<td>${esc(short(cell(v), 40))}</td>`).join("")}</tr>`).join("");
    return `<div><h3>${esc(table.name)}, ${rowsOf(table.total)}</h3><div class="scroll" tabindex="0"><table><tr>${head}</tr>${body}</table></div></div>`;
  };
  return `<details class="tables"${S.tables ? " open" : ""}><summary data-way="tables">${t("tables")}</summary><div>${list.map(one).join("")}</div></details>`;
}

/** El modelo del examen, si el que contesta en vivo es ese mismo: iguales post-its y perillas. */
const asInExam = () => exam.models.find((m) => live.as_in_exam && m.name === live.model && m.course?.notes === live.notes);

/** Sin la consulta correcta nadie puede corregir: se dice cuánto suele acertar, para no creerle de más. */
function noKey() {
  const usual = asInExam()?.scores.after.shop?.[0];
  const doubt = usual
    ? say(` After the course it gets ${usual} out of 100 right in this shop, so read the query before you trust the table.`,
      ` Después del curso acierta ${usual} de cada 100 en esta base: leé la consulta antes de creerle a la tabla.`)
    : "";
  return say("No grade: this question is not in the exam.", "Sin nota: esta pregunta no es del examen.") + doubt;
}

/** Dibuja el cuadernillo. Si el teclado estaba ahí, sigue en el mismo botón; si ese ya no está, en la pregunta. */
function drawBook() {
  const held = $("book").contains(document.activeElement) && (document.activeElement.dataset.way || "asked");
  const asked = S.asked, q = asked ? asked.question : current();
  const part = partOf(S.id), place = questions(part).findIndex((x) => x.id === S.id);
  const key = asked ? asked.key : q.key, id = asked ? null : q.id;
  const sides = asked || answersOf(q);
  const where = asked
    ? `${t("live")}, ${esc(live.model)}${asInExam() ? "" : ` (${esc(live.notes)}${live.as_in_exam ? "" : `, ${t("otherKnobs")}`})`}`
    : say(`${t(part)}, question ${place + 1} of 100`, `${t(part)}, pregunta ${place + 1} de 100`);
  const list = filtered(), at = list.findIndex((x) => x.id === S.id);
  const buttons = asked
    ? `<button type="button" data-back data-way="back">${t("back")}</button>`
    : `${live && part === "shop" ? `<button type="button" data-live data-way="live">${t("askLive")}</button>` : ""}
       <button type="button" data-way="previous" data-open="${list.at(at < 0 ? -1 : at - 1).id}">${t("previous")}</button>
       <button type="button" data-way="next" data-open="${list[(at + 1) % list.length].id}">${t("next")}</button>`;
  $("book").innerHTML = `
    <header><h2 id="asked" lang="en" tabindex="-1">${esc(asked ? asked.question : q.question)}</h2><span>${where}</span></header>
    ${page("before", sides.before, key, id, place)}${page("after", sides.after, key, id, place)}
    <div class="key"><p>${key ? `${t("key")}: <code>${esc(key.sql)}</code>` : noKey()}</p><nav>${buttons}</nav></div>
    ${tablesOf((!asked && q.tables) || exam.tables)}`;
  if (held) refocus(`#book [data-way="${held}"]`, "#asked");
}

function drawPicks() {
  $("picks").innerHTML = PICKS.map((id) => {
    const q = questions("shop").find((one) => one.id === id), kind = kindOf(q);
    const what = { wr: "wr", rw: "rw" }[kind];
    return `<li><button type="button" data-pick="${id}" ${pressed(!S.asked && id === S.id)}><span lang="en">${esc(q.question)}</span>${what ? ` <small>${t(what === "wr" ? "itFixed" : "itBroke")}</small>` : ""}</button></li>`;
  }).join("");
}

// --- 6. Las notas, y cuánto es suerte ---------------------------------------------------------
function drawReport() {
  const row = (m, stage, how) =>
    `<tr><th><b>${esc(m.name)}</b> ${how}</th>${PARTS.map((p) => (m.scores[stage][p] ? `<td>${m.scores[stage][p][0]}</td>` : `<td class="wait">${t("pending")}</td>`)).join("")}</tr>`;
  const rows = exam.models.map((m) =>
    Object.values(m.scores).some((stage) => Object.values(stage).some(Boolean))
      ? row(m, "before", t("asIs")) + row(m, "shots", t("shots")) + row(m, "after", t("trained"))
      : `<tr><th><b>${esc(m.name)}</b></th><td class="wait" colspan="3">${t("pending")}</td></tr>`,
  );
  $("report").innerHTML = `<table><thead><tr><th>${t("outOf")}</th>${PARTS.map((p) => `<th>${t(p)}</th>`).join("")}</tr></thead>${rows.join("")}</table>`;
}

const maybeLuck = ([, low, high]) => low <= 0 && high >= 0;
/** Con 200 preguntas hay medios puntos: redondearlos diría "resta 0" donde se perdió una pregunta. */
const points = (n) => n.toLocaleString(S.es ? "es-AR" : "en-US", { maximumFractionDigits: 1, signDisplay: "exceptZero" }).replace("-", "−");

/** Un trazo de birome de `low` a `high`, con un punto en lo que se midió y la raya del cero. */
function stroke(where, margin) {
  const [change, low, high] = margin, [from, to] = SCALE;
  const at = (n) => `${(((n - from) / (to - from)) * 100).toFixed(2)}%`;
  const wide = `${(((high - low) / (to - from)) * 100).toFixed(2)}%`;
  return `<div class="stroke"><p><b>${where}</b> <span>${say(`${points(change)}, between ${points(low)} and ${points(high)}`, `${points(change)}, entre ${points(low)} y ${points(high)}`)}</span></p>
    <div class="track" style="--zero:${at(0)}" aria-hidden="true"><i style="left:${at(low)};width:${wide}"></i><i class="dot" style="left:${at(change)}"></i></div>
    <p class="pen">${t(maybeLuck(margin) ? "maybe" : "unlikely")}</p></div>`;
}

function drawLuck() {
  const { before, shots } = model().margins;
  const group = (title, { official, shop }) => `<h3>${t(title)}</h3>${stroke(t("inPublic"), official)}${stroke(t("inShop"), shop)}`;
  $("sureHow").textContent = say(
    `Points out of 100 that the course added to ${model().name}. Each stroke covers where the real change most likely is: if it touches zero, it could be luck.`,
    `Los puntos sobre 100 que el curso le sumó a ${model().name}. Cada trazo cubre dónde es más probable que esté el cambio real: si toca el cero, puede ser suerte.`,
  );
  $("luck").innerHTML = group("againstBefore", before) + (shots.official && shots.shop ? group("againstShots", shots) : "");
}

/** El curso, en una frase. Si no quedó anotado cuánto duró, solo qué fue. */
function course({ course: history }) {
  if (!history) return say("Fine-tuning with QLoRA", "Fine-tuning con QLoRA");
  const { examples, minutes, place } = history, hours = Math.round(minutes / 60);
  const long = minutes < 120 ? say(`${minutes} minutes`, `${minutes} minutos`) : say(`${hours} hours`, `${hours} horas`);
  const where = PLACES[place]?.[S.es ? 1 : 0] || place;
  return say(`${count(examples)} questions, ${long}, ${where}`, `${count(examples)} ejercicios, ${long}, ${where}`);
}

/** Lo que dice la página sin mirar el examen, y el nombre y el curso del que rinde. */
function drawTop() {
  document.title = t("page");
  document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = t(el.dataset.t); });
  document.querySelectorAll("[data-label]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.label)));
  $("lang").textContent = S.es ? "English" : "Español";
  $("lang").lang = S.es ? "en" : "es";
  if (!exam) return;
  $("question").placeholder = questions("shop")[0].question;
  $("fresh").innerHTML = FRESH.map((q) => `<button type="button" lang="en" data-fresh="${esc(q)}">${esc(q)}</button>`).join("");
  const able = exam.models.map((m, i) => [m, i]).filter(([m]) => ready(m));
  $("models").querySelectorAll("button").forEach((one) => one.remove());
  $("models").insertAdjacentHTML("beforeend", able.map(([m, i]) => `<button type="button" data-model="${i}" ${pressed(i === S.model)}>${esc(m.name)}</button>`).join(""));
  $("course").textContent = course(model());
}

// --- 7. El porqué -----------------------------------------------------------------------------
function drawWhy() {
  const [small, big] = [SMALL, BIG].map((name) => exam.models.find((m) => m.name === name).scores);
  const es = S.es ? 1 : 0;
  const marks = (stage) => {
    const [common, hard] = [small[stage].common[0], small[stage].hard[0]];
    return say(`${common} of the 100 common questions and ${hard} of the 100 hard ones`, `${common} de las 100 comunes y ${hard} de las 100 difíciles`);
  };
  const right = (_, who, stage, part) => {
    const got = (who === "small" ? small : big)[stage];
    return part === "public" ? got.common[0] + got.hard[0] : got.shop[0];
  };
  const fill = (text) =>
    esc(text.replace("{shots}", marks("shots")).replace("{after}", marks("after")).replace(/\{(small|big) (\w+) (\w+)\}/g, right));
  // Quien clona el repo y corrige solo al chico no tiene las notas del grande: esa pregunta no sale.
  const bigDone = Object.values(big).flatMap(Object.values).every(Boolean);
  const shown = WHY.filter(({ tell }) => bigDone || !tell.flat().join().includes("{big "));
  $("answers").innerHTML = shown.map(({ ask, tell, see }, i) => {
    const link = see ? `<button type="button" data-pick="${see[0]}">${see[1 + es]}</button>` : "";
    return `<details${S.answers.includes(i) ? " open" : ""}><summary><h3>${esc(ask[es])}</h3></summary><div>${tell.map((text) => `<p>${fill(text[es])}</p>`).join("")}${link}</div></details>`;
  }).join("");
}

function drawAll() {
  drawTop();
  drawSheet();
  if (lost) $("said").textContent = t("noExam");
  if (!exam) return;
  drawBook();
  drawPicks();
  drawReport();
  drawLuck();
  drawWhy();
  if (!live) $("said").innerHTML = t("recordedOnly") + (VIDEO ? ` <a href="${esc(VIDEO)}">${t("watch")}</a>` : "");
}

// --- 8. Preguntar en vivo, y el arranque ------------------------------------------------------
class Refused extends Error {}

async function getAnswer(question, notes) {
  let response;
  try {
    response = await fetch("api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, notes }),
    });
  } catch {
    throw new Refused("offline");
  }
  if (response.ok) return response.json().catch(() => { throw new Refused("offline"); });
  throw new Refused({ 429: "busy", 503: "noRoom" }[response.status] || "offline");
}

/** Pide el "antes" y después el "después". Si mientras tanto se abre otra cosa, se deja de mirar. */
async function askLive(question) {
  if ($("go").disabled) return; // todavía está contestando la anterior
  const turn = ++S.turn;
  const known = questions("shop").find((q) => q.question === question);
  S.asked = { question, key: known?.key || null, before: "writing", after: "waiting" };
  $("go").disabled = true;
  drawBook();
  drawSheet();
  drawPicks();
  show();
  $("status").textContent = t("writing");
  let end = "done";
  for (const side of ["before", "after"]) {
    S.asked[side] = "writing";
    drawBook();
    try {
      const answer = await getAnswer(question, side === "after");
      if (turn !== S.turn) return;
      S.asked[side] = answer;
    } catch (error) {
      if (!(error instanceof Refused)) throw error;
      if (turn !== S.turn) return;
      S.asked.after = "noAnswer";
      S.asked[side] = end = error.message;
      break;
    }
  }
  $("status").textContent = t(end);
  $("go").disabled = false;
  drawBook();
}

/** Abre una pregunta del examen, y suelta la que se estaba contestando en vivo. */
function open(id) {
  S.turn++;
  S.asked = null;
  $("go").disabled = false;
  $("status").textContent = "";
  S.id = id;
  S.part = partOf(id);
  if (!filtered().some((q) => q.id === id)) S.filter = "all";
  drawBook();
  drawSheet();
  drawPicks();
}

/** Lleva la vista al cuadernillo, y con ella el teclado y el lector de pantalla. Si entra entero, la
    página se mueve lo justo: en una pantalla grande la hoja queda a la vista. */
function show() {
  $("asked").focus({ preventScroll: true });
  const book = $("book"), style = getComputedStyle(book);
  const room = innerHeight - parseFloat(style.scrollMarginTop) - parseFloat(style.scrollMarginBottom);
  book.scrollIntoView({ block: book.offsetHeight <= room ? "nearest" : "start", behavior: CALM.matches ? "auto" : "smooth" });
}

/** Al redibujar se pierde el botón apretado: se busca el nuevo para que el teclado siga ahí. */
const refocus = (...selectors) => selectors.map((one) => document.querySelector(one)).find(Boolean)?.focus({ preventScroll: true });

const ACTIONS = {
  open(button) {
    open(button.dataset.open);
    if ("go" in button.dataset) show();
    else refocus(`#book [data-way="${button.dataset.way}"]`);
  },
  pick(button) {
    if (button.closest(".why")) S.model = exam.models.findIndex((m) => m.name === SMALL); // el porqué habla de él
    open(button.dataset.pick);
    drawAll();
    show();
  },
  live() { askLive(current().question); },
  back() { open(S.id); refocus("#asked"); },
  fresh(button) {
    if (!$("go").disabled) $("question").value = button.dataset.fresh;
    askLive(button.dataset.fresh);
  },
  model(button) {
    S.model = Number(button.dataset.model);
    S.filter = "all";
    drawAll();
    passAgain();
    refocus(`[data-model="${S.model}"]`);
  },
  part(button) {
    S.part = button.dataset.part;
    S.filter = "all";
    drawSheet();
    drawBook(); // "siguiente" es la de esta solapa
    passAgain();
    refocus(`[data-part="${S.part}"]`);
  },
  filter(button) {
    S.filter = S.filter === button.dataset.filter ? "all" : button.dataset.filter;
    if (!filtered().some((q) => q.id === S.id)) open(filtered()[0].id);
    else {
      drawSheet();
      drawBook(); // "siguiente" es la próxima resaltada
    }
    refocus(`[data-filter="${button.dataset.filter}"]`);
  },
};

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button || !exam) return;
  const action = Object.keys(ACTIONS).find((name) => name in button.dataset);
  if (action) ACTIONS[action](button);
});

/** La página anuncia su idioma enseguida: la barra del portfolio lo mira, y el examen puede tardar. */
function speak(lang) {
  S.es = lang === "es";
  document.documentElement.lang = S.es ? "es" : "en";
}
function chooseLanguage(lang) {
  speak(lang);
  try { localStorage.setItem(LANG_KEY, lang); } catch { /* sin permiso para guardar: no pasa nada */ }
  drawAll();
}
$("lang").addEventListener("click", () => chooseLanguage(S.es ? "en" : "es"));
addEventListener("demo:lang", (event) => chooseLanguage(event.detail)); // la barra del portfolio
NARROW.addEventListener("change", () => { // al girar la tablet: de los tres cuadros a uno, o al revés
  if (!exam) return drawSheet();
  if (!S.asked) S.part = partOf(S.id);
  if (!filtered().length) S.filter = "all";
  drawSheet();
  drawBook();
});

$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (question && live) askLive(question);
});

// `toggle` no sube por el árbol: se escucha en el camino de bajada.
$("book").addEventListener("toggle", (event) => { S.tables = event.target.open; }, true);
$("answers").addEventListener("toggle", () => {
  S.answers = [...$("answers").children].flatMap((one, i) => (one.open ? [i] : []));
}, true);

// En la hoja, las flechas pasan de una pregunta a la de al lado, también de cuadro a cuadro (Tab saltea las trescientas).
$("exam").addEventListener("keydown", (event) => {
  const way = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[event.key];
  const cell = event.target.closest(".cell");
  if (!way || !cell) return;
  event.preventDefault();
  const grid = Array.from({ length: ROWS }, (_, r) =>
    [...document.querySelectorAll(`.part:not([hidden]) .row:nth-child(${r + 1})`)].flatMap((row) => [...row.children]));
  const r = grid.findIndex((row) => row.includes(cell));
  grid[r + way[0]]?.[grid[r].indexOf(cell) + way[1]]?.focus();
});

async function start() {
  let lang = new URLSearchParams(location.search).get("lang"); // los links del portfolio lo piden
  try { lang ??= localStorage.getItem(LANG_KEY); } catch { /* sin permiso para leer: en inglés */ }
  speak(lang);
  drawAll(); // la hoja sin corregir, mientras llega el examen
  try {
    const response = await fetch("exam.json");
    if (!response.ok) throw new Error(response.status);
    exam = await response.json();
  } catch {
    lost = true;
    return drawAll();
  }
  // Si no hay modelo atrás (la página sola, o serve.py --recorded), queda lo grabado.
  live = VIDEO ? null : await fetch("api/live").then((r) => (r.ok ? r.json() : null)).catch(() => null);
  $("ask").hidden = !live;
  if (live) $("question").maxLength = live.max_question;
  document.documentElement.dataset.ready = "";
  drawAll();
  pass(ROWS, 900);
}
start();
