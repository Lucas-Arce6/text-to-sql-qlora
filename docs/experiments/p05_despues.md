# P5 etapa 2: la nota del "después"

Fecha: 2026-12-23. Qwen3-1.7B con un curso de QLoRA en la RTX 2060: 15.000 ejercicios, una pasada, 64
minutos, 3,8 GB en el pico. Programas: `proyectos/p05_sql/train_lora.py`, `answer_exam.py` y
`grade_exam.py`. Los post-its están en `checkpoints/p05/quince-mil` (67 MB) y las respuestas en
`runs/p05/answers/`.

## La nota, sobre 100
*Responde la pregunta* y, entre paréntesis, la estricta (las mismas columnas en el mismo orden).

| | Comunes (100) | Difíciles (100) | La tienda (100) |
|---|---|---|---|
| Tal como viene | 80 (66) | 71 (65) | 52 (49) |
| Con 3 casos resueltos a la vista | 86 (78) | 79 (73) | 54 (52) |
| **Después del curso** | **94** (93) | **89** (85) | **62** (61) |

**Cuánto puede ser suerte** (la diferencia, y entre cuánto y cuánto podría estar de verdad):

| El curso contra… | Las 200 del oficial | La tienda |
|---|---|---|
| el modelo como viene | **+16** (+10 a +22) | +10 (-3 a +22) |
| el modelo con 3 ejemplos a la vista | **+9** (+4 a +14,5) | +8 (-5 a +21) |

**Lectura.**
- **En el examen oficial el curso funcionó**, y rinde más que mostrarle ejemplos. Ni en el peor extremo
  del rango la mejora desaparece.
- **En la tienda sube 10 puntos, pero no alcanza para asegurarlo.** El rango toca el cero: arregló 26
  preguntas y rompió 16. Aprendió sobre todo el oficio como lo pide el libro, y una parte pasó a una
  base que nunca vio.

El orden se respetó: la receta se eligió mirando solo el simulacro, quedó en un commit, y recién
después rindió los exámenes, una sola vez.

## Qué errores se arreglaron
De las equivocadas, cuántas tienen cada error de los que se repetían en el "antes". Una respuesta puede
tener más de uno.

| | Oficial, antes | Oficial, después | Tienda, antes | Tienda, después |
|---|---|---|---|---|
| **Equivocadas en total** | 49 | 17 | 48 | 38 |
| No agrupa | 14 | 1 | 9 | 4 |
| Usa un valor de las filas de muestra que nadie pidió | 6 | 0 | 11 | 7 |
| Busca una columna donde no está | 8 | 3 | 14 | 4 |
| Da el número en vez del nombre | 5 | 1 | 0 | 0 |
| No corre (por lo que sea) | 10 | 3 | 15 | 5 |

Las cuentas las hizo un programa descartable con reglas simples (por ejemplo, "no agrupa": la correcta
agrupa y la del modelo no), menos la del número en vez del nombre, que se leyó a mano.

## Lo que el curso enseñó mal
Partiendo la tienda según cuántas tablas necesita la respuesta:

| Preguntas de la tienda | Antes | Después |
|---|---|---|
| Hay que cruzar tablas (35) | 9 | **19** |
| Alcanza con una tabla (65) | 43 | 43 |

Donde hay que cruzar, el doble. Donde alcanza una, quedó igual, porque apareció un vicio nuevo:
**cruza tablas de más.** "What are the names of the customers from Argentina?" pasó de una consulta
simple a cruzar las cuatro tablas, y cada cliente sale repetido una vez por cada compra. De esas 65,
antes cruzaba de más en 10 y ahora en 19.

**De dónde lo sacó: del libro.** Cuando un ejercicio tiene más de una tabla, la solución las usa
**todas** en 7.128 de 7.988 casos (89 %). El modelo aprendió "si hay varias, se cruzan todas", y la
tienda siempre muestra cuatro.

Con los meses pasó algo parecido. La función para sacar el mes de una fecha en SQLite (`strftime`)
aparece en 3 de los 46.592 ejercicios. Antes contestaba bien las cuatro preguntas por mes de la tienda;
ahora, ninguna.

Esta parte es lectura de los errores después de ver la nota: explica, no demuestra.

**Qué no se hace con esto:** cambiar los ejercicios para arreglar justo estos errores y volver a rendir
la misma tienda. Sería estudiar con el examen. Si en la etapa 3 se quiere un libro más parejo (más
bases de varias tablas donde alcance una), se decide antes, y para medirlo hace falta una tienda nueva.

## Las perillas (en el simulacro, 500 preguntas)
Una por vez, lo demás igual a la receta de arranque: 5.000 ejercicios, una pasada, `rank` 16, `lr`
0,0002. Antes del curso: error 1,047 y nota 62 (56).

| Curso | Qué cambia | Error | Nota | Cambio contra el "antes" | Minutos |
|---|---|---|---|---|---|
| **`quince-mil`** | 15.000 ejercicios | **0,173** | **75** (72) | +13 (+10 a +17) | 64 |
| `rank-64` | `rank` 64 | 0,187 | 73 (70) | +11 (+8 a +15) | 27 |
| `curso` | la de arranque | 0,192 | 73 (69) | +11 (+7 a +15) | 38, con nota en cada mirada |
| `rank-4` | `rank` 4 | 0,199 | 70 (68) | +9 (+5 a +12) | 27 |
| `lr-bajo` | `lr` 0,00002 | 0,217 | 70 (66) | +8 (+5 a +12) | 27 |
| `lr-alto` | `lr` 0,002 | 0,234 | 69 (67) | +7 (+3 a +11) | 27 |
| `pocos-10-veces` | 500 ejercicios, diez pasadas | 0,235 | 68 (64) | +7 (+3 a +10) | 27 |

- **Lo que más rinde son ejercicios distintos**, no repetir los mismos ni agrandar los post-its.
- **Memorizar se ve clarito** en `pocos-10-veces`: el error en lo estudiado llega a 0,001 y en el
  simulacro sube de 0,235 a 0,476. La nota no se hunde porque se guardan los post-its del mejor
  momento, y ese fue después de la segunda de las diez pasadas.
- **Todas las recetas mejoran al modelo.** Entre ellas las diferencias de nota son de pocos puntos y
  varias pueden ser suerte; por eso se eligió por el error, que es más fino que la nota.

Las dos curvas (`docs/learning-curves.png` del proyecto) están explicadas en el tour de la etapa 2.

## Lo que se corrigió en el camino
- **La curva medía dos cosas distintas.** El error de estudio que informa la librería es de preguntas
  que todavía no estudió. Ahora se mide aparte, sobre una muestra fija de las que ya vio o va a ver.
- **La placa se desbordaba sin avisar.** Con tandas de 8, Windows prestaba memoria común y el curso iba
  lentísimo. Quedó en tandas de 4 y con un tope, para que falle con un mensaje en vez de arrastrarse.
- **El "antes" del simulacro se volvió a tomar** con la hoja anotada: 500 respuestas idénticas, 62.
