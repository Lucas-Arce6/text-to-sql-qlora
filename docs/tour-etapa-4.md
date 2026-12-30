# Tour de la etapa 4: la página del antes y después

Una ficha por pieza. Sin fórmulas: qué hace, qué recibe y devuelve, qué perilla la controla y qué
síntoma da si anda mal.

**La idea de la etapa:** hasta acá el antes y el después eran una tabla de notas. La página los muestra:
una pregunta, dos respuestas y la corrección en birome. Y como a la izquierda y a la derecha contesta **el mismo
modelo**, se ve dónde está lo aprendido: en la carpeta de los post-its. Sin ella, el modelo es el de antes.

## 1. El alumno (`Student`, en `text2sql/live.py`)
- **Qué hace:** hay un solo modelo en la placa, como una persona con anteojos. Para la hoja de la izquierda
  se los saca (apaga los post-its), contesta y se los vuelve a poner. Para la de la derecha contesta con
  ellos puestos. Atiende de a uno: si se los sacara para vos mientras le contesta a otro, el otro recibiría
  la respuesta equivocada.
- **Recibe → devuelve:** la base, la pregunta y si van los post-its → la consulta que escribió y cuánto
  tardó.
- **Perilla** (`adapter`): qué carpeta de post-its se le pega.
- **Síntoma si anda mal:** las dos hojas siempre iguales (los post-its no se apagan), o "En … no hay
  post-its" (la carpeta no está).

## 2. Lo que se ve de una consulta (`text2sql/shown.py`)
- **Qué hace:** corre la consulta con el guardián de la etapa 1 y prepara la tabla para mandarla a la
  página. Es el mozo que trae la muestra y no la olla: las primeras filas, y cuántas había en total.
- **Recibe → devuelve:** una base y una consulta → las columnas, las primeras filas y el total, o por qué no
  se pudo.
- **Perilla** (`shown_rows`, 20): cuántas filas viajan. La hoja muestra cuatro.
- **Síntoma si anda mal:** "Blocked: a query here can only read": el modelo quiso escribir en la base y el
  guardián no lo dejó. Es lo que tiene que pasar.

## 3. El examen guardado (`record_exam.py` y `text2sql/recorded.py`)
- **Qué hace:** es la caja de los exámenes viejos, ya corregidos. Toma las planillas que llenó cada modelo,
  las pasa por el corrector de siempre y guarda todo en un archivo (`exam.json`). La página lo abre sin el
  modelo, y por eso ahí dice "recorded answers".
- **Recibe → devuelve:** las planillas de `runs/p05/answers/` → `text2sql/app/static/exam.json`.
- **Perilla:** ninguna. Se corre de nuevo cuando rinde otro modelo, y sus notas aparecen solas.
- **Síntoma si anda mal:** "rindió con otra hoja": esa planilla se llenó con otro pedido y no se puede
  comparar. O una nota en "Pending" que ya debería estar: falta correrlo.

## 4. El mostrador (`text2sql/app/main.py` y `serve.py`)
- **Qué hace:** recibe los pedidos de la página, frena los que vienen mal (una pregunta vacía o larguísima)
  y le pasa los demás al alumno. Si la pregunta es una del examen, la respuesta vuelve corregida. Si es
  nueva, vuelve sin nota: nadie tiene la respuesta correcta para comparar.
- **Recibe → devuelve:** la pregunta y con o sin post-its → la consulta, su tabla y la nota si la hay.
- **Perillas:** `visitors` (4), cuántos pueden estar preguntando a la vez, y `max_question` (300 letras).
- **Síntoma si anda mal:** "Other people are asking right now" (se llenó la fila), "The graphics card ran
  out of memory" (otro programa está usando la placa) o "The page lost the model" (se cerró `serve.py`).

## 5. La página (`text2sql/app/static/`)
- **Qué hace:** muestra el examen entero en una sola hoja: las 300 preguntas, cada una con su tilde o su cruz.
  Una regla baja por la hoja, y es la línea entre dos momentos: arriba está cómo le fue al modelo después del
  curso, abajo cómo le había ido antes. Lo que cambió queda pintado, en verde lo que el curso arregló y en rosa
  lo que rompió. Tocar una pregunta abre el cuadernillo, con las dos respuestas y la corrección en birome. Esa
  nota sale de comparar los dos resultados: nadie la escribió a mano. Al final, el boletín y cuánto de la
  mejora puede ser suerte.
- **Recibe → devuelve:** `exam.json` y lo que contesta el mostrador → lo que ves.
- **Perillas:** la regla, los cuatro filtros, el botón de idioma, y arriba el nombre del modelo, para ver el examen
  del chico o el del grande. En vivo contesta solo el chico, que es el que entra en tu placa. Las preguntas quedan en inglés, que es lo que aprendió el modelo.
- **Síntoma si anda mal:** "The exam did not load": falta `exam.json`.

## 6. La versión para publicar (`build_page.py`)
- **Qué hace:** es la vidriera del local cuando el cocinero no está. Copia la página a una carpeta con las
  respuestas ya grabadas, y en lugar del cuadro para preguntar deja un link a un video del modelo contestando.
  También le agrega la tarjeta que muestra LinkedIn cuando alguien comparte el link.
- **Recibe → devuelve:** la dirección donde va a quedar → la carpeta `build/page`, lista para GitHub Pages.
- **Perilla** (`--site`): esa dirección. Si está mal, la tarjeta sale sin imagen.
- **Síntoma si anda mal:** "falta … live.mp4" (no está la grabación) o "ya tiene cosas" (la carpeta no está
  vacía, y no la pisa).

## Lo medido en tu compu
Las 100 del café, preguntadas en vivo de a una con `serve.py` (24/12/2026):

| | Tarda (la del medio) | Consultas idénticas a las grabadas | Bien en vivo | Bien en el examen |
|---|---|---|---|---|
| Antes del curso | 2,3 segundos | 94 de 100 | 51 | 52 |
| Después del curso | 4,6 segundos | 100 de 100 | 62 | 62 |

- **Ocupa** unos 2,4 GB de la placa, con los dos momentos en una sola copia.
- **Por qué cambian seis:** en el examen se contestó en tandas y en vivo se contesta de a una. Eso mueve los
  últimos decimales de las cuentas, y donde el modelo dudaba entre dos palabras puede elegir la otra. Solo una
  cambió de nota (la 77, que en vivo sale mal).
- **Por qué el "después" tarda más:** los post-its son cuentas de más en cada palabra. Escribir la misma
  consulta lleva 0,9 segundos sin ellos y 1,5 con ellos.

## Para probar vos
En VS Code, Ejecutar y depurar (F5):
- **SQL: la página**: se abre sola. Preguntale algo y mirá las dos hojas.
- **SQL: la página con perillas**: pregunta qué escribir después del programa. Tres para ver:
  - `--set adapter=checkpoints/p05/pocos-10-veces`: otra carpeta de post-its, la del curso que memorizó. La
    hoja de la izquierda no cambia nunca, y la de la derecha sí. Ahí está lo aprendido.
  - `--set shots=3`: el modelo ve tres casos resueltos antes de contestar. Ahora mejora la izquierda.
  - `--recorded`: solo el examen, sin prender la placa.
