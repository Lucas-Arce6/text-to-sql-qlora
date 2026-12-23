# Tour de la etapa 1: el modelo como viene y el examen

Una ficha por pieza. Sin fórmulas: qué hace, qué recibe y devuelve, qué perilla la controla y qué
síntoma da si anda mal.

**La idea de la etapa:** contratamos a alguien que habla inglés perfecto y sabe un poco de todo (un
LLM que ya viene entrenado) para un puesto: pasar preguntas a SQL. Antes de mandarlo a un curso hay
que tomarle una prueba de ingreso. Sin esa nota, después no se puede decir cuánto aprendió. Esta
etapa arma la prueba, el corrector y la nota del "antes". Todavía no se entrena nada.

| Nota sobre 100: responde la pregunta | Comunes | Difíciles | La tienda |
|---|---|---|---|
| Tal como viene | 80 | 71 | 52 |
| Con 3 casos resueltos a la vista | 86 | 79 | 54 |
| Después del curso (etapa 2) | ¿? | ¿? | ¿? |

**Cómo se lee:** ya sabe bastante SQL, y ver tres ejemplos lo ayuda un poco. Pero en la tienda, con
cuatro tablas encadenadas y 400 pedidos, le erra a la mitad. Ahí es donde el curso tiene que rendir.

## 1. Los ejemplos y las tres pilas (`text2sql/data.py` y `get_data.py`)
- **Qué hace:** baja un libro de ejercicios (106.000: una base chiquita, una pregunta en inglés y su
  consulta), saca los que no sirven y reparte el resto en las tres pilas de siempre: **estudio**
  (46.592), **simulacro** (500) y **candidatas al examen** (2.983). Es preparar un curso con un libro
  usado: hay ejercicios sin solución, con dos, o cuya respuesta cambia según el día.
- **Recibe → devuelve:** la dirección del conjunto en Hugging Face → `data/p05/*.jsonl`, un ejercicio
  por renglón, y la cuenta de por qué salió cada uno.
- **Perillas** (`DataConfig`): `rehearsal` (cuántos van al simulacro) y `seed`.
- **Síntoma si anda mal:** una nota del "después" demasiado buena. Lo primero que hay que sospechar es
  que estudió con el examen. Un test mira que el estudio no repita ninguna pregunta ni ninguna tabla
  del examen.

## 2. El guardián (`text2sql/sandbox.py`)
- **Qué hace:** corre las consultas que escribe el modelo sin confiar en ellas. Es el mostrador de un
  archivo: podés pedir que te lean algo, pero no pasás del otro lado, y si tardás demasiado te
  cortan. Solo deja leer, de a una consulta.
- **Recibe → devuelve:** la base y una consulta → la tabla, o el motivo por el que no se pudo
  (no permitido, muy lenta, muy grande, error de SQL).
- **Perillas** (`Limits`): `seconds` (2), `max_rows` (5.000), `max_bytes` y `max_total` (cuánto puede
  pesar un valor, y el resultado entero).
- **Síntoma si anda mal:** el programa se cuelga corrigiendo (una consulta sin fin) o la base aparece
  cambiada. Hay tests que intentan borrar, crear, abrir otra base y quedarse girando.

## 3. El corrector (`text2sql/grading.py`)
- **Qué hace:** corre la consulta del modelo y la correcta, y compara **lo que devuelven**, no cómo
  están escritas. Es corregir una cuenta mirando el resultado y no la letra. Da dos notas: *responde
  la pregunta* (están las columnas correctas, aunque venga alguna de más o en otro orden) y la
  *estricta* (idéntica). La distancia entre las dos es estilo, no saber.
- **Recibe → devuelve:** la base, la consulta correcta y la del modelo → bien, corre pero da otra
  cosa, no corre, o no escribió una consulta.
- **Perilla:** ninguna a propósito: la vara tiene que ser la misma para todos.
- **Síntoma si anda mal:** marca mal algo que a ojo está bien. Pasa sobre todo con los empates ("los 3
  que más vendieron", y el tercero empata con el cuarto): por eso esas preguntas se detectan y se
  sacan.

## 4. Los dos exámenes (`exams/`)
- **Qué hace:** son la vara de todo el proyecto. El **oficial**, 200 preguntas del libro (100
  comunes y 100 difíciles). El de **la tienda**, 100 preguntas nuestras sobre un tostadero de café
  inventado (`text2sql/shop.py`). El primero dice si aprendió; el segundo, si aprendió el oficio o
  solo el estilo del libro.
- **Por qué hubo que revisarlo:** la hoja de respuestas del libro la escribió otra IA y tiene errores.
  Leí 337 preguntas una por una y quedaron 200. Las otras 137 están en `exams/discarded.jsonl` con el
  motivo. Los dos exámenes quedaron cerrados en un commit **antes** de que el modelo los viera.
- **Perilla:** ninguna: tocar el examen después de ver las notas es hacer trampa.
- **Síntoma si anda mal:** con preguntas malas, un modelo perfecto no podría pasar de 60 o 70, y no
  sabrías si el problema es el modelo o la prueba.

**Mirá estas diez para entender el criterio.** Las que quedaron:

| Pregunta | Qué pide, en criollo |
|---|---|
| How many visitors are from the city of "Seattle"? | Contar filas con una condición |
| What is the average donation amount for each age group? | Un promedio por grupo |
| What is the maximum delivery time for packages shipped from the Mumbai warehouse in Q4 2021? | Cruzar dos tablas y buscar el máximo |
| What is the name and location of the top 3 most donated heritage sites? | Ordenar y quedarse con tres |
| Find the number of mines in each location with extraction rates above the overall average. | Una consulta adentro de otra: primero el promedio, después comparar |

Las que salieron:

| Pregunta | Por qué salió |
|---|---|
| Provide the number of tourists visiting Canada, grouped by continent. | **Respuesta mal:** la consulta "correcta" ni menciona a Canadá |
| Total number of workers in each department across all factories? | **Respuesta mal:** cuenta a algunos trabajadores más de una vez |
| How many satellites have been deployed by each country in the last 10 years? | **Ambigua:** ¿los últimos 10 años desde cuándo? La respuesta puso 2011 |
| How many research stations are there per country in the Arctic with more than 30 scientists? | **Falta el dato:** ninguna tabla dice cuáles están en el Ártico |
| Which female founders have received the most funding? | **Pide algo que no dice:** la respuesta espera también el monto, y lista a todas |

## 5. El pedido (`text2sql/prompt.py`)
- **Qué hace:** arma la hoja que ve el modelo: las tablas de la base, sus 3 primeras filas (para que
  vea cómo se escriben las fechas y los nombres) y la pregunta. Después lee la consulta aunque venga
  adornada con un "acá va tu consulta": medimos si sabe SQL, no si sabe callarse.
- **Recibe → devuelve:** la base y la pregunta → la conversación para el modelo; y al revés, el texto
  del modelo → la consulta sola.
- **Perillas** (`PromptConfig`): `sample_rows` (3 filas de cada tabla) y `shots` (0; con 3, ve tres
  casos resueltos antes de contestar, como los ejemplos del pizarrón antes de la prueba).
- **Síntoma si anda mal:** muchos "no escribió una consulta" (se lee mal la respuesta) o muchos "no
  existe la columna" (no está viendo bien las tablas).

## 6. El modelo (`text2sql/model.py`)
- **Qué hace:** trae Qwen3-1.7B a la placa y le hace muchas preguntas juntas. Es de la misma familia
  que tu mini-GPT, pero 160 veces más grande, y ya leyó buena parte de internet. Va en **4 bits**: cada
  número guardado como en una foto en baja calidad, que igual se entiende. Así pesa 1,35 GB y entra
  cómodo en tu 2060.
- **Recibe → devuelve:** las conversaciones → los textos, en el mismo orden. Sin dado: siempre la
  palabra más probable, para que la nota se pueda repetir.
- **Perillas** (`ModelConfig`): `batch_tokens` (14.000 fichas a la vez), `max_new_tokens` (256, el
  largo máximo de la respuesta) y `thinking` (pensar en voz alta antes de contestar, apagado).
- **Síntoma si anda mal:** va lentísimo de golpe: no entra en la placa y Windows usa la memoria común.
  Se baja `batch_tokens`. Lo medí: con 24.000, una tanda pasó de unos 20 segundos a 75.

## 7. Rendir y corregir (`answer_exam.py`, `grade_exam.py`, `text2sql/report.py`)
- **Qué hace:** van separados, como en la escuela. Uno llena la planilla con la placa; el otro la
  corrige sin ella. Así, en la etapa 3, el modelo grande va a rendir en Colab y lo vamos a corregir acá
  con el mismo corrector.
- **Cuánto puede ser suerte:** con otras 100 preguntas la nota daría un poco distinta. El programa arma
  10.000 exámenes de mentira sorteando de las mismas preguntas y dice entre cuánto y cuánto podría
  estar la diferencia de verdad. Si ese rango toca el 0, avisa que puede ser suerte.
- **Perilla:** `--errors 5` muestra cinco errores con la consulta esperada al lado.
- **Síntoma si anda mal:** "la planilla no coincide con el examen": quedó a medias o es de otro examen,
  y no se corrige.

## Las perillas, medidas en el simulacro

En las 500 preguntas del simulacro, para no gastar el examen. Da más bajo que el examen porque nadie le
sacó las preguntas mal hechas: sirve para comparar, no como nota.

| Perilla | Nota | Qué enseña |
|---|---|---|
| Como viene de fábrica (`sample_rows=3`) | 62 | |
| Sin filas de muestra (`sample_rows=0`) | 50 | Sin ver cómo están escritos los datos, adivina: 12 puntos menos |
| Con 3 casos resueltos (`shots=3`) | 64 | Ayuda poco; acá puede ser suerte |
| Pensando en voz alta (`thinking=true`) | 56, contra 65 en las mismas 100 | Tarda unas 20 veces más y en 28 se queda sin lugar antes de contestar |

## Para probar vos
En VS Code, Ejecutar y depurar (F5):
- **SQL: preguntarle a la tienda**: escribile preguntas en inglés y mirá la consulta y la tabla.
- **SQL: preguntarle a la tienda con perillas**: con `--set shots=3` o `--set sample_rows=0`.
- **SQL: la nota del antes**: la tabla de arriba, sin usar la placa.
