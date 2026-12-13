/* Medidas de la hoja de ED y Análisis vectorial: ningún valor desborda la página ni queda recortado.
   Lo que no cabe ni partido en sus espacios se desplaza en su sitio, con foco de teclado. */
(async () => {
    "use strict";
    const frame = document.createElement("iframe");
    frame.style.cssText = "width:1280px;height:700px";
    document.body.append(frame);
    const cargar = accion => new Promise(resolve => { frame.onload = () => resolve(frame.contentDocument); accion(); });
    const abrir = ruta => cargar(() => { frame.src = ruta; });
    const esperar = (condicion, detalle) => { if (!condicion) throw new Error(detalle); };
    const pausa = ms => new Promise(r => setTimeout(r, ms));
    // Un POST por caso; cada estilo reabre la resolución guardada, como desde el cuaderno.
    const guardar = async (ruta, entrada) => {
        let doc = await abrir(ruta);
        for (const [campo, valor] of Object.entries(entrada)) doc.querySelector(`#id_${campo}`).value = valor;
        doc = await cargar(() => doc.querySelector("[type=submit][data-calculo]").click());
        const pdf = doc.querySelector("a[href*='/exportar/?resolucion=']");
        esperar(pdf, doc.querySelector("#resultado")?.textContent.trim() || "Falta la resolución guardada");
        const valores = [...doc.querySelectorAll(".analisis-medidas dd")].map(dd => dd.textContent);
        return { url: `${ruta}?resolucion=${new URL(pdf.href).searchParams.get("resolucion")}`, valores };
    };
    // El caso de #189 (fracciones y radicales enormes), una longitud de arco con radicando polinómico y una cuadratura.
    const entradas = {
        "Geometría #189": ["/analisis-vectorial/geometria/", { u: "123456789/7;-2/9;5", v: "-1/987654321;3/11;0" }],
        "Curva larga": ["/analisis-vectorial/curvas/", { p: "123/7t^3-45/11t^2+t", q: "t^4/13-9/17t", intervalo: "-3/7; 11/5", parametro: "5/9" }],
        // Cuadratura de ED (#194): la respuesta va en un párrafo, con ∫ y sus límites apilados.
        "Cuadratura larga": ["/ecuaciones-diferenciales/ordinarias/", { expresion: "y′+123/7x*y=987654321/13", inicial: "-1/3; -7/5", metodo: "lineal" }],
    };
    const guardadas = {};
    let pasaron = 0;
    const casos = [];
    for (const [nombre, [ruta, entrada]] of Object.entries(entradas)) {
        casos.push([`${nombre} · se guarda`, async () => { guardadas[nombre] = await guardar(ruta, entrada); }]);
        for (const estilo of ["estudio", "minimalista", "chocolab", "belugacalc", "heyalgb"]) for (const tema of ["light", "dark"]) {
            casos.push([`${nombre} · ${estilo} · ${tema}`, async () => {
                const { url, valores } = guardadas[nombre];
                localStorage.setItem("pygebra-estilo", estilo);
                localStorage.setItem("pygebra-tema", tema);
                frame.style.width = "1280px";
                const doc = await abrir(url);
                const raiz = doc.documentElement;
                esperar(raiz.dataset.estilo === estilo && raiz.dataset.theme === tema, "Apariencia incorrecta");
                const dds = [...doc.querySelectorAll(".analisis-medidas dd")];
                esperar(JSON.stringify(dds.map(dd => dd.textContent)) === JSON.stringify(valores), "La reapertura cambió algún valor");
                for (const ancho of [320, 390, 820, 1280]) {
                    frame.style.width = `${ancho}px`;
                    // La gráfica Plotly se redimensiona con retraso y presentacion.js marca el desborde
                    // en el fotograma siguiente: se espera a que la página se asiente.
                    const cabe = () => raiz.scrollWidth <= raiz.clientWidth + 1;
                    const marcado = () => dds.every(dd => (dd.scrollWidth > dd.clientWidth + 1) === dd.hasAttribute("data-overflow"));
                    for (let t = 0; t < 30 && (t < 2 || !cabe() || !marcado()); t++) await pausa(100);
                    const donde = `${ancho} px`;
                    esperar(cabe(), `${donde}: la página se desplaza en horizontal`);
                    const tarjeta = doc.querySelector("#resultado .panel-final").getBoundingClientRect();
                    for (const dd of dds) {
                        const caja = dd.getBoundingClientRect();
                        // BelugaCalc y HeyAlgb recortan lo que sobresale de la página: también cuenta.
                        esperar(caja.left >= tarjeta.left - 0.5 && caja.right <= tarjeta.right + 0.5, `${donde}: valor fuera de su tarjeta`);
                        const desborda = dd.scrollWidth > dd.clientWidth + 1;
                        esperar(desborda === dd.hasAttribute("data-overflow"), `${donde}: data-overflow no sigue al desborde`);
                        esperar(desborda ? dd.tabIndex === 0 : !dd.hasAttribute("tabindex"), `${donde}: foco de teclado solo mientras desborda`);
                        esperar(!dd.hasAttribute("aria-label"), `${donde}: una etiqueta taparía el valor`);
                        esperar(dd.scrollHeight <= dd.clientHeight + 1, `${donde}: el valor no debe desplazarse en vertical`);
                        if (desborda) {
                            dd.focus();
                            esperar(doc.activeElement === dd, `${donde}: el valor desplazable no recibe foco`);
                            dd.scrollLeft = dd.scrollWidth;
                            esperar(dd.scrollLeft + dd.clientWidth >= dd.scrollWidth - 1, `${donde}: no se llega al final del valor`);
                            dd.scrollLeft = 0;
                        }
                    }
                    for (const radicando of doc.querySelectorAll(".analisis-medidas .radicando")) {
                        // √ en el mismo renglón que el comienzo de su radicando, y la barra dentro del valor.
                        const signo = radicando.previousSibling;
                        esperar(signo?.nodeType === 3 && signo.data.endsWith("√"), "Falta √ antes del radicando");
                        const rango = doc.createRange();
                        rango.setStart(signo, signo.length - 1); rango.setEnd(signo, signo.length);
                        const signoCaja = rango.getBoundingClientRect(), inicio = radicando.getClientRects()[0];
                        const mismoRenglon = inicio.top < signoCaja.bottom && inicio.bottom > signoCaja.top;
                        esperar(mismoRenglon && Math.abs(inicio.left - signoCaja.right) < 4, `${donde}: √ separado de su radicando`);
                        esperar(inicio.top >= radicando.closest("dd").getBoundingClientRect().top - 0.5, `${donde}: la barra del radical queda recortada`);
                    }
                    for (const integral of doc.querySelectorAll("#resultado .panel-final .integral")) {
                        // ∫ y sus límites, una sola pieza dentro de la tarjeta.
                        const piezas = integral.getClientRects(), caja = integral.getBoundingClientRect();
                        esperar(piezas.length === 1, `${donde}: ∫ separado de sus límites`);
                        esperar(integral.closest("dd") || caja.right <= tarjeta.right + 0.5, `${donde}: ∫ fuera de su tarjeta`);
                    }
                    if (ancho === 1280) esperar(dds.every(dd => !dd.hasAttribute("data-overflow")), "1280 px: ningún valor debe desplazarse");
                }
            }]);
        }
    }

    for (const [nombre, probar] of casos) {
        const fila = document.createElement("li");
        try {
            await probar();
            pasaron++;
            fila.textContent = `PASS · ${nombre}`;
        } catch (error) {
            fila.textContent = `FAIL · ${nombre}: ${error.message}`;
        }
        document.querySelector("#resultados").append(fila);
    }
    localStorage.removeItem("pygebra-estilo");
    localStorage.removeItem("pygebra-tema");
    frame.remove();
    document.querySelector("#total").textContent = `${pasaron}/${casos.length} PASS`;
})();
