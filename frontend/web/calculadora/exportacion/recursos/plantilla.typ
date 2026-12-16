// PyGebra · plantilla del PDF (docs/exportacion.md). La escribe y la mantiene el proyecto; el documento
// generado solo la importa y le pasa datos: los textos del usuario llegan como cadenas, nunca como código.
//
// Diseños: «editorial» (libro de texto: portada, índice, secciones en página nueva en el nivel Completo)
// y «compacto» (márgenes menores, secciones seguidas, sin rellenos, pasos en más columnas).
// Libertinus Serif y Libertinus Math para leer; Source Sans 3 para la estructura. El verde de marca solo
// marca estructura y resultados; todo estado se distingue también en gris (rótulo, grosor y trazo).
//
// Contenido ancho: `ajustar` mide cada pieza. Si no cabe, la reduce hasta `minimo-legible`; si aun así
// no cabe, la deja a ese tamaño y emite `#metadata(..) <desborde>`: la composición falla (al final de
// `documento`) y las pruebas lo consultan con `typst query`. Las fórmulas largas se apilan antes en varias
// líneas alineadas en su relación y, si no basta, se parten en sus términos (`partir-formula`).

#let tinta = rgb("#1b1f1e")
#let acento = rgb("#1A6560")
#let tenue = luma(40%)
#let fondo = rgb("#EEF4F3")
#let sans = "Source Sans 3"
#let minimo-legible = 0.78

#let escalar(cuerpo, factor) = scale(factor * 100%, reflow: true, origin: left + top, cuerpo)

// Reduce lo que no cabe en el ancho disponible; nunca por debajo de `minimo-legible`. `sonda`, si se da,
// es una versión pequeña con el mismo ancho (una tabla larga con solo sus celdas más anchas): medirla
// cuesta poco, y medir la tabla entera duplicaba el tiempo y la memoria del documento.
#let ajustar-contenido(cuerpo, centrar: true, sonda: none) = layout(espacio => {
  let ancho = measure(if sonda == none { cuerpo } else { sonda }).width
  let ubicar(x) = if centrar { align(center, x) } else { x }
  if ancho <= espacio.width {
    ubicar(cuerpo)
  } else {
    let factor = espacio.width / ancho
    if factor < minimo-legible {
      [#metadata((ancho: ancho, disponible: espacio.width, contenido: repr(cuerpo).slice(0, calc.min(240, repr(cuerpo).len())))) <desborde>]
    }
    [#metadata(calc.max(factor, minimo-legible)) <escalado>]
    ubicar(escalar(cuerpo, calc.max(factor, minimo-legible)))
  }
})

// Una fórmula partida en sus cortes seguros, con tantos segmentos por línea como caben en `ancho` (medidos).
// Cada segmento empieza en un corte: una relación o un signo binario (`clase` "relation" o "binary", que
// conserva su espaciado al empezar línea) o lo que sigue a la coma de un grupo abierto (`forzado`: cada
// componente de un vector empieza línea). Sus elementos son matemática o el delimitador de un grupo abierto,
// (a: …) o (c: …): en cada línea el grupo va en lr(), así su delimitador mide lo que esa línea contiene.
// `cabeza` (lo que precede a la primera relación, si es corto) queda a la izquierda; las líneas que continúan
// se sangran tras la relación.
#let partir-formula(cabeza, segmentos, ancho) = {
  let ecuacion(c) = math.equation(block: true, numbering: none, c)
  let ancho-cabeza = if cabeza == none { 0pt } else { measure(ecuacion(cabeza.body + $&$.body)).width }
  let linea(segs, abiertos, continua) = {
    let pila = ((),) * (abiertos + 1)
    let delims = (none,) * abiertos
    for (j, (_, clase, elementos)) in segs.enumerate() {
      for (k, e) in elementos.enumerate() {
        if type(e) == dictionary and "a" in e { pila.push(()); delims.push(e.a.body) }
        else if type(e) == dictionary {
          let grupo = pila.pop()
          pila.last().push(math.lr((delims.pop(), ..grupo, e.c.body).filter(x => x != none).join()))
        } else if continua and j == 0 and k == 0 and clase != none { pila.last().push(math.class(clase, e.body)) }
        else { pila.last().push(e.body) }
      }
    }
    let quedan = delims.len()
    while pila.len() > 1 {
      let grupo = pila.pop()
      pila.last().push(math.lr((delims.pop(), ..grupo).filter(x => x != none).join()))
    }
    ((if continua { $& quad$.body } else { $&$.body }) + pila.first().join(), quedan)
  }
  let (lineas, actual, abiertos) = ((), (), 0)
  for seg in segmentos {
    let continua = lineas.len() > 0
    if actual.len() > 0 and (seg.at(0) or ancho-cabeza + measure(ecuacion(linea(actual + (seg,), abiertos, continua).at(0))).width > ancho) {
      let (contenido, quedan) = linea(actual, abiertos, continua)
      lineas.push(contenido)
      (actual, abiertos) = ((seg,), quedan)
    } else { actual.push(seg) }
  }
  lineas.push(linea(actual, abiertos, lineas.len() > 0).at(0))
  if cabeza != none { lineas.at(0) = cabeza.body + lineas.at(0) }
  ecuacion(lineas.join(linebreak()))
}

// Una fórmula en bloque que puede no caber. `apilada` es la misma fórmula cortada antes de cada
// relación de primer nivel («A + B», «= […]», «= […]») y alineada en ella: se usa si la línea no cabe.
// Si ni así cabe al mínimo legible y hay `segmentos`, se parte también en sus términos y componentes
// (`partir-formula`); lo que hasta entonces cabía conserva su presentación.
#let formula(una, apilada: none, cabeza: none, segmentos: none) = layout(espacio => {
  if measure(una).width <= espacio.width { una }
  else {
    let objetivo = if apilada == none { una } else { apilada }
    if segmentos == none or espacio.width / measure(objetivo).width >= minimo-legible { ajustar-contenido(objetivo) }
    else {
      [#metadata(segmentos.len()) <formula-partida>]
      ajustar-contenido(partir-formula(cabeza, segmentos, espacio.width))
    }
  }
})

// Ecuaciones alineadas en su primer «=» (sistemas, despejes, soluciones).
#let sistema(..lineas) = ajustar-contenido(math.equation(block: true, numbering: none,
  lineas.pos().map(l => l.body).join(linebreak())))

#let en-linea(..formulas) = align(center, ajustar-contenido(
  grid(columns: formulas.pos().len(), column-gutter: 1.4em, align: horizon, ..formulas.pos())))

#let documento(titulo: "", autor: "", institucion: "", fecha: "", ejercicios: 0, resoluciones: 0,
               papel: "us-letter", diseno: "editorial", nivel: "completo", portada: true, indice: true,
               creado: none, cuerpo) = {
  let compacto = diseno == "compacto"
  // `creado` es un día sin hora (o none): con `auto`, Typst pondría la hora actual y dos composiciones
  // del mismo contenido darían bytes distintos.
  set document(title: titulo, author: if autor != "" { (autor,) } else { () }, date: creado)
  set text(font: "Libertinus Serif", size: if compacto { 10pt } else { 10.5pt }, fill: tinta, lang: "es",
           region: "mx", number-type: "lining")
  // Un sistema o unos despejes largos pueden continuar en la página siguiente, siempre entre líneas completas.
  show math.equation.where(block: true): set block(breakable: true)
  set par(justify: true, leading: if compacto { 0.55em } else { 0.62em }, spacing: if compacto { 0.8em } else { 0.95em })
  show math.equation: set text(font: "Libertinus Math")
  set page(paper: papel, margin: if compacto { (x: 1.9cm, top: 1.9cm, bottom: 2cm) } else { (x: 2.5cm, top: 2.8cm, bottom: 2.6cm) })

  // Portada: marca, título, autoría y lo que contiene. Sin adornos de interfaz.
  if portada and not compacto {
    page(header: none, footer: none, {
      grid(columns: (auto, auto), column-gutter: 0.4em, align: horizon,
           image("marca.svg", height: 1.15em), text(font: sans, size: 12pt, weight: "semibold")[PyGebra])
      v(1fr)
      block(width: 88%, text(font: sans, size: 30pt, weight: "bold", hyphenate: false, titulo))
      v(0.9em)
      line(length: 4.2cm, stroke: 2.4pt + acento)
      v(1.4em)
      set text(size: 12pt)
      if autor != "" { text(weight: "semibold", autor); linebreak() }
      if institucion != "" { institucion; linebreak() }
      text(fill: tenue, fecha)
      v(1.4fr)
      line(length: 100%, stroke: 0.5pt + tenue)
      v(0.3em)
      text(font: sans, size: 9pt, fill: tenue)[#ejercicios #if ejercicios == 1 [ejercicio] else [ejercicios] · #resoluciones #if resoluciones == 1 [resolución] else [resoluciones] · Generado con PyGebra a partir del cuaderno de resoluciones]
    })
  }

  // Dónde se está: el ejercicio y la resolución que siguen en lo alto de la página (los últimos que empezaron
  // antes, o uno que empieza justo arriba). Una tabla o un procedimiento que continúa se reconoce sin repetir
  // títulos ni enunciados.
  // Solo consultas acotadas desde el punto actual (antes/después) y la posición del primer encabezado que sigue:
  // recorrer todos los encabezados en cada página costaba segundos y cientos de MB en documentos extensos.
  let ultimo(nivel, arriba) = {
    let siguientes = query(selector(heading.where(level: nivel)).after(here()))
    if arriba and siguientes.len() > 0 {
      let pos = siguientes.first().location().position()
      if pos.page == here().page() and pos.y < 5.2cm { return siguientes.first() }
    }
    let anteriores = query(selector(heading.where(level: nivel)).before(here()))
    if anteriores.len() > 0 { anteriores.last() } else { none }
  }
  let en-curso(arriba: true) = {
    let ejercicio = ultimo(2, arriba)
    if ejercicio == none { return none }
    let nombre = if ejercicio.supplement != [·] [Ejercicio #ejercicio.supplement] else { ejercicio.body }
    let metodo = ultimo(3, arriba)
    // La resolución en curso es del ejercicio solo si empezó después de él.
    if metodo == none { return nombre }
    let (pe, pm) = (ejercicio.location().position(), metodo.location().position())
    if pm.page > pe.page or (pm.page == pe.page and pm.y > pe.y) [#nombre · #metodo.body] else { nombre }
  }
  set page(
    header: if compacto { none } else { context {
      let aqui = here().page()
      let siguiente = query(selector(heading.where(level: 1, outlined: true)).after(here()))
      if siguiente.len() > 0 and siguiente.first().location().page() == aqui { return }
      let antes = query(selector(heading.where(level: 1, outlined: true)).before(here()))
      let derecha = en-curso()
      if derecha == none and antes.len() > 0 { derecha = antes.last().body }
      set text(font: sans, size: 8.5pt, fill: tenue)
      grid(columns: (auto, 1fr, auto), column-gutter: 0.4em, align: horizon,
           image("marca.svg", height: 0.85em), titulo, derecha)
      v(-0.5em)
      line(length: 100%, stroke: 0.4pt + luma(75%))
    } },
    footer: context {
      set text(font: sans, size: if compacto { 8pt } else { 9pt }, fill: tenue)
      if compacto {
        let donde = en-curso(arriba: false)
        grid(columns: (1fr, auto), column-gutter: 1em, if donde == none { titulo } else [#titulo · #donde],
             counter(page).display("1 / 1", both: true))
      }
      else { align(center, counter(page).display()) }
    },
  )
  if portada and not compacto { counter(page).update(1) }

  show heading.where(level: 1): it => {
    // Solo el nivel Completo del diseño editorial abre cada sección en página nueva.
    if not compacto and nivel == "completo" {
      pagebreak(weak: true)
      v(2.2cm)
    } else { v(if compacto { 1.2em } else { 1.6em }, weak: true) }
    block(sticky: true, text(font: sans, size: if compacto { 13pt } else { 22pt }, weight: "bold", hyphenate: false, it.body))
    if not compacto { block(sticky: true, above: 0.3em, line(length: 3cm, stroke: 2pt + acento)); v(1em) }
  }
  // El cuerpo del encabezado es texto («Ejercicio 12 · Título») para el índice y los marcadores;
  // aquí se compone con el número destacado.
  show heading.where(level: 2): it => block(above: if compacto { 1.4em } else { 2em }, below: 0.6em, sticky: true, {
    set text(font: sans, hyphenate: false)
    if compacto { text(size: 11pt, weight: "bold", it.body) }
    else {
      let partes = it.body.text.split(" · ")
      let titulo = if partes.len() > 1 { partes.slice(1).join(" · ") } else { "Ejercicio" }
      grid(columns: (auto, 1fr), column-gutter: 0.6em, align: (left + bottom, left + bottom),
        text(size: 19pt, weight: "bold", fill: acento, it.supplement), text(size: 13pt, weight: "bold", titulo))
    }
  })
  show heading.where(level: 3): it => block(above: 1.3em, below: 0.2em, sticky: true,
    text(font: sans, size: 9pt, weight: "bold", fill: acento, tracking: 0.05em, upper(it.body)))

  show outline.entry.where(level: 1): it => { v(0.7em, weak: true); text(font: sans, weight: "semibold", it) }

  if compacto {
    grid(columns: (1fr, auto), align: (left + bottom, right + bottom),
      text(font: sans, size: 17pt, weight: "bold", titulo),
      grid(columns: (auto, auto), column-gutter: 0.3em, align: horizon,
        image("marca.svg", height: 0.75em), text(font: sans, size: 8pt, fill: tenue)[PyGebra]))
    v(-0.4em)
    text(size: 9pt, fill: tenue, (autor, institucion, fecha).filter(x => x != "").join(" · "))
    v(-0.3em)
    line(length: 100%, stroke: 0.5pt)
  }
  if indice {
    outline(title: text(font: sans, size: if compacto { 13pt } else { 22pt })[Índice], depth: 2, indent: 1.4em)
    if not compacto { pagebreak() }
  }
  cuerpo
  // Un documento con contenido fuera del papel no se publica: la composición falla y PyGebra lo explica
  // (motor.Desborde). `typst query` pasa `desbordes: "listar"` para diagnosticar cuáles son.
  if sys.inputs.at("desbordes", default: "error") == "error" {
    context {
      let d = query(<desborde>)
      if d.len() > 0 {
        // Dónde está el primero: el ejercicio y la resolución que lo preceden (sus títulos son texto).
        let antes = query(selector(heading).before(d.first().location())).filter(h => h.body.has("text"))
        let (ejercicio, metodo) = (none, none)
        for (i, h) in antes.enumerate() { if h.level == 2 { ejercicio = i } else if h.level == 3 { metodo = i } }
        let lugar = ()
        if ejercicio != none { lugar.push(antes.at(ejercicio).body.text) }
        if metodo != none and (ejercicio == none or metodo > ejercicio) { lugar.push(antes.at(metodo).body.text) }
        panic("PYGEBRA-DESBORDE " + str(d.len()) + " EN " + lugar.join(" · "))
      }
    }
  }
}

#let seccion(titulo) = heading(level: 1, titulo)

#let ejercicio(numero, titulo, enunciado) = {
  let nombre = if numero != "" { "Ejercicio " + numero } else { "Ejercicio" }
  // El texto completo («Ejercicio 12 · Título») alimenta el índice y los marcadores del PDF.
  heading(level: 2, supplement: if numero != "" [#numero] else [·],
    if titulo != "" { nombre + " · " + titulo } else { nombre })
  if enunciado != "" {
    block(sticky: true, below: 1.1em, inset: (left: 0.9em), stroke: (left: 0.6pt + luma(70%)),
      text(style: "italic", enunciado))
  }
}

#let resolucion(herramienta, detalle) = {
  heading(level: 3, outlined: false, herramienta)
  block(sticky: true, above: 0.15em, below: 0.9em, text(font: sans, size: 8.5pt, fill: tenue, detalle))
}

#let etiqueta(texto) = block(above: 1.2em, below: 0.6em, sticky: true,
  text(font: sans, size: 9.5pt, weight: "semibold", texto))

#let presenta(cuerpo) = block(sticky: true, cuerpo)

#let paso(numero, operacion, matriz, ajustar: true) = block(breakable: false, width: 100%, {
  text(font: sans, size: 7.5pt, weight: "semibold", fill: tenue, tracking: 0.04em)[PASO #numero] + h(0.5em) + operacion
  v(0.05em)
  if ajustar { ajustar-contenido(matriz) } else { matriz }
})

#let pasos(columnas, ..lista) = grid(columns: (1fr,) * columnas, column-gutter: 1.2em, row-gutter: 1.25em, ..lista.pos())

#let operaciones(..lista) = {
  set text(size: 9.5pt)
  columns(3, gutter: 1.2em, enum(numbering: n => text(font: sans, size: 8pt, fill: tenue, str(n)), ..lista.pos()))
}

// `partes` (listas de índices de columna, cada una con las de contexto): la tabla sale entera si su medida
// real cabe al mínimo legible; si no, se compone por esos grupos con su rótulo y se emite `<partida>`. Así
// una tabla de los métodos cerrados no se parte por una estimación, y si se parte, cada fila conserva su
// contexto (n y la aproximación) junto al criterio.
#let tabla(n, encabezado, celdas, partir: true, compacto: false, ajustar: true, muestra: none, partes: none) = {
  block(breakable: partir, width: 100%, above: 0.8em, below: 1em, {
    set text(size: if compacto { 8.5pt } else { 9pt }, number-type: "lining", number-width: "tabular")
    set par(justify: false)
    let construir(enc, filas) = table(
      columns: enc.len(),
      align: (x, y) => if x == 0 { center } else { right },
      stroke: none,
      inset: (x: 5.5pt, y: 3.2pt),
      fill: (x, y) => if not compacto and y > 0 and calc.even(y) { luma(96.5%) },
      table.header(table.hline(stroke: 0.9pt + tinta),
        ..enc.map(c => text(font: sans, size: 8.5pt, weight: "semibold", c)),
        table.hline(stroke: 0.45pt + tinta)),
      ..filas,
      table.hline(stroke: 0.9pt + tinta),
    )
    let sonda-de(enc, lista) = if lista == none { none } else { construir(enc, lista) }
    if not ajustar { align(center, construir(encabezado, celdas)) }
    else if partes == none { ajustar-contenido(construir(encabezado, celdas), sonda: sonda-de(encabezado, muestra)) }
    else { layout(espacio => {
      let entera = construir(encabezado, celdas)
      let sonda = sonda-de(encabezado, muestra)
      if measure(if sonda == none { entera } else { sonda }).width * minimo-legible <= espacio.width {
        ajustar-contenido(entera, sonda: sonda)
      } else {
        [#metadata(partes.len()) <partida>]
        let tomar(lista, cols) = if lista == none { none } else { lista.chunks(n).map(f => cols.map(j => f.at(j))).flatten() }
        for (i, cols) in partes.enumerate() {
          let enc = cols.map(j => encabezado.at(j))
          etiqueta("Parte " + str(i + 1) + " de " + str(partes.len()) + " de la tabla")
          ajustar-contenido(construir(enc, tomar(celdas, cols)), sonda: sonda-de(enc, tomar(muestra, cols)))
        }
      }
    }) }
  })
}

#let grafica(archivo, pie, ancho: 86%, compacto: false) = {
  figure(image(archivo, width: if compacto { ancho * 0.9 } else { ancho }), numbering: none, supplement: none,
    caption: text(font: sans, size: 8.5pt, fill: tenue, pie))
}

// El estado de un resultado se lee en su rótulo; el trazo lo refuerza y sigue distinguiéndose en gris:
// exacto (fondo y barra continua), aproximado (barra continua, fondo tenue), sin_certificar (barra
// discontinua), sin_convergencia (barra discontinua oscura, sin fondo) e historico (barra punteada).
#let resultado(cuerpo, partir: false, compacto: false, estado: "exacto", rotulo: "Resultado") = {
  let trazos = (
    exacto: 2.4pt + acento,
    aproximado: 2.4pt + acento,
    sin_certificar: (paint: acento, thickness: 2pt, dash: "dashed"),
    sin_convergencia: (paint: tinta, thickness: 1.4pt, dash: "dashed"),
    historico: (paint: tenue, thickness: 1.6pt, dash: "dotted"),
  )
  let relleno = (exacto: fondo, aproximado: rgb("#F5F9F8")).at(estado, default: none)
  let tono = if estado in ("exacto", "aproximado", "sin_certificar") and not compacto { acento } else { tinta }
  let r = text(font: sans, size: 8.5pt, weight: "bold", fill: tono, tracking: 0.06em, upper(rotulo))
  if compacto {
    let linea = if estado in ("exacto", "aproximado") { 0.5pt + tinta } else { (paint: tinta, thickness: 0.6pt, dash: "dashed") }
    block(width: 100%, breakable: partir, above: 1em, below: 1em, inset: (x: 0pt, y: 6pt),
      stroke: (top: linea, bottom: linea), { block(sticky: true, below: 0.4em, r); cuerpo })
  } else {
    block(width: 100%, breakable: partir, above: 1.3em, below: 1.3em, inset: (left: 12pt, rest: 9pt),
      stroke: (left: trazos.at(estado, default: trazos.exacto)), fill: relleno, { block(sticky: true, below: 0.5em, r); cuerpo })
  }
}

// Un cálculo dentro de otro: sangrado y con un filete a la izquierda, como el ámbito de un desplegable anidado.
#let anidado(cuerpo) = block(width: 100%, breakable: true, inset: (left: 1em), above: 0.6em, below: 1em,
  stroke: (left: 0.6pt + luma(70%)), cuerpo)

// Una advertencia o limitación dentro de un resultado: sin marco propio, el recuadro ya la agrupa.
#let nota(nivel, cuerpo) = {
  let rotulo = (info: "Nota", advertencia: "Atención", error: "Sin resultado válido", historico: "Cálculo histórico",
    limite: "Limitación").at(nivel, default: "Nota")
  block(above: 0.75em, below: 0.75em, text(size: 9.5pt)[#text(font: sans, size: 8.5pt, weight: "bold", rotulo + ".") #cuerpo])
}

#let aviso(nivel, texto) = {
  let rotulo = (info: "Nota", advertencia: "Atención", error: "Sin resultado válido").at(nivel, default: "Nota")
  let trazo = if nivel == "error" { (paint: tinta, thickness: 0.9pt, dash: "dashed") } else { 0.5pt + luma(60%) }
  block(width: 100%, inset: 8pt, stroke: trazo, radius: 1.5pt, above: 0.9em, below: 0.9em, breakable: false,
    text(size: 9.5pt)[#text(font: sans, weight: "bold", rotulo). #texto])
}
