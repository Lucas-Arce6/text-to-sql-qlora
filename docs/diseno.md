# Proyecto 5: ajustar un LLM real para preguntarle a una base de datos (diseño)

Aprobado por Lucas el 22/12/2026. Plan de cada etapa: `docs/plan-etapa-N.md`.

Lo que eligió Lucas (22/12): el oficio que aprende el modelo es **pasar preguntas en inglés a
consultas SQL**, con la propuesta que venía al lado: uno chico ajustado en su RTX 2060 y uno más
grande en Colab, los dos con el mismo examen antes y después, y una página que muestra las dos
respuestas lado a lado. Lo demás son propuestas de Claude, marcadas "(decisión de Claude)", que
Lucas aprueba o cambia con este documento.

## Para qué
En el Proyecto 4 criamos un modelo desde cero. Acá tomamos uno que ya terminó la escuela (leyó
medio internet) y le damos un curso corto de un oficio. Dos objetivos, como siempre:
1. Que Lucas entienda a nivel "buen mecánico" cómo se ajusta un LLM: qué es un modelo ya
   entrenado, qué cambia el curso y qué no, cómo entra en 6 GB, cómo se sabe si sirvió y qué tocar
   si no aprende, si memoriza o si se queda sin memoria.
2. Que quede como ejemplo real para empleadores: QLoRA con las librerías que usa la industria, un
   examen propio que corre las consultas de verdad, y la respuesta con números a la pregunta de
   entrevista "¿por qué ajustarlo, si alcanzaba con pedírselo mejor?".

**La foto del proyecto: el examen corregido, antes y después.** Una pregunta, dos respuestas y el
resultado de correr cada una (el ejemplo es ilustrativo, no una medición):

```
Which 2 customers spent the most in March, and how much?

  BEFORE THE COURSE                       AFTER THE COURSE
  SELECT name, MAX(total)                 SELECT c.name, SUM(o.total) AS spent
  FROM orders WHERE month = 'March'       FROM customers c JOIN orders o ON ...
  ✗ no such column: name                  ✓ Ana Ruiz   412.50
                                            Tom Baker  388.00
```

**La idea central, en criollo.** El modelo es un manual de 2.000 millones de números. Ajustarlo
entero no entra en la placa. **QLoRA** hace dos trampas buenas: guarda el manual comprimido (cada
número en 4 bits, como una foto en baja calidad que igual se entiende) y no lo toca; el curso se
escribe en **post-its** pegados arriba, que son muy pocos números. Al terminar, los post-its son un
archivo chico. Se sacan y vuelve el modelo de antes; se ponen y sabe el oficio. Por eso el "antes y
después" de la página usa un solo modelo en memoria.

## Objetivos, no-objetivos y lo que sería un fracaso
**Objetivos**
- Una tabla honesta, el corazón del README: el chico y el grande, antes y después, con el mismo
  examen y el mismo corrector.
- El "antes" con su mejor chance: también se mide **con ejemplos en la pregunta** (se le muestran 3
  casos resueltos antes de preguntarle). Si eso alcanza, el README lo dice.
- El modelo chico ajustado en la RTX 2060, en fp16, y el grande en el Colab gratis.
- La página andando en la compu de Lucas.
- Al publicar, con su OK: repo, los post-its en Hugging Face con su ficha, y una demo.

**No es**
- Un chatbot: responde una pregunta con una consulta, sin conversación.
- Un producto para bases de datos ajenas: solo lee, y solo la base de ejemplo.
- Entrenar desde cero, ni técnicas de alineación (DPO, RLHF): se nombran en la guía de entrevista.
- Docker para la app: con la GPU en el medio suma problemas y ya está demostrado en el P2 y el P4.
- Competir en los rankings públicos de SQL (Spider, BIRD): el README los nombra como próximo paso.

**Sería un fracaso aunque ande**
- Inflar la mejora: comparar contra un "antes" mal preguntado, o elegir las preguntas después de
  ver las respuestas.
- Decir que el examen lo revisó una persona: lo revisa Claude, y el README lo dice.
- Decir "aprendió SQL" si solo aprendió la forma de escribir de los ejemplos. Por eso hay un
  segundo examen, escrito por nosotros.
- Presentar respuestas grabadas como si fueran en vivo.
- Que parezca "IA genérica" o que Lucas no sepa qué tocar cuando algo anda mal.

## Lo que ya averigüé (22/12)
- **Los ejemplos:** `gretelai/synthetic_text_to_sql` (Apache 2.0, 34 MB): 100.000 para estudiar y
  5.851 de examen. Cada uno trae una base chiquita, una pregunta en inglés y la consulta correcta.
  Son sintéticos: los escribió otra IA.
- **Casi la mitad no sirve para corregir corriendo la consulta.** Probé 1.100 en SQLite: sirven 338
  de 600 del examen (56 %) y 267 de 500 del estudio (53 %). El resto modifica datos en vez de
  leerlos, usa funciones de otras bases o da un resultado vacío. Quedan 2.983 de examen y
  50.884 de estudio: sobra.
- **La hoja de respuestas tiene errores.** Mirando 8 ejemplos que "sirven" encontré al menos 2 mal:
  uno pregunta cuántas escuelas hay y su promedio, y la respuesta "correcta" trae solo el promedio;
  otro pide cantidad de reservas y suma la plata. Un examen con la hoja mal no mide nada: hay que
  revisarlo pregunta por pregunta.
- **Los ejemplos son cortos:** la mitad tiene menos de 485 letras y casi todos menos de 900. Eso
  ayuda a que entre en 6 GB.
- **El modelo más nuevo no es el mejor para esto.** Qwen3.5 (2026) usa una atención distinta que
  necesita piezas especiales para andar rápido, y la
  [guía de Unsloth](https://unsloth.ai/docs/fr/modeles/qwen3.5/fine-tune) desaconseja ajustarlo en
  4 bits.
- **Sin medir todavía:** memoria y velocidad en la 2060 y en Colab, y la nota del "antes".

## Restricciones
- Python 3.13 del `.venv`, Windows 11, PyTorch 2.15 con CUDA 13.2. RTX 2060 de 6 GB, con unos
  800 MB ya ocupados por Windows. **fp16, no bf16**; la GPU que suele dar el Colab gratis (T4)
  tampoco tiene bf16, así que la receta es la misma.
- **Dependencias nuevas** (unos 110 MB en total, de PyPI): transformers 5.27.1, peft 0.22.0, trl
  1.20.0, accelerate 1.16.0, datasets 5.2.0 y bitsandbytes 0.51.0 (tiene versión para Windows), con
  lo que ellas traen. Primero se simula la instalación: si mueve la versión de algo que usan los
  otros proyectos, el P5 lleva su propio entorno.
- **Descargas:** los ejemplos (34 MB) y Qwen3-1.7B (4,1 GB), de Hugging Face, a la carpeta de
  siempre de Hugging Face y fuera de git. Qwen3-8B (16,4 GB) se baja solo dentro de Colab. Versión
  fija de cada uno (el identificador del commit va en `Config`), solo archivos `safetensors` y sin
  ejecutar código que venga con el modelo.
- **Aprobar este diseño es el OK** para esas instalaciones y descargas, y para crear el repo
  **privado** `Lucas-Arce6/text-to-sql-qlora` (nombre provisorio). Hacerlo público, subir algo a
  Hugging Face o publicar la demo se pregunta aparte.
- **Cuentas:** Colab usa la cuenta de Google de Lucas y corre el cuaderno él. Hugging Face hace
  falta recién en la etapa 5, y la cuenta la crea él.
- Carpeta autocontenida `proyectos/p05_sql/`, tests `test_p05_<tema>.py` en CPU, sin bajar nada y en
  menos de un minuto (con un modelo de mentira que devuelve respuestas fijas). Los que necesitan la
  GPU o el modelo se saltean solos si no están.
- Todo lo que ve un reclutador en inglés; tours, chequeos y comentarios del código en castellano.
- Git como en el P4: rama del hilo en el taller, un PR por etapa en el repo del proyecto con la
  revisión del agente `revisor`, y merge con el OK de Lucas. El diseño y la etapa 1 van en este hilo;
  desde la etapa 2, un hilo por etapa.

## Enfoques considerados (decisión de Claude)
**1. Qué modelos**

| Enfoque | A favor | En contra |
|---|---|---|
| **Qwen3-1.7B y Qwen3-8B** (elegido) | Misma familia en dos tamaños: la comparación es limpia; la atención es la misma idea del P4, con mejoras; Apache 2.0 | Son de 2025: hay más nuevos |
| Qwen3.5-2B y 9B | Más nuevos | Desaconsejados en 4 bits; piezas especiales que en Windows no probamos |
| SmolLM3-3B o Granite 4.2-3B | Buenos en su tamaño | Más ajustados para 6 GB y sin un hermano mayor de la misma familia elegido |

Si Qwen3-1.7B no entra en la 2060, el reemplazo es su hermano menor, Qwen3-0.6B (Apache 2.0), así
la comparación sigue siendo dentro de la misma familia. Se le avisa a Lucas.

**2. Cómo se entrena**

| Enfoque | A favor | En contra |
|---|---|---|
| **TRL + PEFT + bitsandbytes** (elegido) | Es el estándar y lo que nombran los avisos; el lazo a mano ya lo hicimos en el P4 | Más cosas pasan "adentro" de la librería: el tour las abre |
| Unsloth | Más rápido y con menos memoria | Otra capa encima que tapa las piezas; queda como plan B para el 8B en Colab |
| Lazo a mano | Se ve todo | Repite el P4 y no muestra que maneja las herramientas |

**3. Cómo se corrige**

| Enfoque | A favor | En contra |
|---|---|---|
| **Correr la consulta y comparar el resultado** (elegido) | Dos consultas distintas pueden estar bien las dos | Una consulta mala puede acertar de casualidad con pocos datos |
| Comparar el texto de la consulta | Fácil | Marca mal respuestas correctas |
| Que otra IA ponga la nota de cada respuesta | Flexible | Es una opinión, y puede favorecer a un modelo |

## Cómo funciona (decidido)
- **Los ejemplos** (`text2sql/data.py`, `get_data.py`): baja, filtra y reparte en las tres pilas de
  siempre. Se queda con las consultas de solo lectura cuya base arma en SQLite y cuyo resultado no
  es vacío, ni todo nulo, ni un único 0. Estudio y simulacro salen de la parte `train`; el examen,
  de la parte `test`. Se saca del estudio cualquier ejemplo que repita la pregunta o la base de uno
  del examen o del simulacro.
  Las respuestas equivocadas que queden en el estudio y el simulacro se aceptan (son decenas de
  miles) y el README lo aclara.
- **Dos exámenes, los dos en el repo** (`exams/`, con su licencia y su origen), que quedan cerrados
  **antes de ver cualquier respuesta de un modelo** y no se cambian más:
  1. **El examen oficial: 200 preguntas**, 100 sorteadas entre todas y 100 sorteadas entre las
     difíciles (cruzan tablas, agrupan o anidan). Claude revisa una por una contra un criterio
     escrito: ¿la consulta responde lo que se pregunta, y la pregunta se entiende de una sola
     manera? Las malas se descartan (no se corrigen), queda anotado por qué y se sortea otra. Lucas
     mira 10 en la etapa 1 para entender el criterio.
  2. **El examen de la tienda: 100 preguntas nuestras** sobre la base de la demo, 50 fáciles y 50
     difíciles, que no salen de ningún conjunto de ejemplos. Dice si aprendió el oficio o solo el
     estilo de los ejemplos.
  Las notas se muestran siempre por parte (comunes, difíciles y tienda). Al lado va **cuánto puede
  ser suerte**, calculado con las respuestas de los dos modelos a las mismas preguntas. A ojo: unos
  11 puntos en cada parte de 100 y unos 8 en las 200 juntas.
- **La base de la tienda** (`shop.py`): un tostadero de café inventado que vende online. Cuatro
  tablas (clientes, productos, pedidos y renglones de pedido), un año de ventas, unos cientos de
  pedidos, generados con semilla. Nada de datos reales.
- **El corrector** (`text2sql/grading.py`): corre la consulta del modelo y la de referencia en una
  copia de la base y compara los resultados. Mismas filas, sin importar el nombre de las columnas ni
  el orden de las filas, salvo que la consulta de referencia ordene. Los números con decimales se
  comparan redondeados. Da **dos notas**: la principal, *responde la pregunta* (están todas las
  columnas correctas, aunque estén en otro orden o venga alguna de más), y la *estricta* (idéntico
  a la referencia). Así no se vende como aprendizaje lo que es copiar el estilo de los ejemplos.
  Cada error se clasifica: no devolvió una consulta, no corre, o corre y da otra cosa.
- **Un guardián** (`text2sql/sandbox.py`): lo que escribe el modelo es texto en el que no se confía.
  La base se abre en solo lectura, se permite una única consulta de lectura, con límite de tiempo y
  de filas. Tests con intentos de borrar, de adjuntar otra base y de consultas eternas.
- **Preguntarle** (`text2sql/model.py`): el mismo pedido para todos, escrito en un solo lugar:
  las tablas de la base con sus **3 primeras filas** (para que vea cómo se escriben las fechas y los
  nombres), la pregunta y "respondé solo con la consulta para SQLite". Se arma leyendo la base, igual
  para los ejemplos, el examen y la tienda. Se lee la consulta aunque
  venga adornada, para no castigar al "antes" por la forma. Sin azar: siempre la palabra más
  probable. El modo "pensar en voz alta" de Qwen3 va apagado, en el antes y en el después, y se
  aclara: prendido podría mejorar, pero tarda mucho más.
- **Responder y corregir van separados:** `answer_exam.py` (GPU, acá o en Colab) guarda las
  respuestas en un archivo; `grade_exam.py` (sin GPU) las corrige. Así el grande rinde en Colab y se
  corrige en la compu con el mismo corrector.
- **El curso** (`text2sql/training.py`, `train_lora.py`): QLoRA en 4 bits (nf4), fp16 con
  `GradScaler`, tanda chica con acumulación y *gradient checkpointing*. Solo se corrige la parte de
  la consulta, no la pregunta. Arranque: 5.000 ejemplos, una pasada, post-its de tamaño 16, `lr`
  0,0002; los valores finales salen de medir. El mejor modelo se elige por la
  pérdida en el simulacro (500 ejemplos), que es más pareja; la nota corriendo las consultas de 200
  de ellos se muestra en el camino, para verlo aprender. Perillas en un dataclass
  `TrainConfig`, con `--set nombre=valor`.
  - **Síntomas del tour:** sin memoria → tanda más chica o ejemplos más cortos; aparece `nan` →
    fp16; el estudio baja y el simulacro no → memoriza; escribe bien la forma pero la consulta
    está mal → más ejemplos, no más pasadas.
- **El grande** (`colab/train_8b.ipynb`): un cuaderno que usa los mismos archivos del proyecto (se
  suben en un `.zip`, porque el repo es privado), con la misma receta y los mismos ejemplos. Guarda
  copias en el Drive de Lucas para seguir si Colab corta la sesión. Colab no promete una GPU: si no
  alcanza, se prueba Unsloth y después Qwen3-4B, en ese orden, y se dice cuál quedó. **No se paga
  nada sin preguntar.**
- **La página** (`app/`, FastAPI, HTML a mano como el P2 y el P4): escribís una pregunta sobre la
  tienda o elegís una de ejemplo, ves las tablas de la base, y las dos respuestas con su consulta y
  su resultado. Otra sección, "el examen", muestra la tabla de notas y deja recorrer preguntas con
  lo que contestó cada modelo, incluidas las que falla el ajustado. En inglés, con botón a
  castellano; las preguntas, en inglés.
- **La demo online** (etapa 5): el modelo no entra en Render gratis (512 MB). Piso garantizado:
  página fija y gratis en GitHub Pages con respuestas **grabadas y rotuladas así**. En vivo, solo si
  se puede gratis en Hugging Face Spaces: hoy su documentación y lo que cuentan los usuarios se
  contradicen, y se confirma con la cuenta de Lucas.

## Etapas (reemplazan las del ROADMAP)
1. **El modelo tal cual viene y el examen:** instalar, preguntarle a Qwen3-1.7B, los ejemplos
   filtrados, los dos exámenes revisados, el corrector, el guardián y **la nota del "antes"**, sin y
   con ejemplos en la pregunta. *Freno:* si el "antes" del chico, en su mejor versión, pasa de 85
   de cada 100 en las difíciles, queda poco para enseñar y se decide con Lucas cómo seguir. El
   examen no se cambia. El "antes" del grande se mide en la etapa 3: si ya arranca muy alto, se
   cuenta así.
2. **El curso en la RTX 2060:** QLoRA en fp16, la curva, la nota del "después" y las perillas
   (tamaño de los post-its, cantidad de ejemplos, `lr`).
3. **El grande en Colab:** Qwen3-8B antes y después, y la tabla completa.
4. **La página del antes y después:** FastAPI, la tienda y el examen corregido.
5. **Publicarlo:** repo público, README en inglés con resumen en castellano, los post-its del modelo
   con su ficha en Hugging Face, demo, GIF, post de LinkedIn y práctica de entrevista. Nada sin el OK
   de Lucas.

El proyecto vale aunque la mejora sea chica: una medición honesta que dice "acá no convenía ajustar"
también se muestra y se defiende en una entrevista.

## Dirección visual (decisión de Claude; Lucas ve maquetas antes de la etapa 4)
**"El examen corregido":** dos hojas de examen lado a lado, letra de máquina para las consultas, y
la corrección en birome roja y verde (con ✓ y ✗, no solo color). Papel claro, sin neón ni degradés.
Los gráficos usan la misma paleta. Se diseña con frontend-design y dataviz, y se revisa con capturas.

## Lo que queda para quien construye
- El texto exacto del pedido y los 3 casos resueltos (salen del estudio, nunca del examen).
- El tope de largo de los ejemplos, el tamaño de tanda y la acumulación, según la memoria medida.
- El criterio escrito para revisar el examen, con ejemplos de preguntas descartadas.
- Las 100 preguntas de la tienda, con su consulta de referencia probada.
- La forma de los pedidos de la API y los topes para varias visitas a la vez.
