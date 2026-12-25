# P5 etapa 3: el grande, antes y después

Fecha: 2026-12-25. Qwen3-8B con el mismo curso que el chico (15.000 ejercicios, una pasada, `rank` 16,
`lr` 0,0002), en una T4 gratis de Google Colab: 4 h 10 de curso, 7,9 GB en el pico, en dos sesiones.
Colab cortó en la corrección 709 de 938 y el curso siguió desde la partida 700. Los post-its (175 MB)
quedaron en Drive, y las respuestas en `runs/p05/answers/`.

## La nota, sobre 100
*Responde la pregunta* y, entre paréntesis, la estricta (las mismas columnas en el mismo orden).

| | Comunes (100) | Difíciles (100) | La tienda (100) |
|---|---|---|---|
| **Chico**, tal como viene | 80 (66) | 71 (65) | 52 (49) |
| Chico, con 3 casos resueltos a la vista | 86 (78) | 79 (73) | 54 (52) |
| Chico, después del curso | **94** (93) | **89** (85) | 62 (61) |
| **Grande**, tal como viene | 91 (88) | 84 (82) | 86 (85) |
| Grande, con 3 casos resueltos a la vista | 92 (90) | 90 (86) | **91** (90) |
| Grande, después del curso | **96** (95) | **93** (90) | 82 (78) |

**Cuánto puede ser suerte** (la diferencia, y entre cuánto y cuánto podría estar de verdad):

| | Las 200 del oficial | La tienda |
|---|---|---|
| Grande: el curso contra como viene | **+7** (+2,5 a +11,5) | -4 (-12 a +4) |
| Grande: el curso contra 3 casos a la vista | +3,5 (-1 a +8) | **-9** (-16 a -2) |
| El chico con curso contra el grande como viene | +4 (-0,5 a +8,5) | **-24** (-35 a -13) |
| El grande con curso contra el chico con curso | +3 (-0,5 a +6,5) | **+20** (+10 a +30) |

**Lectura.**
- **Al chico el curso lo pone a la altura del grande sin curso, en preguntas del estilo del libro**
  (ninguna repetida). En el oficial acierta 183 de 200. El grande, 175 como viene y 182 con 3 casos.
- **En la base nueva que probamos gana el tamaño.** El grande sin estudiar nada saca 86 en la tienda. El chico, con
  el curso hecho, 62.
- **Al grande el curso no le conviene.** En el oficial lo mejora de verdad, pero mostrarle 3 casos rinde
  casi lo mismo, no cuesta 4 horas de placa y en la tienda saca más. Contra "tal como viene" la baja de la tienda puede
  ser suerte; contra los 3 casos, no.

Los nombres, los exámenes, la receta y las seis filas de la tabla se decidieron antes de rendir, y cada
examen se rindió una sola vez.

## ¿Se le pegó el vicio de cruzar tablas de más?
Sí, más suave. Es la tienda partida según cuántas tablas necesita la respuesta:

| | Hay que cruzar (35) | Alcanza con una (65) | De esas 65, en cuántas usa una tabla que no hacía falta |
|---|---|---|---|
| Chico, antes | 9 | 43 | 10 |
| Chico, después | 19 | 43 | 19 |
| Grande, antes | 25 | 61 | 1 |
| Grande, con 3 casos | 29 | 62 | 1 |
| Grande, después | 26 | 56 | **7** |

El curso le arregló 7 preguntas de la tienda y le rompió 11. Leyendo las 11 rotas:
- **Va a buscar tablas que no hacen falta.** "How much does the Hand Grinder cost?" era leer un precio.
  Ahora cruza tres tablas y suma todo lo vendido de ese producto.
- **Se olvida del mes en SQLite.** En dos preguntas por mes pasó de `strftime` a `DATE_TRUNC`, que es de
  otras bases de datos y en esta no existe. El chico también perdió las preguntas por mes, escribiendo
  otras cosas. Lo más probable es que venga del libro, que casi no usa `strftime`.
- **Lee con menos cuidado.** Pide contar y suma, o se saltea "coffee beans".

El chico tenía mucho para aprender y el libro le dio más de lo que le sacó. El grande ya sabía casi todo,
y en una base nueva le quedaron sobre todo las mañas. Esto es lectura de los errores después de ver la
nota: explica, no demuestra.

## Cómo le fue estudiando

| Ejercicios | 0 | 3.008 | 6.000 | 9.008 | 12.000 | 15.000 |
|---|---|---|---|---|---|---|
| Error en lo estudiado | 0,795 | 0,147 | 0,134 | 0,120 | 0,114 | 0,112 |
| Error en el simulacro | 0,904 | 0,170 | 0,165 | 0,159 | 0,151 | 0,150 |

Casi todo lo aprende en los primeros 3.000. El simulacro no llega a subir: no memorizó. Termina mejor que
el chico (0,150 contra 0,173), y nada de esto avisa de lo que pasó en la tienda: **el simulacro sale del
mismo libro**. Por eso hizo falta un examen de otro lado.

## Qué no se hace con esto
No se cambia la receta ni el libro para volver a rendir la misma tienda: sería estudiar con el examen.
Un libro más parejo queda como idea, y para medirlo haría falta una tienda nueva.
