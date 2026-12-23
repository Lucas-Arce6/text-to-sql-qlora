# Etapa 1: el modelo tal cual viene y el examen (plan de implementación)

> **Para agentes:** usar superpowers:executing-plans (ejecución nativa, como en los proyectos
> anteriores) tarea por tarea. Los pasos usan casillas (`- [x]`) para seguir el avance.

**Objetivo:** Qwen3-1.7B contestando en la RTX 2060, los ejemplos filtrados y repartidos, los dos
exámenes cerrados, el corrector que corre las consultas y la nota del "antes", sin y con ejemplos
resueltos en la pregunta.

**Arquitectura:** paquete `text2sql/` con piezas chicas. `sandbox` corre consultas ajenas sin
peligro; `grading` compara resultados; `data` filtra y reparte; `shop` inventa la tienda; `prompt`
arma el pedido y rescata la consulta; `model` carga y pregunta; `exams` lee y guarda; `report` hace
la tabla. Responder (GPU) y corregir (sin GPU) son programas separados, para que en la etapa 3 el
grande rinda en Colab y se corrija acá.

**Stack:** Python 3.13, PyTorch 2.15.0+cu132, transformers 5.27.1, bitsandbytes 0.51.0, accelerate
1.16.0, pyarrow 26.0.1, SQLite 3.50.4 (el de Python), pytest 9.2.0, ruff 0.17.6. peft, trl y
datasets ya están instalados para la etapa 2.

**Spec:** `proyectos/p05_sql/docs/diseno.md`

## Medido antes del plan (22/12)
- Todo el conjunto, filtrado en 4 s con 6 procesos: sirven **3.071 de 5.851** del examen (1.487
  difíciles) y **51.993 de 100.000** del estudio (25.605 difíciles). Casi sin preguntas repetidas.
  Al implementarlo quedaron **2.983** y **50.884**: se sacaron también las que dependen de la fecha de
  hoy y las que tienen un empate.
- Qwen3-1.7B en 4 bits: carga en 9 s, ocupa 1,35 GB; 32 preguntas a la vez, 128 fichas cada una, en
  11 s con un pico de 2,1 GB. Tiende a explicar después de la consulta.
- **pyarrow 27.0.0 no carga:** salió el 21/12 y Smart App Control (la protección de Windows contra
  archivos sin reputación) lo bloquea. La 26.0.1 pasa. Va fija; la protección no se toca.
- **transformers baja y corre código de Hugging Face sin avisar** (los "kernels", aceleradores
  opcionales) al cargar un modelo. Va apagado (`use_kernels=False`): nada de código que no elegimos.

## Restricciones globales
- Todo dentro de `proyectos/p05_sql/`; nada importa de otros proyectos.
- Versiones fijas en `requirements.txt`; modelo y ejemplos fijos por commit: Qwen3-1.7B
  `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`, gretel `740ab236e64503fba51be1101df7a1be83bf455d`.
- Los exámenes se cierran (commit) **antes** de que un modelo los conteste. Los ajustes del pedido se
  prueban en el simulacro, nunca en los exámenes.
- fp16, nunca bf16. Sin azar al contestar (`do_sample=False`), "pensar" apagado.
- Perillas en dataclasses `ModelConfig` y `PromptConfig`, con `--set campo=valor`.
- Pilas filtradas en `data/p05/`, respuestas y notas en `runs/p05/` (fuera de git). Exámenes en
  `proyectos/p05_sql/exams/` (en git). Resumen en `experimentos/p05_antes.md`.
- Tests `tests/test_p05_<tema>.py` en CPU, sin internet y sin el modelo; todo el P5 en menos de un
  minuto. El taller entero tiene que seguir pasando.
- Código en inglés; comentarios y mensajes en castellano. El pedido al modelo y los exámenes, en
  inglés.

## Lo que más puede fallar sin que lo note una tarea (Review Focus)
1. **La consulta trae explicación, cercas o dos consultas:** se rescata la primera consulta entera
   y no se castiga por la forma (tarea 4, `test_extract_*`).
2. **Una consulta que se queda girando o pide gigas:** se corta en 2 s y con tope de tamaño, y
   cuenta como "no corre" (tarea 1, `test_endless_query_is_stopped`, `test_huge_value_is_refused`).
3. **Empates en "los 3 que más…":** la referencia y la respuesta pueden elegir distinto y estar bien
   las dos. Esas preguntas se descartan del examen oficial y no existen en la tienda (tarea 5,
   `test_shop_questions_have_no_ties`).
4. **`1`, `1.0` y `0.30000000000000004`:** son el mismo número para el corrector (tarea 2,
   `test_numbers_match_by_value`).
5. **Texto con comillas o tildes en la base:** el pedido y las filas de muestra lo respetan (tarea
   4, `test_sample_rows_keep_accents_and_quotes`).

## Tareas

### Tarea 1: el guardián (`text2sql/sandbox.py`)
**Archivos:** crear `text2sql/__init__.py`, `text2sql/sandbox.py`, `conftest.py`, `pyproject.toml`,
`requirements.txt`, `LICENSE`, `.gitignore`, `README.md`; test `tests/test_p05_sandbox.py`.

**Produce:** `Limits(seconds=2.0, max_rows=5000, max_bytes=1_000_000)`;
`Table(columns: tuple[str, ...], rows: list[tuple])`;
`build_database(script: str, limits=Limits()) -> sqlite3.Connection` (en memoria);
`run_query(con, sql, limits=Limits()) -> Table`; `QueryError(Exception)` con mensaje en criollo.

- [x] Tests que fallan: `test_reads_rows_and_column_names`; `test_only_reading_is_allowed`
  (parametrizado con `DELETE`, `UPDATE`, `INSERT`, `DROP`, `CREATE`, `ATTACH`, `PRAGMA`: `QueryError`
  y la base queda igual); `test_two_queries_are_refused`; `test_endless_query_is_stopped` (CTE
  recursiva sin fin, menos de 1 s con `Limits(seconds=0.2)`); `test_huge_value_is_refused`
  (`zeroblob(1e9)`); `test_too_many_rows_is_refused`.
- [x] Implementar con `set_authorizer` (solo SELECT, READ, FUNCTION y RECURSIVE),
  `set_progress_handler` y `setlimit(SQLITE_LIMIT_LENGTH)`. El guardián se pone y se saca en cada
  consulta: la base se arma antes.
- [x] Tests en verde y commit.

### Tarea 2: el corrector (`text2sql/grading.py`)
**Usa:** `run_query`, `Table`, `QueryError`.

**Produce:** `Verdict(kind, strict, detail)` con `kind` en `"right" | "wrong_result" |
"does_not_run" | "no_query"` y `right -> bool`; `same_result(expected: Table, got: Table, ordered:
bool, strict: bool) -> bool`; `is_ordered(sql) -> bool` (ORDER BY en el nivel de afuera);
`grade(database: str, expected_sql: str, answer_sql: str | None) -> Verdict`.

- [x] Tests que fallan: `test_same_rows_in_another_order_is_right`;
  `test_order_counts_when_the_reference_orders`; `test_order_inside_a_subquery_does_not_count`;
  `test_extra_or_swapped_columns_are_right_but_not_strict`; `test_missing_column_is_wrong`;
  `test_repeated_rows_count`; `test_numbers_match_by_value` (9 cifras significativas);
  `test_columns_must_match_row_by_row` (mismos valores, mal emparejados: mal);
  `test_no_query_and_broken_query_have_their_own_kind`.
- [x] Implementar. Para la nota principal: por cada columna de la referencia, las columnas
  candidatas de la respuesta con los mismos valores, y probar emparejamientos hasta que las filas
  coincidan enteras.
- [x] Tests en verde y commit.

### Tarea 3: los ejemplos (`text2sql/data.py`, `get_data.py`)
**Produce:** `Example(id: str, database: str, question: str, sql: str, hard: bool)`;
`is_hard(sql) -> bool` (JOIN, GROUP BY, OVER, UNION/EXCEPT/INTERSECT o más de un SELECT);
`why_unusable(database, sql) -> str | None`; `split_study(examples, exam, seed=0, rehearsal=500)
-> (study, rehearsal)`; `save_jsonl` / `load_jsonl`. `get_data.py` escribe
`data/p05/{study,rehearsal,exam_pool}.jsonl` e imprime cuántos quedaron y por qué salió el resto.

- [x] Tests que fallan: un caso por cada motivo de descarte; `test_is_hard`;
  `test_study_never_repeats_exam_questions_or_databases` (sin distinguir mayúsculas ni espacios);
  `test_same_seed_same_split`; ida y vuelta del JSONL con tildes.
- [x] Implementar, correr `get_data.py`, commit.

### Tarea 4: preguntarle (`text2sql/prompt.py`, `text2sql/model.py`, `ask.py`)
**Produce:** `PromptConfig(sample_rows=3, shots=0)`; `describe_database(con, sample_rows) -> str`;
`build_messages(database, question, config) -> list[dict]`; `extract_sql(text) -> str | None`;
`ModelConfig(name, revision, four_bit=True, batch_tokens=14_000, max_new_tokens=256, thinking=False)`;
`load_model(config) -> (model, tokenizer)`; `answer(model, tokenizer, conversations, config) ->
list[str]`. `ask.py "pregunta"` contesta sobre la tienda y muestra la tabla.

- [x] Tests que fallan: `test_extract_from_fence`, `test_extract_without_fence`,
  `test_extract_ignores_explanation_after_the_query`, `test_extract_takes_the_first_query`,
  `test_extract_nothing`, `test_extract_after_thinking`; `test_describe_shows_tables_and_3_rows`;
  `test_sample_rows_keep_accents_and_quotes`; `test_shots_come_before_the_question`;
  `test_shots_are_not_in_the_exams`; `answer` conserva el orden aunque arme tandas por largo (con un
  modelo de mentira).
- [x] Implementar. Los 3 casos resueltos salen del estudio, revisados, en `exams/shots.jsonl`.
- [x] Commit.

### Tarea 5: la tienda y su examen (`text2sql/shop.py`, `exams/shop.jsonl`)
**Produce:** `shop_script(seed=0) -> str` (CREATE + INSERT de `customers`, `products`, `orders`,
`order_items`; todo 2025, unos 60 clientes, 16 productos, 400 pedidos).

- [x] Tests que fallan: `test_same_seed_same_shop`; `test_every_item_points_to_a_real_order`;
  `test_shop_exam_has_50_easy_and_50_hard`; `test_shop_references_run_and_return_something`;
  `test_shop_questions_have_no_ties` (con LIMIT, el que sigue afuera no empata con el último de
  adentro).
- [x] Implementar y escribir las 100 preguntas con su consulta. Commit.

### Tarea 6: el examen oficial (`exams/official.jsonl`, `exams/discarded.jsonl`, `exams/README.md`)
- [x] Escribir el criterio en `exams/README.md` antes de revisar.
- [x] Sortear con semilla fija 100 lugares de todas y 100 de las difíciles, sin repetir; revisar una
  por una; las descartadas van a `discarded.jsonl` con su motivo y se reponen siguiendo el mismo
  sorteo.
- [x] Tests: 200 preguntas, 100 y 100, sin repetidas, todas corren, ninguna está en el estudio.
- [x] Commit que **cierra** los dos exámenes.

### Tarea 7: responder, corregir y la tabla (`answer_exam.py`, `grade_exam.py`, `text2sql/report.py`)
**Produce:** `answer_exam.py NOMBRE --exam official|shop|rehearsal --set shots=3` →
`runs/p05/answers/NOMBRE-EXAMEN.json` (con la ficha del modelo y del pedido); `grade_exam.py
NOMBRE [NOMBRE...]` → la tabla por parte; `paired_margin(a: list[bool], b: list[bool], seed=0) ->
(diferencia, desde, hasta)` en puntos de 100, sorteando preguntas con reposición.

- [x] Tests que fallan: iguales da 0 y margen 0; el margen contiene la diferencia; listas de distinto
  largo dan error; la tabla separa comunes, difíciles y tienda; un archivo a medias se rechaza.
- [x] Implementar. Mirar el simulacro y dejar fijo el pedido. **Recién ahí** contestar los exámenes,
  con 0 y con 3 casos resueltos.
- [x] `experimentos/p05_antes.md` con la tabla y los errores típicos. Commit.

### Tarea 8: cierre
- [x] Todo el taller en verde, `ruff` limpio, revisión del agente `revisor`, botones en
  `.vscode/launch.json`, tour en `docs/tour-etapa-1.md`, perillas medidas en el simulacro.
- [x] Exportar a `publico/text-to-sql-qlora`, rama `etapa-1`, PR con la revisión como comentario.
