# Etapa 5: publicarlo (plan de implementación)

> **Para agentes:** ejecución nativa, como en las etapas anteriores, tarea por tarea y con tests primero.
> Los pasos usan casillas (`- [ ]`) para seguir el avance.

**Objetivo:** dejar el proyecto listo para mostrar: el repo, la página con el examen grabado, el modelo
ajustado en Hugging Face con su ficha, y el post. Publicar cada cosa, **solo con el OK de Lucas**.

**Arquitectura:** nada nuevo corre en ningún servidor. La página es fija (GitHub Pages, armada en la etapa
4). `pack_adapter.py` junta los post-its del chico con su ficha (`hub/README.md`) en una carpeta lista
para subir. El código no cambia para usarlos: se bajan a la misma carpeta donde los deja el curso.

**Spec:** `docs/diseno.md` ("La demo online" y "Etapas") y el `ROADMAP.md` del taller.

## Averiguado antes de decidir (25/12, documentación de Hugging Face)
- Un Space con procesador común ya **no es gratis**: crear uno con Gradio o Docker pide el plan pago.
- Hay una excepción: una cuenta gratis con el mail verificado y **más de 30 días** puede tener hasta 2
  Spaces de Gradio con una GPU prestada (ZeroGPU). Fuente: https://huggingface.co/docs/hub/spaces-zerogpu
- Entonces la demo en vivo no sale en esta etapa: sale el piso del diseño (respuestas grabadas, rotuladas
  así, y el video). Queda como próximo paso, cuando la cuenta cumpla los 30 días.

## Decisiones técnicas
- **Se sube solo el chico.** Al grande el curso no le conviene (lo dice la tabla): publicarlo sería
  recomendar algo que nosotros no usaríamos.
- **Los post-its solos, sin fundirlos con Qwen.** Son 67 MB en vez de 3,8 GB, y se puede ver el antes y el
  después con una sola copia del modelo, que es de lo que trata el proyecto.
- **La ficha no se escribe a mano sin control:** un test compara sus notas con `exam.json`, y su ejemplo de
  uso con la hoja de `prompt.py`.
- **Licencia de los post-its: Apache 2.0**, la de Qwen3 y la de los ejercicios. El código sigue con MIT.
- **Orden para publicar:** primero el modelo, después el repo (que prende la página), y al final el post.
  Al revés, los links de la página darían 404.

## Lo que más puede fallar sin que lo note una tarea (Review Focus)
1. **El ejemplo de la ficha no anda** en una compu que no tiene este repo (tarea 1).
2. **Un número distinto** entre la ficha, el README, la página y el post (tareas 1, 2 y 4).
3. **Algo privado en el repo o en los post-its:** claves, rutas de la compu, mails (tarea 3).
4. **Exagerar:** la mejora en el café puede ser suerte, y al modelo hay que revisarle la consulta (todas).

## Tareas

### Tarea 1: el modelo listo para subir (`pack_adapter.py`, `hub/README.md`)
- [x] Tests que fallan (`tests/test_p05_hub.py`): lleva los post-its, su configuración y la ficha, y nada
  más; no acepta post-its de otro modelo o de otra versión; no pisa una carpeta con cosas; las notas de la
  ficha son las de `exam.json`; el ejemplo de la ficha usa la hoja del curso.
- [x] Implementar. Correr el ejemplo de la ficha en la 2060, afuera del repo, con la carpeta armada: anda,
  39 segundos y 2,28 GB de memoria.

### Tarea 2: README, y el link al modelo en la página
- [x] README final: qué es y qué dio en los primeros renglones, cómo usarlo sin entrenar, sin "en marcha".
- [x] La página suma el link al modelo. Probarla armada, en compu y en celular.

### Tarea 3: revisar el repo como si ya fuera público
- [x] Claves, rutas y mails en todos los commits; licencias; textos de los planes.
- [x] Revisión del agente `revisor` y arreglos.

### Tarea 4: el post
- [x] Borrador en `publicacion/p05_linkedin.md` (inglés y castellano), con cuándo y cómo publicarlo.

### Tarea 5: PR y publicar
- [x] Exportar a `text-to-sql-qlora`, rama `etapa-5`, y PR.
- [ ] Con el OK de Lucas: merge; el modelo a Hugging Face (primero privado, probarlo bajándolo, después
  público); repo público, GitHub Pages y link en la ficha del repo; probar todo desde afuera.
