# Etapa 4: la página del antes y después (plan de implementación)

> **Para agentes:** usar superpowers:executing-plans (ejecución nativa, como en las etapas anteriores) tarea
> por tarea, con tests primero. Los pasos usan casillas (`- [x]`) para seguir el avance.

**Objetivo:** una página donde le preguntás algo a la base del café y ves lo que contesta el modelo antes y
después del curso, y donde se recorre el examen entero, con lo que mejoró y lo que empeoró.

**Arquitectura:** `serve.py` carga un solo modelo y levanta FastAPI. Para el "antes" le apaga los post-its y
para el "después" se los prende. El examen no se rinde de nuevo: `record_exam.py` corrige las planillas ya
guardadas y deja un archivo (`exam.json`) que la página lee, con o sin modelo atrás.

**Stack:** FastAPI 0.166.0 y uvicorn 0.56.0 (los del P4, ya instalados); HTML, CSS y JS a mano.

**Spec:** `proyectos/p05_sql/docs/diseno.md` (secciones "La página", "La demo online" y "Dirección visual").

## Lo que eligió Lucas (24/12)
Vio tres maquetas (`docs/maquetas/index.html`) y eligió **la mezcla**: el cuadernillo de la A, con la grilla
de las 100 preguntas de la B abajo. Se adelanta todo lo que no depende de las notas del grande; la etapa 3
sigue en su hilo.

## Decisiones técnicas
- **Un pedido por respuesta.** La página pide el "antes" y después el "después" (`/api/ask`, con `notes`
  apagado o prendido). Cada hoja se llena apenas está, sin inventar un formato de respuestas en cadena.
- **De a uno en la placa.** Apagar los post-its cambia el modelo para todos: si dos pedidos se cruzan, uno
  puede contestar con los post-its del otro. Un candado los pone en fila, y con más de 4 esperando se avisa
  "ocupado" (429).
- **El grande entra sin tocar código:** cuando estén sus planillas, se corre `record_exam.py` de nuevo. Lo
  que falta se muestra como pendiente.
- **En vivo no hay birome** salvo que la pregunta sea del examen: sin la respuesta correcta nadie puede
  corregir, y la página lo dice.
- **También las 200 del oficial.** La grilla tiene tres solapas de 100 (café, comunes y difíciles): es el
  mismo dibujo y muestra dónde el curso sirvió más.
- **El paquete para Colab no lleva la página:** allá no hay FastAPI y sus tests fallarían.
- La app vive en `text2sql/app/` y no en `app/`: ese nombre ya lo usa el P2 y los tests corren juntos.

## Restricciones globales
- fp16, `use_kernels=False`, castellano en comentarios, nombres de código en inglés, tests en CPU y sin
  internet, `test_p05_<tema>.py`.
- La página en inglés con botón a castellano; las preguntas siempre en inglés.
- Papel claro, letra de máquina para las consultas, ✓ y ✗ (no solo color), sin degradés ni neón.
- Las respuestas grabadas se rotulan como grabadas; las del grande, pendientes hasta que existan.
- Escucha solo en `127.0.0.1`.
- No se tocan `PROGRESO.md`, `ROADMAP.md` ni el README hasta que cierre la etapa 3 (los edita su hilo).

## Lo que más puede fallar sin que lo note una tarea (Review Focus)
1. **Dos personas preguntan a la vez:** cada respuesta sale con los post-its que pidió (tarea 1).
2. **La consulta devuelve algo que JSON no sabe escribir** (un infinito, bytes, un entero enorme): la
   página lo muestra como texto (tarea 1).
3. **La consulta devuelve miles de filas:** se mandan las primeras 20 y el total (tarea 1).
4. **La pregunta o la respuesta traen HTML:** se ve escrito, no se ejecuta (tarea 4).
5. **Una planilla rendida con otra hoja:** `record_exam.py` corta, porque no se puede comparar (tarea 2).

## Tareas

### Tarea 1: contestar antes y después (`text2sql/live.py`, `text2sql/config.py`)
**Produce:** `AppConfig(max_question=300, visitors=4, shown_rows=20)`;
`shown(database: str, sql: str | None, most: int) -> dict`, lo que ve la página de una consulta:
`{"columns", "rows", "total"}` o `{"error": {"reason", "message"}}`, con `reason` = `no_query`,
`not_allowed`, `too_slow`, `too_big` o `sqlite`;
`class Student(model, tokenizer, config: ModelConfig, prompt: PromptConfig)` con
`write(database: str, question: str, notes: bool) -> str | None` (la consulta).

- [x] Tests que fallan (`tests/test_p05_live.py`): `test_muestra_las_primeras_filas_y_el_total`;
  `test_lo_que_json_no_sabe_escribir_va_como_texto` (`9e999`, `x'00ff'`, `9007199254740993`);
  `test_cada_error_dice_su_motivo`; `test_con_y_sin_post_its`;
  `test_dos_a_la_vez_no_se_mezclan` (hilos con un modelo de mentira que anota qué tenía puesto).
- [x] Implementar, tests en verde, commit.

### Tarea 2: el examen para la página (`text2sql/recorded.py`, `record_exam.py`)
**Produce:** `Entrant(name, before, shots, after)`; `exam_page(entrants, folder: Path) -> dict` con
`models` (nombre, curso, notas por parte y rangos; `null` lo que falta), `parts` (tres, de 100 preguntas:
`id`, `question`, `key`, `answers` por modelo, y `database` si no es la del café) y `tables` (las cuatro del
café con sus 3 primeras filas). `record_exam.py` lo guarda en `text2sql/app/static/exam.json`.

- [x] Tests que fallan (`tests/test_p05_recorded.py`): `test_las_notas_son_las_de_la_planilla`;
  `test_lo_que_falta_queda_pendiente` (sin planillas y con el antes solo);
  `test_otra_hoja_no_se_compara`; `test_el_archivo_del_repo_tiene_las_notas_publicadas` (80, 71 y 52;
  94, 89 y 62; arregla 26 y rompe 16).
- [x] Implementar, generar `exam.json` con las planillas reales, commit.

### Tarea 3: el servidor (`text2sql/app/main.py`, `serve.py`)
**Produce:** `create_app(student: Student | None, config: AppConfig) -> FastAPI` con `GET /api/live`
(`{"model", "max_question"}`, 404 si no hay modelo) y `POST /api/ask`
(`{"question", "notes"}` → `{"sql", "seconds", "verdict"}` y lo de `shown`; `verdict` es `null` si la
pregunta no es del examen). `serve.py`: `--set`, `--port`, `--no-browser` y `--recorded` (sin modelo).
De fábrica usa los post-its de `checkpoints/p05/quince-mil`.

- [x] Tests que fallan (`tests/test_p05_app.py`): página y `exam.json` servidos; responde con y sin
  post-its; pregunta vacía o de más de 300 letras, 422; cinco a la vez, 429; una del examen viene corregida;
  sin memoria en la placa, 503; sin modelo, 404. (`tests/test_p05_serve.py`): sin post-its o con el puerto
  ocupado avisa y no carga nada; `--recorded` no carga el modelo.
- [x] `requirements.txt`, `colab/pack.py` sin la página y su test, `launch.json`. Tests en verde, commit.

### Tarea 4: la página (`text2sql/app/static/`: `index.html`, `styles.css`, `app.js`)
**Produce:** la mezcla. Arriba, tapa, cuadro para preguntar y cuadernillo; abajo, la grilla con solapas y
filtros (tocar un número lo abre en el cuadernillo, y Anterior y Siguiente recorren lo filtrado), las notas,
cuánto es suerte y las tablas de la base.

- [x] Probarla en el navegador, en 1280, 720 y 390 de ancho y en los dos idiomas: las 300 preguntas sin
  textos rotos ni desborde; HTML en la pregunta; sin modelo; ocupado; servidor apagado a mitad.
- [x] Commit.

### Tarea 5: con el modelo de verdad
- [x] En la 2060: memoria, segundos por respuesta, y las 100 del café en vivo contra las grabadas (de a una
  en vez de en tanda puede cambiar alguna).
- [x] Revisión del agente `revisor`, arreglos, `docs/tour-etapa-4.md`, commit.

### Tarea 6: lista para tener un link (`build_page.py`, `.github/workflows/`)
Lucas pidió (24/12) menos estudio y más implementación: esto se adelanta de la etapa 5, sin publicar nada.

- [x] Tests que fallan (`tests/test_p05_page.py`): lleva todo lo que la página pide, la vista previa mide
  1200 × 630, no pisa una carpeta con cosas, se arma sin instalar nada y no se publica con el repo privado.
- [x] `build_page.py --site <dirección>`: la página fija, con el video y las etiquetas para compartir.
- [x] `docs/media/`: el modelo contestando en vivo (`live.mp4`, y `live.gif` para el README) y `preview.png`.
- [x] `tests.yml` y `page.yml`: corren recién cuando se suban al repo del proyecto.

### Tarea 7: cuando cierre la etapa 3
- [x] `record_exam.py` con las planillas del grande; revisar la tabla y el texto de "cuánto es suerte".
- [x] Volver a grabar el video, que mostraba al grande como "Pending". La vista previa no cambió.
- [x] Lo que cambió con el grande: una pregunta más en el porqué (entrenar uno chico o usar uno grande), y
  la comparación contra los 3 ejemplos también en el café, que es donde el curso le resta.
- [x] README.
- [ ] Exportar al repo `text-to-sql-qlora`, rama `etapa-4`, y PR: con el OK de Lucas, después del de la etapa 3.
- [x] Perillas y chequeo: sin hacer, los sacó Lucas.
