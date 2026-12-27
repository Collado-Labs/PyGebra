# Cuaderno de resoluciones

[Índice de documentación](README.md) · [Arquitectura](arquitectura.md)

Cada resolución válida de la interfaz visual se anota sola en un cuaderno local. Desde
**Resoluciones** (cabecera) se consulta, se busca por nombre, resultado, ejercicio o
proyecto, se filtra por herramienta y fecha, se renombra, se elimina y se organiza en
**Proyecto → Sección → Ejercicio → Resoluciones**. Abrir una resolución lleva a su
herramienta con los datos, el resultado y el procedimiento originales, sin volver a calcular.

![Un proyecto extenso con sus secciones contraídas en WebView2](capturas/resoluciones/secciones-contraidas.jpg)

## Uso

- **Guardar.** Al calcular, el aviso del resultado dice en una línea qué pasó y dónde está:
  *Guardada en tu cuaderno*, *Ya estaba en tu cuaderno* (recalcular lo mismo no la repite),
  *Añadida a Ej. 7 · Guía 2* (tras añadirla) o el motivo si no se pudo guardar. *Desde tu
  cuaderno* queda solo para las consultas históricas (`?resolucion=`).
- **Una resolución, varios lugares.** Una resolución es el documento matemático; cada
  ejercicio que la usa tiene una **referencia** propia con su orden y su inclusión en el
  documento. Desde su menú *Más*, *Añadir también a otro…* la reutiliza en cualquier
  ejercicio de cualquier proyecto sin copiarla (puede estar incluida en un proyecto y
  excluida en otro) y *Mover a otro ejercicio…* cambia solo ese lugar: ambos abren un paso
  que dice dónde está, a dónde irá y qué pasará antes de aplicar (si el destino ya la tiene,
  no se repite); *Desvincular de este
  ejercicio* quita solo ese lugar (sin lugares, queda en **Sueltas**); *Eliminar la
  resolución…* la borra del cuaderno y de todos sus lugares tras una confirmación que
  enumera dónde se usa.
- **Elegir un destino.** El mismo selector en todas partes (menú de proyectos abiertos, aviso
  del resultado, barra del cuaderno, mover o añadir una resolución, *Mover a…* de
  Organizar): **Proyecto → Sección → Ejercicio**. La sección solo aparece si el proyecto
  tiene secciones (con *Sin sección* cuando hay ejercicios fuera de ellas); el ejercicio se
  busca por número o título; debajo se lee el destino completo («Práctica › Guía 2 ›
  Ejercicio 20») y, donde se puede, se crea un ejercicio nuevo en el proyecto y la sección
  elegidos. Los ejercicios independientes aparecen como su propio grupo. Por dentro se usan
  ids: «Ej. 20» de dos proyectos, o un ejercicio sin número, nunca se confunden. Sin
  JavaScript es un solo desplegable agrupado por «Proyecto › Sección».
- **Selección en el cuaderno.** Las casillas, «marcar el ejercicio o el día» y la barra
  *Añadir a · Eliminar…* trabajan sobre la misma selección. Con JavaScript, la barra solo
  aparece (fija abajo) cuando hay algo marcado; sin él, está siempre a la vista.
- **Reabrir.** Si cambias los datos de una resolución reabierta y calculas, se anota una
  resolución nueva; la original no se sobrescribe.
- **Sin perder el sitio.** Con JavaScript, las acciones del cuaderno se aplican sin recargar
  y conservan el desplazamiento, el foco, lo desplegado, los filtros y la selección; lo
  hecho aparece en un aviso breve abajo (también para el lector de pantalla) y las
  confirmaciones, en un diálogo. Sin JavaScript todo funciona con formularios y vuelve a la
  misma página.
- **Cabecera.** Resoluciones usa las clases de Buscar y muestra su nombre desde 1600 px.
  Hasta 640 px y mientras las áreas están en la cabecera con poco espacio (1180–1439 px;
  BelugaCalc las lleva en su riel), Buscar, Tema y Opciones también quedan en icono, como
  ya hacía HeyAlgb, cuyas pestañas se compactan en ese tramo. Con fuentes más anchas que
  Segoe UI (Linux, zoom) las áreas o la marca quedaban debajo de los botones; el runner
  `resoluciones` lo comprueba de 481 a 1600 px en los cinco estilos.

## Proyectos

Un proyecto es un trabajo que se construye poco a poco (una práctica, una guía, una tarea
de clase) y el borrador persistente de su documento.

- **Crear y preparar.** *Nuevo proyecto* pide solo un nombre (los ejercicios previstos son
  opcionales) y lo deja abierto como destino; las secciones son opcionales y se crean
  después, si hacen falta. *Preparar varios* acepta números y rangos («1-20, 21a, 30»), sin repetir
  los existentes, en una sección existente o en una nueva; desde cada sección, *Preparar
  ejercicios aquí* la deja elegida. *Nuevo ejercicio* crea uno con número, título,
  enunciado y sección.
- **Organizar.** La barra *Organizar*, siempre a mano (fija en pantallas anchas), elige
  ejercicios por número: «4», «3-22», «20-29, 35, 40-44». Un rango sigue el orden natural
  de la numeración (3-22 incluye 3a, no 22a); no distingue mayúsculas y admite guiones
  largos. Las casillas de cada fila suman ejercicios (Mayús + clic marca un tramo). Antes
  de aplicar se ve cuántos y cuáles (también en el mapa); un número inexistente o un rango
  al revés se informan y bloquean, y los huecos de un rango o un número repetido se avisan.
  Acciones: *Mover a…* (proyecto y sección con el selector, también una sección nueva o
  *Sin sección*; sin elegir un ejercicio), quitar del proyecto (quedan independientes),
  incluir o excluir del documento y eliminar ejercicios (siempre con confirmación; sus
  resoluciones siguen en el cuaderno). La barra se pliega sin perder lo escrito ni lo
  marcado, y recuerda si estaba plegada.
- **Ordenar.** Cada sección, ejercicio y resolución tiene un asa: se arrastra con el ratón
  (el elemento sigue al puntero y se coloca en vivo; desplazamiento automático cerca de los
  bordes, bajo la cabecera y la barra Organizar fijas; entre secciones; sobre una sección
  contraída, al final de ella; Esc cancela) o, con el foco, se mueve con ↑ ↓ Inicio Fin.
  El elemento arrastrado se levanta (sombra y borde de marca), los vecinos se apartan con
  una transición breve (FLIP con Web Animations, sin retrasar la posición real) y, al
  soltar, el elemento se resalta un instante. Con `prefers-reduced-motion` no hay
  transiciones. *Editar → Posición* coloca un ejercicio en un puesto de su
  sección, y *Subir*/*Bajar* funcionan sin JavaScript. *Ordenar por número* aplica el orden
  natural (2 < 10, 3a < 3b, 4.1 < 4.10). Con una vista filtrada (*Sin resolución*, *Con
  resolución*), soltar junto a un ejercicio lo coloca junto a él en el orden completo; los
  ocultos no se mueven. El orden es el del documento.
- **Secciones plegables.** Cada sección (y *Sin sección*, cuando hay otras) se contrae con su
  chevrón o su título; contraída conserva título, cantidad de ejercicios, cuántos tienen
  resolución, su icono de documento, el asa y *Editar*. *Expandir todo* despliega secciones y
  resoluciones; *Contraer todo* las contrae. Lo plegado se recuerda por proyecto en este
  equipo (también tras cada acción) y no cambia el documento ni su orden. Pulsar un
  ejercicio en el mapa o en el índice abre su sección, lo lleva a la vista y lo resalta.
  Las resoluciones de un ejercicio se despliegan con su propio chevrón.
- **Proyectos abiertos y destino.** El menú junto a las migas dice el único destino de los
  nuevos cálculos (proyecto y ejercicio) y lista los proyectos abiertos (con búsqueda si
  son muchos; cada uno recuerda su último ejercicio) para cambiar con un clic o cerrarlos
  sin eliminarlos. *Cambiar de ejercicio o crear uno* usa el selector jerárquico, de este o
  de otro proyecto (elegir un ejercicio decide su proyecto). Cambiar de proyecto o cerrar uno
  deja el menú abierto, con *Cambiar de ejercicio* desplegado y el foco en el ejercicio; en
  una herramienta solo se actualizan el menú y las acciones del aviso, sin recargar la página
  ni perder el resultado. Elegir un ejercicio lo cierra. Es una sola columna que se
  adapta a la ventana, sin desplazamiento horizontal ni listas con scroll propio. Tras calcular, el aviso
  ofrece **Añadir a Ej. N** (un clic) u **Otro ejercicio**. Nada se añade solo. Todo vive en
  el cuaderno, no en el navegador: sobrevive al cierre de la app.
- **Menús contextuales.** Las acciones secundarias son menús compactos con icono, una opción
  por renglón (con una nota breve cuando hace falta) y la destructiva aparte, en su color:
  el «⋯» de cada tarjeta de proyecto, el de cada resolución (cambiar el nombre, mover, añadir
  también, desvincular, eliminar) y el de la barra del proyecto (ordenar por número). Los
  formularios (editar un proyecto, cambiar un nombre) se despliegan solo al elegir la
  opción. *Expandir todo* y *Contraer todo* son botones de icono; *Subir*/*Bajar* solo se
  ofrecen sin JavaScript, donde no hay asas.
- **Gestionar desde la tarjeta.** En el cuaderno, cada tarjeta de proyecto tiene un menú
  discreto (⋯): abrir, trabajar en él, editar nombre y previstos, cerrar si está abierto y
  eliminar. Eliminar se confirma diciendo qué pasa con sus secciones, ejercicios y
  resoluciones (nada se pierde); cerrar no elimina nada.
- **Mover y quitar sin perder nada.** *Editar → Ubicación* lleva un ejercicio a otra
  sección, a otro proyecto o fuera de todos. Quitar una sección deja sus ejercicios en el
  proyecto; eliminar un proyecto los deja independientes; eliminar un ejercicio quita su
  número, título y enunciado, y sus resoluciones siguen en el cuaderno.
- **Borrador del documento.** Cada sección, ejercicio y referencia tiene su icono de
  documento (una hoja con la esquina doblada; fuera, tachada y con el texto *Fuera*), que
  no se confunde con las casillas de elegir. El borrador puede llevar *todos los ejercicios
  incluidos* o *solo los que tienen resoluciones incluidas* (preferencia del proyecto).
  Cuenta ejercicios, resoluciones y los que aún no tienen ninguna incluida, y su índice es
  exactamente lo que exportará el PDF. Excluir nunca borra.
- **Inclusión efectiva.** Cada elemento guarda su propia preferencia; una sección excluida
  deja fuera su contenido sin tocar esas preferencias (al volver a incluirla todo queda
  como estaba). La página lo dice: la sección muestra «fuera del documento con todo su
  contenido», sus ejercicios y resoluciones «fuera del documento por su sección» (o «por su
  ejercicio») con su icono atenuado, y con *solo los que tienen resoluciones incluidas* un
  ejercicio sin ninguna dice «sin resoluciones incluidas». Contadores, mapa e índice cuentan
  la inclusión efectiva.
- **Progreso.** Cuenta ejercicios *con alguna resolución* sobre los previstos: tener una no
  significa que el ejercicio esté completo. El **mapa** dibuja una casilla por ejercicio en
  el orden del documento (rellena = con resolución, punteada = por preparar, atenuada =
  fuera del documento) y enlaza a cada uno.

## Dónde se guarda

| Situación | Archivo |
| --- | --- |
| App de escritorio | `%LOCALAPPDATA%\PyGebra\resoluciones.sqlite3` |
| Navegador de desarrollo (`manage.py runserver`) | `%LOCALAPPDATA%\PyGebra\resoluciones-desarrollo.sqlite3` |
| `ALGEBRA_RESOLUCIONES` definida | La ruta indicada (worktrees, diagnóstico) |
| Suite y runners de navegador | Un temporal propio (`tests/__init__.py`) |

Fuera de Windows, la carpeta es `~/.local/share/PyGebra`. WebView2 sigue en modo
privado: el cuaderno no depende de su perfil, lo escribe Django.

## Arquitectura

```text
POST herramienta → vista (sin cambios) → TemplateResponse(contexto)
                   └─ ResolucionesMiddleware.process_template_response
                        └─ servicio.guardar → contrato.documento → almacen.guardar
GET herramienta?resolucion=<id>[&tras=anadida&en=<ejercicio>]
                   └─ la vista arma su página vacía (no calcula)
                   └─ servicio.reabrir: formulario y resultado guardados en el mismo contexto
/resoluciones/…    └─ views_resoluciones: páginas y acciones (solo metadatos)
/resoluciones/proyectos/<id>/seleccion/?numeros=… → vista previa JSON de Organizar
```

| Módulo (`frontend/web/calculadora/resoluciones/`) | Responsabilidad |
| --- | --- |
| `contrato.py` | Documento versionado, codificación exacta, huella y validación al leer. |
| `almacen.py` | SQLite (biblioteca estándar): tablas, migraciones, huellas, referencias, orden, proyectos abiertos, límites y recuperación. |
| `organizacion.py` | Árbol, documento, progreso, destino activo y selección por números y rangos. |
| `registro.py` | Un `Adaptador` por herramienta: qué guardar, cómo reabrir y cómo leer esquemas anteriores. |
| `servicio.py` | Guardar un contexto válido y prepararlo para reabrir; el aviso. |
| `middleware.py` | Enlaza lo anterior con las vistas sin modificarlas. |

Ninguna vista, motor ni formulario de herramienta cambió. La plantilla común
`layouts/herramienta.html` incluye `components/resolucion_aviso.html`; `base.html`
incluye `components/proyecto_activo.html` junto a las migas (context processor
`proyecto_activo`, una sola conexión por página). `resoluciones.js` envía los formularios
del cuaderno con `fetch`, reemplaza `<main>` con la respuesta (la misma página PRG) y
restaura el contexto; si algo falla, envía el formulario de la forma normal.

El selector de destino es `components/destino.html` (y `_destino_secciones.html` para el
nivel proyecto y sección), alimentado por `organizacion.destinos()`, que lee el árbol en
una sola consulta y solo si la página dibuja un selector (`SimpleLazyObject` en el context
processor). Los valores son [identidades](#identidad-de-ejercicios-proyectos-y-secciones)
(`ejercicio`) o `p:<proyecto>:s:<sección|nueva|>`; la vista los valida con `_lugar` y nunca
adivina un destino que ya no existe.

**Arrastrar.** Al reordenar en vivo, mover el elemento en el DOM libera la captura del
puntero (`lostpointercapture`); por eso los oyentes de `pointermove`/`pointerup` van en el
documento, filtrados por `pointerId`, y no en el asa (con ellos en el asa, el arrastre
quedaba colgado con el borde punteado en WebView2 con el ratón real).

### Base de datos (versión 3)

```text
proyectos(id, nombre, objetivo, creado, abierto, ejercicio_activo → ejercicios SET NULL, solo_con_resolucion)
secciones(id, proyecto → proyectos ON DELETE CASCADE, titulo, posicion, incluir)
ejercicios(id, nombre, numero, enunciado, proyecto → SET NULL, seccion → SET NULL, posicion, incluir, creado)
resoluciones(id, huella UNIQUE, ruta, herramienta, nombre, creado, usado, documento)
referencias(id, resolucion → resoluciones CASCADE, ejercicio → ejercicios CASCADE,
            posicion, incluir, creado, UNIQUE (ejercicio, resolucion))
ajustes(clave, valor)        -- activo_proyecto: el destino de los nuevos cálculos
instancias(numero AUTOINCREMENT, tabla, fila, marca, UNIQUE (tabla, fila))
                             -- la identidad de cada ejercicio, proyecto y sección
```

`instancias` la escriben tres disparadores `AFTER INSERT` (`instancia_ejercicios`,
`instancia_proyectos`, `instancia_secciones`), así que también registra las altas de una
versión anterior de PyGebra que use el mismo archivo. Se añadió **sin cambiar
`user_version`**: v0.22.0 la ignora y sigue abriendo el cuaderno. Para qué sirve:
[Identidad de ejercicios, proyectos y secciones](#identidad-de-ejercicios-proyectos-y-secciones).

**Preparar un archivo.** Al abrirlo por primera vez, `_pendientes` dice qué le falta:
migraciones (`almacen.MIGRACIONES`), las cuatro piezas de identidad y un registro por cada
ejercicio, proyecto y sección que ya existía. Todo se aplica en **una sola transacción**
(`BEGIN IMMEDIATE`, comprobación, `COMMIT`) o en ninguna: si algo falla, el cuaderno queda
como estaba y la página dice por qué y qué hacer. El registro histórico solo lee tabla e id;
no cambia ni una fila existente. En un cuaderno de 240 MB tarda unos 3 s, una vez.

**La copia.** Si el archivo ya tenía algo, antes del primer cambio se copia completo a
`resoluciones.v<N>-respaldo.sqlite3` (o `-2`, `-3`…: nunca se pisa una anterior). Se escribe
como `.parcial` con la API de respaldo de SQLite, que incluye lo que siga en un diario WAL; se
vuelve a abrir, se comprueba (`integrity_check`, `foreign_key_check` y versión), se sincroniza
con el disco y solo entonces recibe su nombre. Si después el cambio falla, la copia se retira.

**Lo que no se entiende no se toca.** Solo hay dos estados buenos: sin identidades o con las
cuatro piezas intactas y su secuencia al día. Con cualquier otro (un disparador que falta, la
secuencia atrasada…) el cuaderno no se abre ni se arregla solo: quien lo dejó así pudo repetir un
registro. Una prueba fija el texto exacto de esas piezas: cambiarlo exige una migración nueva.

- **v2** añadió proyectos, secciones, numeración, orden e inclusión.
- **v3** separa la organización del documento histórico: reconstruye `resoluciones` sin
  `ejercicio`, `posicion` ni `incluir` (SQLite no quita columnas con `REFERENCES`), crea
  una referencia por cada resolución que estaba en un ejercicio con su orden y su
  inclusión, y pasa el ejercicio activo a `proyectos.ejercicio_activo` (el proyecto activo
  queda abierto). La tabla nueva se renombra después de borrar la anterior, así que
  `DROP TABLE` no dispara borrados en cascada. Los documentos y las huellas no cambian.

Integridad: borrar una resolución borra sus referencias; borrar un ejercicio borra sus
referencias (las resoluciones quedan); una referencia repetida o hacia un ejercicio que ya
no existe es un `Conflicto` (nada cambia y la página lo dice), nunca una corrupción. El
contrato de los documentos no cambia (sigue en v1): la organización vive en las tablas.

## Contrato `pygebra.resolucion` v1

```json
{"contrato": "pygebra.resolucion", "version": 1, "app": "0.20.3",
 "creado": "2026-11-28T00:17:41-06:00",
 "herramienta": {"id": "matriz-inversa", "nombre": "Matriz inversa", "ruta": "matriz-inversa", "esquema": 1},
 "entrada": {"orden": ["2"], "celda_A_0_0": ["2"], "metodo": ["gauss_jordan"]},
 "resultado": {"resultado": {"invertible": true, "determinante": "1", "inversa": [["3", "-1"], ["-5", "2"]], "pasos": []}},
 "resumen": "A es invertible · det(A) = 1",
 "grafica": null}
```

- **`entrada`**: los campos tal como se enviaron, sin el token CSRF.
- **`resultado`**: los datos que el servicio de la herramienta calculó, por clave de
  contexto. Son datos, no HTML: matrices, pasos, tablas, clasificaciones y textos.
  Los racionales llegan como cadenas exactas (`formatear_exacto`) y los floats con
  todas sus cifras (`repr`).
- **Etiquetas de tipo**: `$fraccion`, `$decimal`, `$real` (±∞, NaN), `$conjunto` y
  `$dict` (claves no textuales). `contrato.decodificar` las restaura.
- **`grafica`** guarda la serie y su encuadre en los [métodos de raíces](fiabilidad-raices.md#gráfica-archivada).
  El procedimiento ya está en `resultado`.
- **`esquema`** versiona los datos de una herramienta, incluida su gráfica.
- **`herramienta.id`** identifica la familia del catálogo. **`herramienta.ruta`**
  identifica el adaptador canónico (`biseccion`, `regla-falsa`, `newton-raphson`,
  `secante`). Si varios métodos usan la misma ruta, el selector forma parte de
  `entrada`, como `metodo` en Jacobi y Gauss-Seidel. Las rutas antiguas que
  atiende el mismo adaptador usan su ruta canónica.

### Huella e identidad histórica

`contrato.huella(..., ruta=...)` calcula SHA-256 del JSON compacto
`[herramienta.id, herramienta.ruta, herramienta.esquema, entrada_relevante]`, con
claves ordenadas y codificación UTF-8. De la entrada se excluyen el token, las
firmas, los botones y los campos de presentación en `Adaptador.ignorar`. Se
recortan los espacios exteriores de cada valor y se conserva el orden de sus
listas. `contrato.huella(...)` conserva el cálculo antiguo de tres elementos.

SQLite busca primero la huella canónica bajo `BEGIN IMMEDIATE`. La búsqueda
por huella antigua exige la misma familia y ruta en la fila, un documento
legible y que su familia, ruta, esquema y entrada produzcan la huella canónica
esperada. Al reutilizar una fila se actualiza su fecha de uso. Se conservan
su ID, sus bytes, su huella almacenada y sus referencias. La lectura y la
reapertura tampoco cambian la fecha de uso. El índice `UNIQUE` y la
transacción coordinan guardados simultáneos con la misma identidad.

El esquema de SQLite continúa en 3 y el sobre JSON en 1. Una resolución
cuyo guardado se omitió por la colisión original únicamente puede obtenerse
realizando otro cálculo.

### Fichas del cuaderno

El adaptador obtiene la respuesta general sin recortes. Cuando hay varias
respuestas, `destacar` elige la que contesta la pregunta. Derivadas prioriza
la evaluación o su diagnóstico, las primitivas con constante muestran la
familia y Gradiente y Campos priorizan los valores en el punto. Si una fórmula
no cabe en 160 caracteres, la ficha remite al resultado completo. La búsqueda
conserva también la respuesta general, incluso si la ficha muestra otro dato.

En documentos nuevos, `resumen` guarda esa presentación breve. En los anteriores,
el lector reconoce la presentación general por coincidencia con los datos del
propio documento. Solo identifica como «Extracto histórico» el prefijo de 160
caracteres de una respuesta **más larga** que puede reconstruir del archivo.
Conserva los textos que no reconoce. La lectura de Regla falsa sin resumen
sigue usando su aproximación o diagnóstico guardado.

Esta proyección se puede aplicar en memoria al mismo ID. Se conservan los esquemas,
los lectores anteriores y la huella porque la respuesta, el procedimiento y la
gráfica siguen siendo los mismos. Repetir la entrada actualiza el último uso.
El documento y sus referencias se mantienen intactos.

## Robustez y recuperación

| Situación | Comportamiento |
| --- | --- |
| Bloqueo de otra ventana, permisos o disco | `AlmacenNoDisponible`. El resultado se muestra igual con «no se guardó»; el archivo no se toca. |
| Archivo que no es SQLite, `SQLITE_CORRUPT`/`SQLITE_NOTADB` o `quick_check` ≠ ok | Se renombra a `resoluciones.apartado-AAAAMMDD-HHMMSS.sqlite3` (con sus diarios), se crea uno nuevo y el cuaderno lo informa. Si no se puede renombrar, no se toca. Ver [varias ventanas](#un-archivo-dañado-y-varias-ventanas). |
| Fila con JSON inválido o de otro contrato | Se lista como «No se puede abrir» y se puede eliminar. |
| Documento de una versión más reciente | Se conserva intacto; esta versión no lo interpreta. |
| Base con `user_version` mayor | No se modifica (`AlmacenFuturo`). |
| No se puede preparar (sin espacio, solo lectura, otra ventana ocupándolo, copia que no se verifica) | No cambia nada; la página dice el motivo y qué hacer (`AlmacenExplicado`). Nunca se trata como un archivo dañado. |
| Identidades incompletas o alteradas, al abrir o con el cuaderno en uso | No se abre ni se modifica; la página dice qué falta. No se reponen. |
| Un ejercicio, proyecto o sección sin su registro | Se ve y el cuaderno lo avisa, pero no se puede cambiar, ni quitar la sección o el proyecto que lo contiene. No se le inventa uno. |
| `esquema` con adaptador de lectura | Se abre con el procedimiento y el significado archivados. |
| `esquema` sin adaptador de lectura | Se abre con sus datos en el formulario; calcular es decisión del usuario. |
| La plantilla no puede mostrar un documento | Se muestra la página sin resultado y el aviso de registro dañado. |

### Un archivo dañado y varias ventanas

Dos ventanas pueden descubrir el mismo daño y una tardar más en actuar. Para que no aparte el cuaderno
nuevo de la otra, `Almacen._apartar`:

1. toma el turno: una transacción exclusiva sobre `resoluciones.lock`, un archivo vacío que solo sirve para
   eso. Si el proceso muere, el sistema lo suelta;
2. vuelve a abrir el cuaderno. Si ya está sano, lo usa y no aparta nada;
3. elige un nombre que nadie use (`-2`, `-3`… dentro del mismo segundo): nunca pisa un apartado anterior;
4. copia los diarios que queden y comprueba la copia. Va antes de renombrar porque, en cuanto el archivo falta,
   quien empiece otro hace que SQLite los borre;
5. renombra el archivo dañado.

Si algo falla o el proceso muere, el dañado está entero en su sitio o ya apartado con sus diarios. Una versión
anterior de PyGebra abierta a la vez no respeta este turno.

**Restaurar una copia.** Cierra **todas** las ventanas de PyGebra, pon la copia en el lugar de
`resoluciones.sqlite3` (sin los `-journal`, `-wal` o `-shm` del anterior) y vuelve a abrir. Se
pierde lo posterior a la copia. Cambiar el archivo con PyGebra abierto no está admitido ni protegido.

Límites: 4 MB por documento y 256 MB por cuaderno. Al superarlos no se guarda y se
avisa; nada se borra automáticamente.

La consola aplica la misma regla a su historial (`frontend/terminal/historial.py`):
un ejercicio ilegible se omite, se conservan los demás y los ajustes, y se avisa
cuántos se omitieron. Antes, uno solo hacía perder todo el historial de la sesión.

## Incorporar una herramienta

Añadir su entrada a `registro.ADAPTADORES` (clave: nombre de la ruta Django) y su caso
a `CASOS` en `tests/test_resoluciones.py`; la prueba exige que el HTML reabierto sea
idéntico al original.

```python
"nombre-de-ruta": Adaptador(
    ("resultado",),                       # claves del contexto que forman el resultado
    resumen=lambda c: c["resultado"]["…"],  # una línea para el cuaderno
),
```

Dos campos opcionales cubren lo que no es un cálculo puro:

- `entrada(contexto, entrada)` sustituye la entrada archivada cuando el POST lleva más de lo
  necesario. La tabla de frecuencias guarda la columna usada y no el CSV completo.
- `editables` nombra las claves del resultado que la persona decide **después** de calcular, como
  su interpretación o los colores de una gráfica. `Almacen.editar_resultado(id, ruta, cambios)`
  las cambia en la misma resolución sin tocar lo calculado ni la huella. Repetir el cálculo las
  recupera. Si lo que cambia es un texto que la persona leyó antes de escribir, pasa también
  `partida={clave: huella}` (`contrato.huella_texto`): si el guardado ya es otro, lanza
  `EdicionPosterior` y no cambia nada. La `marca` dice qué ficha es; la partida, qué texto tenía.

Si cambia la forma o el significado del resultado archivado, sube el `esquema` de la
herramienta. Los documentos anteriores sin lector se abren con su entrada y ofrecen
calcular de nuevo. Si se pueden mostrar tal como se calcularon,
`anteriores={esquema: función}` los lee en la forma actual
con su significado histórico, sin recalcular (la huella incluye el esquema, así que un
cálculo nuevo nunca se confunde con uno antiguo).

Para los cambios de la consolidación v0.22.0, consulta la
[política de compatibilidad y los casos de regresión](consolidacion-022-compatibilidad.md).

### Operaciones con matrices (expresiones múltiples) e Independencia lineal

Ambas están registradas desde la integración de los PR #164 y #166, sin tocar sus
vistas, formularios ni motores:

- **Operaciones**: guarda `resultados` (una fila por expresión con su resultado
  estructurado o su error), `resultado` y `hay_resultados`. `errores_parciales=True`
  permite anotar un lote con filas erróneas; `preparar` quita de cada fila el nodo del
  AST, que no es un dato, y `formulario` repone al reabrir los errores de evaluación que
  la vista añadió junto a cada campo. La entrada guardada es la original: varias
  expresiones en un campo, separadas por línea o «;» (#167), se vuelven a repartir al
  reabrir igual que al calcular. El nombre indica cuántas expresiones acompañan a la
  primera («Operaciones · A + B (+2)»).
- **Operaciones · esquema 2 (MAT-09)**. El mensaje de las igualdades entre vectores
  lineales distingue vectores constantes iguales, el vector cero y constantes
  distintas, también cuando se cancelan los términos simbólicos. Los valores que
  aparecen en el mensaje se toman de los operandos evaluados y conservan sus
  fracciones exactas. La estructura de `resultado` y `resultados`, el veredicto y
  los pasos se conservan.
  La huella incluye el esquema para que calcular otra vez la misma entrada guarde
  el mensaje corregido en una resolución nueva. Las repeticiones del esquema 2 se
  deduplican entre sí. El esquema 1 se lee tal como se archivó, sin recalcular,
  reescribir sus mensajes ni alterar IDs, huellas o referencias.
- **Independencia lineal**: guarda su `resultado` de presentación (planteamiento,
  matrices, pasos, rango, relación de dependencia). La clave `resolucion` de su contexto
  es del backend; por eso el aviso del cuaderno usa `resolucion_cuaderno`.

### Raíces e iterativos con criterios de tolerancia (#167)

- **Raíces** (Bisección, Regla falsa, Newton-Raphson, Secante) pasan al **esquema 2**:
  `resultado` lleva `criterio` (absoluto, relativo o porcentual) y `valor_criterio`, y
  `datos_raices` la función y la tolerancia originales. Los documentos del esquema 1 se
  calcularon con el criterio absoluto: `_raices_v1` los lee así (`criterio="absoluto"`,
  sin `valor_criterio`) y se muestran con los mensajes con los que se calcularon. Antes de
  este adaptador, una Regla falsa guardada antes de #167 se abría como dañada.
- **Iterativos** guardan también `datos_iterativos` (método, sistema y tolerancia
  originales). Sus documentos anteriores siguen abriéndose idénticos.
- La huella cuenta la entrada tal como se escribió («0.01%» o «0.0001» y el selector de
  criterio): una resolución porcentual nunca se confunde con una absoluta.

## Exportación a PDF

Un proyecto es el borrador del documento. [Exportar a PDF](exportacion.md) recorre
`organizacion.documento(proyecto, ejercicios, secciones, referencias)`, el mismo árbol que
muestra el índice del borrador: secciones → ejercicios con número, título y enunciado →
referencias incluidas, en el orden guardado y con la preferencia del proyecto (todos los
ejercicios incluidos o solo los que tienen resoluciones incluidas). Lee cada resolución con
`servicio.leer(ficha, texto)`, el mismo estado de lectura (abierta, antigua, futura, dañada,
sin herramienta) y los mismos adaptadores con que se reabre en su herramienta; un documento
cuya `herramienta.ruta` no coincide con la de su ficha se trata como dañado. Las referencias
apuntan al ID de SQLite. La identidad del adaptador está en `herramienta.ruta` y su familia en
`herramienta.id`. La entrada y el resultado conservan el cálculo íntegro. Las
gráficas salen de `contrato.grafica_archivada(doc)`: no necesita capturas, ni el DOM, ni
recalcular. El almacén expone el resumen de lectura (`registro.resumen_lectura(doc)`) en sus
metadatos. El [contrato de raíces](fiabilidad-raices.md#datos-para-el-cuaderno-y-el-futuro-exportador)
detalla la procedencia y el significado de cada campo. Cada herramienta del registro tiene su
presentador editorial; [incorporar una herramienta](exportacion.md#incorporar-una-herramienta)
explica qué añadir.

Para Operaciones, los esquemas 1 y 2 comparten el formato de las filas y los pasos.
El PDF puede consumir `mensaje`, los dos lados y sus pasos directamente del
resultado archivado. En el esquema 1, el mensaje histórico puede describir un
vector constante igual no nulo como cero. Los valores archivados de los lados y
el veredicto conservan el resultado del cálculo. Un proyecto sigue exportando la
resolución a la que apunta su referencia, incluso si se volvió a calcular la entrada.
El PDF cita ese mensaje como histórico y escribe la explicación que corresponde a los
lados y al veredicto archivados ([Exportar a PDF](exportacion.md#fidelidad-matemática)).

## Verificación

- `tests/test_resoluciones.py`: contrato; almacén (persistencia, duplicados,
  límites, fila y archivo dañados, bloqueo temporal, base futura); **referencias**
  (reutilizar sin copiar, mover con unión, desvincular, conflictos, eliminar ejercicio o
  resolución); migración v1 → v3, **v2 → v3** (documentos y huellas idénticos, orden,
  exclusión y ejercicio activo conservados, `foreign_key_check` limpio) y migraciones
  fallidas sin efectos; las 15 rutas guardadas una vez y reabiertas idénticas; raíces del
  esquema 1 leídas como absolutas; tolerancia porcentual frente a absoluta; expresiones en
  líneas de un campo; **rangos** (combinaciones, orden natural, inválidos, ambiguos,
  demasiado largos); **lotes** (3-22 en una operación, combinados, sección nueva, excluir,
  eliminar con confirmación, otro proyecto, quitar del proyecto, errores sin cambios);
  colocar lejos, entre secciones y con filtros; **proyectos abiertos** tras reiniciar;
  reutilizar en dos proyectos con inclusión independiente; borrador con su preferencia y
  árbol del PDF; un proyecto de 64 ejercicios en menos de 3 s; `volver` local y sin
  repetir mensajes; consola.
- `tests/test_resoluciones_identidad.py`: **identidad** con los formularios del HTML real: página
  vieja, recreación idéntica en el mismo segundo, lotes mixtos, marcas ausentes o contradictorias,
  fichas históricas, dos conexiones entre la comprobación y la escritura, y una segunda herramienta
  con texto. También **lugares**: ordenar, excluir, mover y quitar desde una página vieja cuando otra
  ficha heredó la referencia o la misma pasó a otro ejercicio.
- `tests/test_resoluciones_destinos.py`: **identidad de ejercicios, proyectos y secciones**. Envía,
  sobre piezas sustituidas, todos los botones, destinos elegibles y arrastres que ofrece cada página
  (los enumera del HTML: una acción nueva entra sola), con sus controles vigentes; confirmaciones
  antiguas, lotes mixtos, números escritos, dos conexiones, envíos con solo el número y números en el
  límite de JavaScript y de SQLite. El reloj y el azar están parados: una pieza borrada y vuelta a
  crear es idéntica en todo menos en ser otra. También un ejercicio vivo que **otra ventana llevó a otra
  lista**: qué se rechaza, qué sigue valiendo y los controles con la página al día.
- `tests/test_resoluciones_instancias.py`: **preparación del archivo** (cada pieza con su registro, un
  error en cada orden, un proceso que muere a medias, cuatro a la vez, un lector que no suelta el
  archivo, solo lectura, sin espacio, WAL, copias que no se verifican, piezas alteradas o ausentes, v1 y
  v2), **el registro alterado con el cuaderno en uso** (cada pieza, todos los formularios y un cálculo; la
  sustituta y sus resoluciones siguen ahí) y **aperturas** (reinicio, copia restaurada, otro cuaderno,
  archivo apartado por este u otro proceso, todos los formularios).
- `tests/test_resoluciones_recuperacion.py`: **un archivo dañado y varias ventanas**, con procesos reales
  que se detienen justo antes de apartarlo: la retrasada (en el mismo segundo y en otro), cuatro a la vez,
  una que muere antes o después de renombrar, sin permiso, sin espacio y con nombres ya usados.
- `tests/resoluciones_browser.py`/`.js` (45 casos, en la selección de CI): aviso
  guardada/añadida, reabrir, selección, renombrar con Enter, eliminar en diálogo y
  Cancelar, flujo sin JavaScript, proyecto completo (crear, preparar, trabajar aquí,
  calcular, añadir con un clic, buscar ejercicio en el menú), excluir, mover con teclado y
  con arrastre, **Organizar** (vista previa, errores, Mayús + clic, aplicar y eliminar),
  **excluir en el ejercicio 56 sin volver arriba** (misma posición, desplegado y foco) y
  controles estables al abrir *Editar* o *Preparar varios*, **dos ventanas** (borrar, añadir y
  renombrar desde una página vieja; actuar sobre un ejercicio o un proyecto sustituido, sobre uno que otra
  ventana llevó a otra lista, o desde una página de antes de reiniciar, con y sin JavaScript), los cinco
  estilos en claro y oscuro, cabecera de 481 a 1600 px y móvil (paneles dentro de la pantalla).
- WebView2 real con ratón de confianza (CDP `Input.dispatchMouseEvent`, la misma vía de
  entrada que el ratón físico: reprodujo el fallo antes de corregirlo): arrastrar dentro de
  una sección, entre secciones, secciones contraídas, resoluciones de un ejercicio,
  desplazamiento automático hacia abajo y hacia arriba bajo la barra fija y soltar sobre
  una sección contraída.
- WebView2 real (`desktop.py` con `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` y CDP): excluir
  en el ejercicio 55 sin moverse de sitio, Organizar a una sección nueva, mover con el
  teclado, trabajar en un ejercicio; cerrar y reabrir la app conserva destino, proyectos
  abiertos con su ejercicio, orden, secciones y exclusiones.
- Migración real: una copia de un cuaderno v2 de prueba (proyecto de 64 ejercicios, tres
  resoluciones, una excluida, Ej. 20 activo) y un cuaderno con las 15 rutas generado con
  el código anterior pasan a v3 con documentos idénticos byte a byte.

### Integridad del cuaderno de raíces

El runner `cuaderno_raices` pasa por el formulario HTTP, SQLite y las trazas
visibles de Plotly. Compara los 801 pares de cada serie, comprueba el
encuadre, recorre una tangente de Newton sin raíz certificada y verifica una
discontinuidad. Una copia sintética identifica su procedencia con
`y[397] = 314159` y `y[398] = null`. El zoom y la edición del formulario
histórico preservan las muestras y la reapertura conserva ID, huella y el
SHA-256 de los bytes del documento. Los casos sin muestras válidas conservan
su procedimiento y avisan al usuario. El runner comprueba las peticiones
al endpoint de gráficas y forma parte de CI.

```powershell
uv run --locked python -m unittest tests.test_resoluciones
uv run --locked node tests/navegador.mjs cuaderno_raices
uv run --locked python -m tests.cuaderno_raices_browser --webview2
```

El último comando abre el mismo runner en una ventana WebView2 privada en
Windows. Cada ejecución del runner usa un cuaderno temporal.

Para comprobar documentos auténticos, se ejecutó
[`tests/medir_integridad_cuaderno.py`](../tests/medir_integridad_cuaderno.py) con
`--generar` desde copias de los commits `b91732e`, `5d6427b` y `40cff49` que
producen esquemas de raíces 1, 2 y 3. Por ejemplo, desde el worktree de la
corrección en PowerShell:

```powershell
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$script = (Resolve-Path 'tests/medir_integridad_cuaderno.py').Path
New-Item -ItemType Directory -Force build/antes | Out-Null
$carpeta = (Resolve-Path build/antes).Path
foreach ($base in @('b91732e', '5d6427b', '40cff49')) {
    New-Item -ItemType Directory -Force "$carpeta/$base" | Out-Null
    git archive --format=tar -o "$carpeta/$base.tar" $base
    tar -xf "$carpeta/$base.tar" -C "$carpeta/$base"
    Push-Location "$carpeta/$base"
    try {
        & $python -c "import runpy; runpy.run_path(r'$script', run_name='__main__')" --generar "$carpeta/$base.json"
    } finally { Pop-Location }
}
& $python -m tests.medir_integridad_cuaderno --comprobar "$carpeta/b91732e.json" "$carpeta/5d6427b.json" "$carpeta/40cff49.json"
```

`--comprobar` carga copias del documento y su huella en otra base temporal.
Añade referencias en un proyecto y verifica que las consultas conserven
bytes, IDs, huellas, posiciones y referencias. Confirma que una nueva
resolución de raíces se guarda con su esquema actual, mientras que Matriz
inversa conserva su ID al repetir el cálculo con la huella histórica.
`--medir 40` mide guardar, repetir y reabrir Regla Falsa y Matriz inversa
con el cliente de Django. Para comparar con la base, ejecútalo con
`runpy` desde la copia de `40cff49`, igual que el comando `--generar`.

![Antes y después: barra del proyecto y Organizar](capturas/resoluciones/comparar-proyecto.jpg)

![Antes y después: menú de una resolución](capturas/resoluciones/comparar-mas.jpg)

![Antes y después: editar un ejercicio](capturas/resoluciones/comparar-editar.jpg)

![Antes y después: menú de una tarjeta de proyecto](capturas/resoluciones/comparar-tarjeta.jpg)

![Antes y después: ejercicios independientes sin resoluciones y barra de selección](capturas/resoluciones/comparar-cuaderno.jpg)

![El menú sigue abierto tras cambiar de proyecto en una herramienta](capturas/resoluciones/menu-tras-cambiar.jpg)

![Secciones plegables y Organizar en los cinco estilos, claro y oscuro](capturas/resoluciones/estilos-navegacion.jpg)

![Menú de proyectos abiertos con el selector jerárquico](capturas/resoluciones/proyectos-abiertos.jpg)

![Mover una resolución a otro proyecto: dónde está, destino completo y qué pasará](capturas/resoluciones/mover-entre-proyectos.jpg)

![Aviso tras calcular](capturas/resoluciones/aviso-guardada.jpg)

![Aviso tras «Añadir a Ej. 7»](capturas/resoluciones/aviso-anadida.jpg)

![Editar como hoja inferior a 390 px](capturas/resoluciones/proyecto-movil.jpg)

![Proyecto en WebView2 real tras reiniciar la app: destino, proyectos abiertos y selección](capturas/resoluciones/webview2-proyecto.jpg)

![El cuaderno: proyectos, sueltas y la barra «Añadir a»](capturas/resoluciones/cuaderno.jpg)

## Limitaciones conocidas

- v0.22.0 y anteriores siguen reconociendo ejercicios, proyectos y secciones solo por su número: mientras
  se usen, sus propias páginas viejas conservan ese riesgo, también en un cuaderno ya preparado.
- Al reiniciar la app, lo que quedara a medio escribir en una pestaña del cuaderno no se puede enviar:
  la página pide volver a elegir.
- Si el contexto de una herramienta trae un objeto que no es dato, la resolución no se
  anota y el aviso lo dice; las 15 rutas registradas están cubiertas por las pruebas.
- Arrastrar una resolución la ordena dentro de su ejercicio; para llevarla a otro ejercicio
  o proyecto se usa su menú (*Mover a otro ejercicio…*). Con el teclado, el asa mueve
  dentro de su sección; para cambiar de sección, *Organizar* o *Editar*.
- Lo plegado se recuerda en el almacenamiento local de la ventana (por proyecto), no en el
  cuaderno: es una preferencia de vista de este equipo.
- *Editar → Ubicación* de un ejercicio ofrece las secciones de su proyecto y los demás
  proyectos (sin su sección); para elegir proyecto y sección a la vez, *Organizar → Mover a…*.
- Los ejercicios sin número no se eligen escribiendo: se marcan en la lista.
- Una referencia comparte el nombre de su resolución; renombrar la cambia en todos sus
  lugares.
- *Preparar varios* crea hasta 200 ejercicios de una vez.
- La página de un proyecto de 64 ejercicios pesa unos 600 KB (los paneles de edición y
  sus formularios van en la página para funcionar sin JavaScript); responde en menos de
  0,1 s en local.
- En una gráfica reabierta, el zoom y el desplazamiento recorren las muestras
  archivadas. Fuera de su encuadre puede verse un tramo vacío. Al reabrir una raíz
  del esquema 1, se muestra el MathML que se haya guardado junto al resultado y
  el procedimiento.
- «Comparar ambos» de Reducción por filas es una sola resolución con los dos métodos.
- La búsqueda filtra los metadatos en Python: sencilla y suficiente con el límite de
  256 MB; si el cuaderno creciera mucho, convendría un índice en SQLite.

## Identidad de una ficha

El número de una ficha no la identifica para siempre: al borrar la última, SQLite lo vuelve a usar.
Por eso cada alta, de cualquier herramienta, guarda en su documento una `instancia` aleatoria. Repetir
el cálculo conserva la ficha y su `instancia`; borrarla y repetirlo crea otra. Las fichas anteriores no
la tienen y se reconocen por fecha de creación y huella, sin reescribirlas. No cambia el esquema de la
base ni el contrato: las versiones anteriores ignoran la clave. La `marca` que devuelve el almacén es
una de las dos, y dice qué ficha es, no qué texto tiene: cambiar la interpretación no la cambia.

**En el cuaderno**, cada casilla, formulario y confirmación envía `ids` como `número:marca` en un solo
campo, desde la primera selección. Añadir, eliminar, renombrar, mover y quitar de un ejercicio
(`SOBRE_FICHAS`) comprueban todas las marcas y escriben en la misma transacción: si falta una, no
coincide o su ficha ya no existe, no se aplica nada del lote ni se crea el ejercicio, y el aviso lo
dice. Al confirmar nunca se vuelve a pedir la marca al almacén: se compara con la que se eligió.

**En un ejercicio**, el número de una referencia tampoco basta: se reutiliza igual, y la misma referencia
puede pasar a otro ejercicio. Cada control envía su **lugar**, `referencia:ejercicio:ficha:marca`
(`Almacen.lugar`), tal como lo mostraba la página. Ordenar (arrastrar, flechas, *Subir* y *Bajar*) envía
además el del vecino. Incluir, ordenar, mover y quitar comprueban los lugares y escriben en la misma
transacción (`_lugares`); si uno ya no es el mismo, no cambia nada y el aviso lo dice. Ordenar nunca
lleva una resolución a otro ejercicio: para eso está *Mover a otro ejercicio…*. La página anuncia el
movimiento solo cuando el cuaderno lo aplicó, con la posición o la sección que muestra la página
devuelta: otra ventana pudo cambiar la lista mientras tanto.

**En las herramientas**, el aviso y sus enlaces llevan la marca de la ficha en todas. Lo que depende de
`Adaptador.editables` (volver a la hoja sin perder el texto escrito) sale de `aviso.con_texto`, no del
nombre de la ruta: otra herramienta con texto lo recibe al declarar sus `editables`. El borrador, el
guardado (también el de colores) y la exportación comprueban `marca`. Las direcciones sin ella (reabrir
y exportar) funcionan como antes. Al añadir desde el aviso, la dirección de vuelta lleva la marca y el
ejercicio: solo dice «Añadida a…» si esa ficha sigue allí, aunque se abra más tarde.

La propia hoja se arma con la identidad de lo que leyó o guardó: el alta, la repetición y la
reapertura toman la marca y el texto en la misma operación, y `_aviso` confirma al final que el
número sigue siendo de esa ficha. Si otra ventana la borró o la reemplazó, o no se puede
confirmar, la página conserva la tabla y el texto en solo lectura, sin número ni acciones.

## Identidad de ejercicios, proyectos y secciones

Su número también vuelve a usarse al borrar el último. Por eso cada uno tiene un registro en
`instancias` con un `numero` que **no se repite nunca en ese cuaderno** (`AUTOINCREMENT`: SQLite recuerda
el mayor aunque se borre) y una `marca` aleatoria, que lo separa además de los de otros cuadernos. La
garantía es el número; la marca es complementaria. Editarlo, moverlo u ordenarlo no cambia su registro.

Los formularios envían esa **identidad**, `número:registro-marca`. Las consultas del almacén la devuelven
en `ident` y solo `almacen._identidad` decide cómo se forma. Es texto de principio a fin: JavaScript nunca
la convierte en número. Las direcciones, las anclas y los `id` de la página llevan solo el número. El
lugar de una resolución (`lugar`) lleva dentro la del ejercicio.

Cada POST del cuaderno es **una sola transacción**: primero comprueba todo lo que nombra y después
escribe. Si algo ya no es lo que era, no cambia nada y la página dice «No cambió nada: la página estaba
desactualizada…». Se comprueba:

- **la pieza**, con `_numero`. Un formulario que solo trae el número se rechaza, aunque exista;
- **el destino completo**, con `_lugar`: proyecto y sección. Una sección que ya no está es un rechazo, no
  «Sin sección»;
- **la pertenencia**, si la acción depende de ella (abajo): el ejercicio sigue en la lista o en el proyecto
  donde lo mostraba la página, y el vecino junto al que se suelta, en la suya;
- **la página**: si el proyecto que muestra ya no existe, se rechaza y se vuelve al cuaderno.

Otra ventana también puede **llevar un ejercicio a otro sitio** sin borrarlo: es el mismo, pero la página ya
no lo muestra donde está. Decide de qué depende la acción:

| Depende de | Acciones | Si otra ventana lo movió |
|---|---|---|
| La **lista** (proyecto y sección, o ninguna) | La *Posición* de *Editar*, *Subir* y *Bajar*, arrastrar y flechas | Se rechaza todo el envío, también el nombre |
| El **proyecto** de la página, o ser independiente en la del cuaderno | *Trabajar en…*, *Eliminar ejercicio* y su confirmación, incluir, *Organizar* | Se rechaza si salió de él; cambiar de sección no importa |
| Solo el **ejercicio** | Su número, nombre y enunciado, llevarlo a un destino elegido, elegirlo en el selector de proyecto y ejercicio, añadirle resoluciones | Vale esté donde esté |

La lista viaja en `lista` («p:…:s:…», con las identidades) y la comprueba `_en_su_lista`; el proyecto,
`_en_la_pagina`. Una posición que no se tocó no se comprueba ni se aplica.

En *Organizar*, un número escrito puede pasar a otro ejercicio. La vista previa envía en `vistos` la
identidad de los que mostró; si al aplicar no son los mismos, se vuelve a mostrar. En *Editar*, la
ubicación sin tocar significa «donde está»: guardar el nombre no deshace un traslado de otra ventana.
Desde una herramienta, el aviso sale en su propia página y el resultado sigue a la vista.

Un registro solo se da en el alta o al preparar el archivo; nunca después, porque se lo daría a lo que hoy
tenga ese número. **Si a una pieza le falta el suyo**, se ve pero no se cambia: el envío que la nombra se
rechaza entero y lo dice. Tampoco cambia de rebote: no se puede quitar la sección ni el proyecto que la
contiene, porque la llevaría a otro sitio o la borraría. Su posición sí puede correrse, porque es relativa a
las demás de la lista.

**Las piezas que mantienen el registro** (la tabla, sus tres disparadores y su secuencia) se comprueban al
abrir y otra vez en cada escritura, ya con el archivo reservado (`Almacen.transaccion`). Sin ellas, quien
hereda un número heredaría también el registro. Si algo falta o cambió con el cuaderno en uso, no se escribe
nada, ni siquiera un cálculo nuevo, y tampoco se repone: la página dice qué pieza es. Solo una apertura prepara
un archivo, y únicamente si no tiene ninguna. Esta comprobación no recorre los ejercicios; las piezas sin
registro se cuentan solo al abrir.

### Aperturas

Una copia restaurada trae las mismas identidades que el original: nada de lo que guarda distingue una
historia de la otra. Por eso cada formulario que cambia el cuaderno lleva además `apertura`, un valor que
el servidor crea al abrir el archivo y que **solo vive en su memoria**. Cada POST lo comprueba antes que
nada, también si no nombra ninguna pieza. Si no coincide o falta, no cambia nada: «No cambió nada: el
cuaderno se volvió a abrir…».

Cambia al reiniciar la app, al usar otro cuaderno y al apartar un archivo dañado, aunque lo aparte otro
proceso (se compara el archivo del disco en cada conexión). No cambia con las operaciones normales ni
entre ventanas. La página lleva la apertura con la que **empezó** a leer; si el archivo cambia mientras se
arma, no podrá escribir. Los formularios de cálculo no la llevan: guardar un resultado añade una
resolución nueva y no nombra nada. En Estadística la llevan la interpretación y los colores; al
rechazarlos, el texto escrito sigue en la página para copiarlo.

No protege de sustituir el archivo mientras PyGebra lo usa. Restaurar una copia se hace con
[todo cerrado](#robustez-y-recuperación).
