# Tour de la etapa 2: el curso

Una ficha por pieza. Sin fórmulas: qué hace, qué recibe y devuelve, qué perilla la controla y qué
síntoma da si anda mal. Las piezas de la prueba (el corrector, los exámenes, el pedido) están en el
[tour de la etapa 1](tour-etapa-1.md) y no cambiaron.

**La idea de la etapa:** el empleado ya rindió la prueba de ingreso. Ahora hace el curso: 15.000
ejercicios de preguntas a SQL con la solución al lado, y después rinde **la misma prueba**. No se lo
reemplaza ni se le reescribe la memoria: se le pegan notitas.

| Nota sobre 100: responde la pregunta | Comunes | Difíciles | La tienda |
|---|---|---|---|
| Tal como viene | 80 | 71 | 52 |
| Con 3 casos resueltos a la vista | 86 | 79 | 54 |
| **Después del curso** | **94** | **89** | **62** |

**Cómo se lee:** en el examen del libro el curso funcionó, sin dudas. En la tienda subió 10 puntos,
pero con 100 preguntas eso todavía puede ser en parte suerte: arregló 26 y rompió 16. Aprendió a cruzar
tablas (de 9 a 19 bien sobre 35), y también se le pegó un vicio del libro: cruzarlas cuando no hace
falta. El detalle está en `p05_despues.md`, en la carpeta de experimentos.

## 1. Los post-its (LoRA, en `text2sql/model.py` y `text2sql/training.py`)
- **Qué hace:** el modelo es un manual enorme, impreso y cerrado: durante el curso no se le cambia ni
  una letra. Lo que se aprende se escribe en post-its pegados en cada página. Son 17 millones de
  números contra 1.700 millones del manual: el 1 %. Por eso entra en tu placa, y por eso el
  resultado es un archivo de unos 70 MB y no de varios GB.
- **Recibe → devuelve:** el modelo como vino y la carpeta de los post-its (`checkpoints/p05/…`) → el
  mismo modelo, con las notas pegadas. Se despegan y vuelve a ser el de antes: así se compara el antes
  y el después sin cargar dos modelos.
- **Perilla** (`rank`, 16): el tamaño de cada post-it. Más grande, entra más.
- **Síntoma si anda mal:** contesta igual que antes del curso (los post-its no están pegados) o
  disparates (son de otro modelo: el programa lo revisa y avisa).

## 2. La Q de QLoRA (4 bits, en `text2sql/model.py`)
- **Qué hace:** el manual se guarda en baja calidad (4 bits) y los post-its en alta. El manual solo se
  lee, así que alcanza con que se entienda. Los post-its se corrigen de a poquito, y en baja calidad
  esas correcciones tan chicas se perderían.
- **Recibe → devuelve:** 3,8 GB de modelo → 1,35 GB en la placa.
- **Perilla:** ninguna: es lo que hace que el curso entre en 6 GB. Usó 3,8 GB en el pico.
- **Síntoma si anda mal:** se queda sin memoria, o va lentísimo sin dar error porque Windows le presta
  memoria común. Acá está topeado para que avise. Se baja `batch_size` y se sube `accumulate`.

## 3. La hoja de ejercicios (`encode`, en `text2sql/training.py`)
- **Qué hace:** arma cada ejercicio con **la misma hoja del examen** (tablas, filas de muestra,
  pregunta) y abajo la solución. La parte de la pregunta va tapada para la corrección: se le corrige
  solo el SQL que escribe. Es un profe que no te pone nota por cómo copiaste el enunciado.
- **Recibe → devuelve:** un ejercicio → las fichas y cuáles cuentan para la corrección.
- **Perillas** (`TrainConfig`): `examples` (15.000 en el curso elegido; 5.000 de fábrica) y
  `max_tokens` (512: los ejercicios más largos quedan afuera).
- **Síntoma si anda mal:** aprende en el curso y en el examen no se nota. Lo primero que hay que
  sospechar es que la hoja del curso y la del examen no son iguales.

## 4. El curso (`train`, en `text2sql/training.py`)
- **Qué hace:** el ciclo que ya conocés de los números y del mini-GPT: contesta, se compara con la
  solución, se corrige un poquito. Mira 16 ejercicios antes de cada corrección, de a 4 porque de a 16
  no entran.
- **Recibe → devuelve:** los ejercicios → los post-its en `checkpoints/p05/<nombre>` y la historia en
  `runs/p05/training/<nombre>.json`.
- **Perillas:** `lr` (0,0002: cuánto se corrige cada vez), `epochs` (1: cuántas veces ve cada
  ejercicio), `batch_size` y `accumulate`.
- **Síntoma si anda mal:** el error se vuelve "NaN" (las cuentas explotaron: el programa corta y te
  dice que bajes `lr`) o baja a los saltos y queda alto (`lr` demasiado grande).

## 5. El celador (`Watcher`, en `text2sql/training.py`)
- **Qué hace:** cinco veces durante el curso lo frena y le toma dos pruebitas: una con ejercicios que
  estudió y otra con el simulacro, que nunca vio. Guarda los post-its del **mejor momento en el
  simulacro**, no los del final. Es sacar la torta cuando está lista y no cuando suena el reloj.
- **Recibe → devuelve:** el modelo a mitad del curso → los dos errores, y la foto si es la mejor.
- **Perillas:** `looks` (5 miradas) y `score_sample` (cuántas preguntas del simulacro contesta en cada
  mirada para poner una nota; es lo que más tarda).
- **Síntoma si anda mal:** el error de lo estudiado baja y el del simulacro sube: está memorizando.

![Las dos curvas](learning-curves.png)

A la izquierda, el curso elegido: las dos líneas bajan juntas. A la derecha, el mismo modelo con 500
ejercicios repetidos diez veces: en lo que estudió llega a no errar nunca, y en lo que no vio
empeora desde la segunda vuelta. Se aprendió las respuestas de memoria.

## 6. Los programas (`train_lora.py`, `answer_exam.py`, `ask.py`)
- **Qué hacen:** el primero da el curso; el segundo rinde, ahora con los post-its puestos
  (`--set adapter=…`); el tercero te deja preguntarle a la tienda y ver el antes y el después.
- **Cuidados:** el curso no arranca si algún ejercicio está en un examen, ni si la hoja es distinta.
  Tampoco pisa un curso anterior: cada uno lleva su nombre.
- **Síntoma si anda mal:** "no vio la misma hoja": se están comparando dos notas tomadas en
  condiciones distintas, y la comparación no vale.

## Las perillas, medidas en el simulacro

Una por vez, lo demás igual. El error es cuánto le cuesta escribir la solución correcta de preguntas que
no vio (más bajo es mejor); la nota, cuántas de las 500 contesta bien. Antes del curso: error 1,05 y
nota 62.

| Curso | Qué cambia | Error | Nota | Qué enseña |
|---|---|---|---|---|
| `curso` | La receta de arranque: 5.000 ejercicios, una vez | 0,192 | 73 | |
| **`quince-mil`** | `examples=15000` | **0,173** | **75** | Más ejercicios distintos es lo que más ayuda |
| `pocos-10-veces` | `examples=500 epochs=10` | 0,235 | 68 | Las mismas correcciones con pocos ejercicios: memoriza |
| `rank-4` | `rank=4` | 0,199 | 70 | Post-its chicos: entra casi todo |
| `rank-64` | `rank=64` | 0,187 | 73 | Post-its grandes: casi igual, y ocupan cuatro veces más |
| `lr-bajo` | `lr=0.00002` | 0,217 | 70 | Correcciones tímidas: no llega en el tiempo del curso |
| `lr-alto` | `lr=0.002` | 0,234 | 69 | Correcciones bruscas: desarma parte de lo que sabía |

**Cómo se eligió:** la regla estaba escrita antes de medir. Gana el menor error en el simulacro, y si la
diferencia es menor a 0,01 queda el más barato. Los exámenes no se miraron hasta tener la elección
guardada.

## Para probar vos
En VS Code, Ejecutar y depurar (F5):
- **SQL: el antes y el después del curso**: preguntale a la tienda en inglés y mirá las dos
  respuestas.
- **SQL: dar un curso con perillas**: pregunta qué escribir después del programa, un nombre nuevo y
  las perillas. Dos cursos cortitos para ver los síntomas:
  - `memoria --set examples=100 epochs=10 looks=4 score_sample=0` (7 minutos): cien ejercicios, diez
    veces. En lo estudiado el error se va casi a cero y en el simulacro sube de 0,29 a 0,44.
  - `bruto --set examples=1000 lr=0.01 looks=4 score_sample=0` (2 minutos y medio): correcciones
    cincuenta veces más grandes. Las cuentas explotan y el programa corta y te dice qué tocar.
- **SQL: la nota del antes y del después**: la tabla de los exámenes, sin usar la placa.
