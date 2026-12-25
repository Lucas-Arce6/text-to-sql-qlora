# Tour de la etapa 3: el grande, en una placa prestada

Una ficha por pieza. Sin fórmulas: qué hace, qué recibe y devuelve, qué perilla la controla y qué
síntoma da si anda mal. El curso en sí (la hoja, los post-its, el celador) es el de la
[etapa 2](tour-etapa-2.md), sin cambios: acá está lo que hizo falta para darlo en otra computadora.

**La idea de la etapa:** el mismo curso, los mismos 15.000 ejercicios y la misma prueba, para un modelo
casi cinco veces más grande (Qwen3-8B). Como lo único que cambia es el tamaño, la diferencia de nota
dice cuánto vale el tamaño.

**Lo que salió** (sobre 100; la tienda es la base que ninguno estudió):

| | Comunes | Difíciles | Tienda |
|---|---|---|---|
| Chico, antes → después del curso | 80 → 94 | 71 → 89 | 52 → 62 |
| Chico, sin curso y con 3 casos a la vista | 86 | 79 | 54 |
| Grande, antes → después del curso | 91 → 96 | 84 → 93 | 86 → 82 |
| Grande, sin curso y con 3 casos a la vista | 92 | 90 | 91 |

- **El curso le sirve al chico:** en preguntas del estilo del libro, ninguna repetida, queda a la altura
  del grande sin curso.
- **En la base nueva que probamos gana el tamaño:** 86 sin estudiar nada, contra 62 del chico con el
  curso hecho.
- **Al grande no le conviene:** el curso lo mejora en el oficial, pero mostrarle 3 casos en el pedido
  rinde parecido o mejor, sin entrenar nada.

La cuenta de la suerte y los errores leídos uno por uno están en `p05_grande.md`, con los experimentos.

## 1. La placa prestada (Google Colab, `colab/train_8b.ipynb`)
- **Qué hace:** el grande ocupa 6,1 GB quieto y 7,9 GB estudiando: en tu placa de 6 no entra. Google
  presta gratis una de 15 GB. El cuaderno es la lista de tareas para esa máquina: conectar Drive,
  instalar, correr los tests, tomar el examen de antes, dar el curso, tomar el de después y devolver la
  placa. Es un taller alquilado por hora: llevás tus herramientas, trabajás y te llevás la pieza.
- **Recibe → devuelve:** el paquete con el código y los ejercicios → en Drive, las respuestas de los
  exámenes, la historia del curso y los post-its.
- **Perilla:** ninguna nueva. Las del curso van escritas en el paso 4 del cuaderno.
- **Síntoma si anda mal:** "Esta sesión no tiene placa" (hay que elegir T4 GPU), o la sesión se corta: se
  elige Ejecutar todo otra vez y sigue.

## 2. Los post-its, otra vez: qué se trae de Colab
- **Qué hace:** cuando termina el curso, **el modelo grande no se trae a ningún lado**. Queda igual que
  como lo publicó su autor, y la máquina de Google lo borra. Lo único nuevo en el mundo es la carpeta de
  los post-its, y es lo único que se guarda.
- **Recibe → devuelve:** el modelo de fábrica (se baja de internet, igual para todos) + la carpeta →
  el modelo que sabe SQL. Sin la carpeta, contesta como antes del curso.
- **Perilla** (`adapter`): qué carpeta se le pega. Vacía, ninguna.
- **Síntoma si anda mal:** "esos post-its son de Qwen/Qwen3-1.7B, y el modelo es Qwen/Qwen3-8B". Los del
  chico no le sirven al grande: están escritos para las páginas de otro manual.

## 3. La partida guardada (`saved_game` y `Watcher`, en `text2sql/training.py`)
- **Qué hace:** Colab puede cortar la sesión en cualquier momento. Cada 100 correcciones el curso guarda
  la partida, como un videojuego: los post-its hasta ahí, por qué ejercicio iba y cómo venía corrigiendo.
  Si se corta, se pierden minutos y no horas.
- **Recibe → devuelve:** la carpeta del curso a medias → la última partida **entera**. Drive sube los
  archivos de a uno, así que cada partida lleva una lista de lo que tiene que haber. Si falta algo, se
  usa la anterior.
- **Perilla** (`save_every`, 100; en tu compu, 0): cada cuántas correcciones guarda. Más seguido se pierde
  menos, y se gasta más tiempo y lugar guardando.
- **Síntoma si anda mal:** "hay partidas guardadas, pero ninguna está entera": Drive no terminó de subir.
  Se espera unos minutos. El programa nunca las borra solo.

## 4. El paquete (`colab/pack.py`)
- **Qué hace:** mete en un `.zip` el código, los tests, los exámenes y los ejercicios. El nombre termina
  con una huella de lo que tiene adentro: si cambia una letra del código, cambia el nombre. Así Colab
  nunca corre una versión vieja sin que nadie se entere.
- **Recibe → devuelve:** la carpeta del proyecto → el `.zip` y un cuaderno que pide justo ese `.zip`.
- **Perilla:** ninguna.
- **Síntoma si anda mal:** el cuaderno pide un archivo que no tenés: hay que armar el paquete de nuevo.

## 5. La misma prueba para todos (`PAPERS` y `--once`, en `answer_exam.py`)
- **Qué hace:** antes de cargar el modelo compara la huella del examen con la que quedó anotada cuando
  rindió el chico. Si una sola letra es distinta, no arranca. Y con `--once` lo ya rendido no se vuelve a
  rendir, aunque el cuaderno corra tres veces.
- **Recibe → devuelve:** el examen → las respuestas, o un aviso de que la hoja no es la misma.
- **Perilla:** ninguna, a propósito: el examen no se toca.
- **Síntoma si anda mal:** "no es la misma hoja que rindieron los demás modelos": algo cambió en el camino,
  y comparar las notas no valdría.

## Lo que enseñó cambiar de máquina
Un programa que anda en tu compu puede no andar en otra, aunque el código sea el mismo. Antes del curso de
verdad se hizo una prueba corta en Colab, sin tocar los exámenes, y aparecieron dos diferencias:
- **Un ejercicio de los 15.000 tenía un número escrito `31_191_000`.** El SQLite de tu compu lo lee y el de
  Colab, más viejo, no. El curso se cortaba antes de empezar.
- **Un test se confundía** con un modelo bajado a medias, algo que en tu compu nunca pasa.

Las dos están arregladas, y las 15.500 hojas de ejercicios dan la misma huella en las dos máquinas. Por eso
en los trabajos se usa Docker (Proyecto 2): para que "en mi compu anda" valga en todas.

## Para probar vos
En VS Code, Ejecutar y depurar (F5):
- **SQL: cortar un curso y seguirlo**: un curso de 300 ejercicios en tu placa, unos 6 minutos. Cuando diga
  "partida guardada en la corrección 5", cortalo con Ctrl+C en la terminal. Ejecutalo de nuevo y mirá la
  primera línea: "Sigue desde la corrección 5".
- **SQL: la nota del chico y del grande**: la tabla con los dos modelos, sin usar la placa.
