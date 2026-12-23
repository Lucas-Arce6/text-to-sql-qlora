# P5 etapa 1: la nota del "antes"

Fecha: 2026-12-22. Qwen3-1.7B tal cual viene, en 4 bits y fp16, en la RTX 2060. Programas:
`proyectos/p05_sql/answer_exam.py` y `grade_exam.py`. Sin azar: la misma corrida da la misma nota.
Las respuestas están en `runs/p05/answers/`.

## La nota, sobre 100
*Responde la pregunta* y, entre paréntesis, la estricta (las mismas columnas en el mismo orden).

| | Comunes (100) | Difíciles (100) | La tienda (100) |
|---|---|---|---|
| Tal como viene | **80** (66) | **71** (65) | **52** (49) |
| Con 3 casos resueltos a la vista | **86** (78) | **79** (73) | **54** (52) |

**Cuánto puede ser suerte.** Los casos resueltos suman 7 puntos en las 200 del examen oficial, y la
mejora de verdad estaría entre 1 y 13: ayudan. Por mitades (+6 y +8) no alcanza para asegurarlo, y en
la tienda (+2, entre -6 y +10) no se nota.

**Lectura.** El freno del diseño era 85 en las difíciles: con 79 se sigue como estaba previsto. El
examen oficial le queda bastante accesible, así que ahí el curso tiene poco lugar para lucirse. La
tienda es otra cosa: aprueba la mitad, y mostrarle ejemplos casi no la mueve. Es la nota para mirar en
la etapa 2.

## En qué se equivoca
| | Corre, pero da otra cosa | No corre | No escribió una consulta |
|---|---|---|---|
| Comunes | 16 | 4 | 0 |
| Difíciles | 23 | 6 | 0 |
| Tienda | 33 | 15 | 0 |

Leyendo los errores uno por uno se repiten cuatro:

1. **No agrupa.** Le piden "por cada región" y suma todo junto, o lista las filas sin sumar.
2. **Copia el valor de muestra.** "How many customers joined in 2024?" → `joined_on = '2024-05-16'`,
   que es la fecha de una de las filas que vio.
3. **Busca la columna en la tabla equivocada.** Pide `order_items.customer_id`, que no existe: para
   llegar del renglón al cliente hay que pasar por el pedido. Por eso la tienda, con cuatro tablas
   encadenadas, le cuesta más que el examen oficial, con una o dos.
4. **Da el número en vez del nombre.** "Por cada región" y devuelve `RegionID` y no `RegionName`. En
   la mitad difícil son 5 de los errores: no es ignorancia de SQL, es no saber qué espera quien
   pregunta. Parte de lo que gane con el curso va a ser esto.

## Cómo se eligió el pedido (en el simulacro, 500 preguntas; los exámenes no se tocaron)

| El pedido | Nota | Cambio (y su rango) |
|---|---|---|
| **3 filas de muestra (el de fábrica)** | **62** (56) | |
| Sin filas de muestra | 50 (45) | -12 (-16 a -8) |
| Con una aclaración: "las filas son solo una muestra" | 62 (56) | +0 (-2 a +2) |
| Con 3 casos resueltos | 64 (59) | +2 (-1 a +6), puede ser suerte |

El simulacro da más bajo que el examen porque nadie le sacó las preguntas mal hechas: sirve para
comparar, no como nota.

**Pensar en voz alta** (`thinking`), en las primeras 100 del simulacro y con hasta 1.024 fichas por
respuesta: baja de 65 a 56 (-9, entre -17 y -1) y tarda unas 20 veces más. En 28 preguntas se quedó
sin lugar antes de escribir la consulta. En las 72 en que terminó, acierta lo mismo que sin pensar (56
contra 57). Con más lugar podría rescatar algunas de esas 28; no se midió.

Quedó el de fábrica. Es el mismo para todos los modelos, antes y después.

## Lo que se corrigió en el camino
- **Un caso resuelto estaba mal.** Uno de los tres ejemplos ignoraba una condición de la pregunta. Lo
  encontró la revisión del código; se cambió y se repitió la medición con ejemplos.
- **El estudio usaba tablas del examen.** La base no era idéntica (cambiaban las filas), pero las
  tablas sí. Salieron 3.323 ejemplos del estudio; quedan 46.592.
- **Muchas bases son chiquitas** (alguna tabla tiene una sola fila): una consulta equivocada puede
  acertar de casualidad. Le pasa igual al antes y al después, y es otra razón para mirar también la
  tienda, que tiene 400 pedidos.
