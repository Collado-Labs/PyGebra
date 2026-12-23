/* La puerta de «Otros» y los rincones de Cálculo, Estadística, ED y AV: qué transiciones corren de verdad.
   Con movimiento reducido cada estado llega en el mismo fotograma, sin transición ni retraso;
   con movimiento normal la puerta conserva su rebote (0,6 s al abrir, 0,32 s al cerrar) y el
   gesto del panel destacado corre al llegar al área y se repite al cambiar de tema. */
(async () => {
    "use strict";
    const q = (w, s) => w.document.querySelector(s);
    const todos = (w, s) => [...w.document.querySelectorAll(s)];
    const igual = (a, b, contexto = "") => {
        if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${contexto} ${JSON.stringify(a)} != ${JSON.stringify(b)}`);
    };
    const turno = w => new Promise(resolve => w.document.hidden ? setTimeout(resolve, 60)
        : w.requestAnimationFrame(() => w.requestAnimationFrame(resolve)));
    const espera = ms => new Promise(resolve => setTimeout(resolve, ms));
    const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;

    const PUERTA = ".canal-otros :is(.d-hoja, .d-paneles, .d-luz, .d-pomo, .d-solapa, .d-resplandor, .d-molinete-puerta)";
    const hoja = w => w.getComputedStyle(q(w, ".canal-otros .d-hoja")).d;
    // Solo las transiciones que están corriendo o esperando su retraso.
    const transiciones = (w, selector) => todos(w, selector).flatMap(e => e.getAnimations())
        .filter(a => "transitionProperty" in a && a.playState !== "finished");
    // Espera a que terminen las transiciones de la pieza: un plazo fijo no basta, porque el gesto de
    // llegada del péndulo dura 0,35 s de retraso + 1,6 s y no se sabe cuánto tardó la carga.
    async function asentar(w, selector, limite = 4000) {
        const fin = Promise.all(transiciones(w, selector).map(a => a.finished));
        if (await Promise.race([fin, espera(limite).then(() => "plazo")]) === "plazo")
            throw new Error(`${selector}: transiciones sin terminar tras ${limite} ms`);
    }
    const duraciones = lista =>[...new Set(lista.map(a => a.effect.getTiming().duration))].sort((a, b) => a - b);
    // Lleva el marco a un área y devuelve su ventana en cuanto explorador.js pone el gesto, sin
    // esperar a la carga completa: un gesto de llegada breve ya podría haber terminado.
    const llegar = (w, ruta, limite = 8000) => new Promise((resolve, reject) => {
        const frame = w.frameElement, fin = Date.now() + limite;
        frame.src = ruta;
        const mirar = () => {
            const nueva = frame.contentWindow;
            if (nueva.location.pathname === ruta && nueva.document.querySelector(".destacado-escena.gesto")) resolve(nueva);
            else if (Date.now() > fin) reject(new Error(`sin gesto de llegada tras ${limite} ms`));
            else setTimeout(mirar, 5);
        };
        mirar();
    });
    // Ángulo en grados de una transformación calculada («none» es 0).
    const giro = valor => { const m = new DOMMatrix(valor === "none" ? undefined : valor); return Math.round(Math.atan2(m.b, m.a) * 180 / Math.PI); };
    // Cada rincón con gesto: área, pieza que se mueve, propiedad calculada y su valor tras el gesto.
    const RINCONES = [
        ["calculo", ".d-vagon", "offsetDistance", v => igual(v, "100%", "el vagón no llegó a la cima")],
        ["estadistica", ".d-canica", "offsetDistance", v => igual(v, "100%", "la canica no cayó en su columna")],
        ["ecuaciones-diferenciales", ".d-pendulo", "transform", v => igual(giro(v), 1, "el péndulo no se detuvo en su reposo nuevo")],
        ["analisis-vectorial", ".d-molinete", "transform", v => { if (v === "none") throw new Error("el molinete no giró"); }],
    ];

    // Tras cada cambio: con reducido, ninguna transición y el estado final ya aplicado
    // (el mismo valor que tras esperar); con normal, transiciones en marcha y el mismo final.
    async function cambio(w, selector, accion, leer, contexto) {
        accion();
        await turno(w);
        const corriendo = transiciones(w, selector);
        const inmediato = leer();
        await espera(reducido ? 150 : 1300);
        const final = leer();
        if (reducido) {
            igual(corriendo.map(a => a.transitionProperty), [], `${contexto}: transiciones con movimiento reducido`);
            igual(inmediato, final, `${contexto}: el estado no llegó en el primer fotograma`);
        } else if (!corriendo.length) throw new Error(`${contexto}: sin transición con movimiento normal`);
        return { final, duraciones: duraciones(corriendo) };
    }

    const casos = [
        ["Puerta de «Otros»: reposo, foco, salida del foco, selector abierto y cerrado", "/", async w => {
            const tarjeta = q(w, ".canal-otros .canal-enlace");
            const selector = q(w, "#selector-modulos");
            const reposo = hoja(w);
            const foco = await cambio(w, PUERTA, () => tarjeta.focus(), () => hoja(w), "foco");
            if (foco.final === reposo) throw new Error("el foco no entreabrió la puerta");
            if (!reducido) igual(foco.duraciones.includes(600), true, `rebote al abrir ${foco.duraciones}`);
            const salida = await cambio(w, PUERTA, () => tarjeta.blur(), () => hoja(w), "salida del foco");
            igual(salida.final, reposo, "la puerta no volvió a su reposo");
            if (!reducido) igual(salida.duraciones, [320], "cierre sin rebote");
            const abierta = await cambio(w, PUERTA, () => tarjeta.click(), () => hoja(w), "abrir el selector");
            igual(selector.matches(":modal"), true, "el selector no se abrió");
            if (new Set([reposo, foco.final, abierta.final]).size !== 3) throw new Error("los tres estados de la puerta no son distintos");
            const cerrada = await cambio(w, PUERTA, () => selector.close(), () => hoja(w), "cerrar el selector");
            igual(cerrada.final, w.document.activeElement === tarjeta ? foco.final : reposo, "estado tras cerrar");
        }],
        ["Rincones de Cálculo, Estadística, ED y AV en el selector: foco y salida", "/", async w => {
            const selector = q(w, "#selector-modulos");
            selector.showModal();
            await espera(reducido ? 100 : 900);
            const cerrar = q(w, ".selector-modulos-cerrar");
            for (const [area, pieza, propiedad] of RINCONES) {
                const selectorPieza = `#selector-modulos #${area} ${pieza}`;
                const leer = () => w.getComputedStyle(q(w, selectorPieza))[propiedad];
                cerrar.focus(); await espera(reducido ? 100 : 1300);
                const reposo = leer();
                const foco = await cambio(w, selectorPieza, () => q(w, `#selector-modulos #${area} .modulo-enlace`).focus(), leer, `${area}: foco`);
                if (foco.final === reposo) throw new Error(`${area}: el foco no movió su rincón`);
                const salida = await cambio(w, selectorPieza, () => cerrar.focus(), leer, `${area}: salida`);
                igual(salida.final, reposo, `${area}: no volvió a su reposo`);
            }
            selector.close();
        }],
        ...RINCONES.map(([area, pieza, propiedad, comprobar]) =>
            [`Destacado de ${area}: el gesto de llegada`, "about:blank", async w => {
                w = await llegar(w, `/areas/${area}/`);
                const selectorPieza = `.destacado-escena ${pieza}`;
                const llegada = transiciones(w, selectorPieza);
                if (reducido) igual(llegada.map(a => a.transitionProperty), [], "transiciones con movimiento reducido");
                else {
                    // El gesto corre siempre, tras el retraso que deja asentarse la llegada.
                    if (!llegada.length) throw new Error("el gesto de llegada no corre");
                    igual([...new Set(llegada.map(a => a.effect.getTiming().delay))], [350], "retraso de la llegada");
                    await asentar(w, selectorPieza);
                }
                comprobar(w.getComputedStyle(q(w, selectorPieza))[propiedad]);
            }]),
        // La cuenta del ábaco vuelve a llevarse mientras la cámara se acerca al pergamino.
        ["Destacado de sistemas numéricos: el gesto se repite al cambiar de tema", "/areas/sistemas-numericos/", async w => {
            const piezas = ".destacado-escena :is(.diorama, .d-cuenta)";
            const leer = () => w.getComputedStyle(q(w, ".destacado-escena .d-cuenta")).transform;
            if (!reducido) await asentar(w, piezas);
            const final = leer();
            const tema = q(w, ".destacado-escena").dataset.tema;
            const otro = todos(w, ".destacado-cuerpo").find(c => c.dataset.tema !== tema);
            q(w, `a.indice-item[data-id="${otro.dataset.id}"]`).focus();
            igual(q(w, ".destacado-escena").dataset.tema, otro.dataset.tema, "el tema no cambió");
            // getAnimations() resuelve el estilo: se lee en el mismo turno, sin depender de los fotogramas.
            const corriendo = transiciones(w, piezas);
            if (reducido) {
                igual(corriendo.map(a => a.transitionProperty), [], "transiciones con movimiento reducido");
                igual(leer(), final, "la cuenta no quedó llevada al instante");
            } else {
                igual(duraciones(corriendo), [550, 700], "la cuenta o el reencuadre perdieron su transición");
                if (leer() === final) throw new Error("la cuenta no volvió a su reposo para repetir el gesto");
                await asentar(w, piezas);
                igual(leer(), final, "la cuenta no volvió a llevarse");
            }
        }],
    ];

    localStorage.clear();
    localStorage.setItem("pygebra-estilo", "estudio");
    localStorage.setItem("pygebra-tema", "light");
    localStorage.setItem("pygebra-sonido", "off");
    let passed = 0;
    for (const [nombre, ruta, test] of casos) {
        const frame = document.createElement("iframe");
        frame.style.cssText = "width:1280px;height:800px";
        frame.src = ruta; const cargado = new Promise(resolve => { frame.onload = resolve; });
        document.body.append(frame); await cargado; frame.onload = null; await turno(frame.contentWindow);
        const item = document.createElement("li");
        const modo = reducido ? "reducido" : "normal";
        try { await test(frame.contentWindow); passed++; item.textContent = `PASS · ${modo} · ${nombre}`; }
        catch (error) { item.textContent = `FAIL · ${modo} · ${nombre}: ${error.message}`; }
        document.querySelector("#resultados").append(item); frame.remove();
    }
    document.querySelector("#total").textContent = `${passed}/${casos.length} pruebas DOM correctas`;
})();
