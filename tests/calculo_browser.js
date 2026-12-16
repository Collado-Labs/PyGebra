/* Recorre entrada, prueba visual y reapertura con los controles de producción. */
(async () => {
    "use strict";
    const frame = document.createElement("iframe");
    frame.style.width = "1150px";
    frame.style.height = "730px";
    document.body.append(frame);
    const cargar = accion => new Promise(resolve => {
        frame.onload = () => resolve(frame.contentDocument);
        accion();
    });
    const abrir = ruta => cargar(() => { frame.src = ruta; });
    const esperar = (condicion, detalle) => { if (!condicion) throw new Error(detalle); };
    const base = "/calculo/";
    const derivadas = base + "derivadas/";
    const enlaceDerivada = doc => {
        const pdf = doc.querySelector("a[href*='/exportar/?resolucion=']");
        return `${derivadas}?resolucion=${new URL(pdf.href).searchParams.get("resolucion")}`;
    };
    const limites = base + "limites/";
    const definida = base + "integrales/definidas/";
    const guardar = async (ruta, entrada) => {
        let doc = await abrir(ruta);
        for (const [campo, valor] of Object.entries(entrada)) doc.querySelector(`#id_${campo}`).value = valor;
        const enviando = cargar(() => doc.querySelector("[type=submit][data-calculo]").click());
        doc = await enviando;
        const enlace = doc.querySelector(".resolucion-aviso a[href*='?resolucion=']");
        esperar(enlace, doc.querySelector("#resultado")?.textContent.trim() || "Falta resolución");
        return doc;
    };
    let historico;
    let pasaron = 0;
    const casos = [
        ["D10 · tangente, aproximación y reapertura", async () => {
            const doc = await guardar(derivadas, {funcion: "x²", punto: "2"});
            const svg = doc.querySelector(".calculo-svg");
            const serie = JSON.parse(doc.querySelector("#calculo-muestras").textContent);
            esperar(serie.pendiente === 4 && serie.imagen === 4, "Tangente incorrecta");
            const capa = svg.querySelector("[data-calculo-capa]");
            const rotulo = svg.querySelector('[data-calculo-eje="0"]');
            const numero = texto => Number(texto.replace("−", "-"));
            const vistaInicial = numero(rotulo.textContent);
            const slider = doc.querySelector("#calculo-distancia");
            const lectura = doc.querySelector(".calculo-grafica output");
            const anterior = lectura.textContent;
            slider.value = "5";
            slider.dispatchEvent(new Event("input", {bubbles: true}));
            esperar(lectura.textContent !== anterior && lectura.textContent.includes("pendiente secante"), "La secante no siguió el control");
            doc.querySelector("[data-calculo-zoom]").click();
            esperar(capa.hasAttribute("transform") && numero(rotulo.textContent) !== vistaInicial,
                "El enfoque debe ajustar la curva y sus rótulos");
            doc.querySelector("[data-calculo-restablecer]").click();
            esperar(!capa.hasAttribute("transform") && numero(rotulo.textContent) === vistaInicial,
                "No se restableció la vista");
            historico = enlaceDerivada(doc);
            const guardado = await abrir(historico);
            esperar(JSON.stringify(JSON.parse(guardado.querySelector("#calculo-muestras").textContent)) === JSON.stringify(serie),
                "El histórico tiene otras muestras");
            esperar(guardado.body.textContent.includes("Desde tu cuaderno"), "Falta el aviso histórico");
        }],
        ["G01 · dos ramas y círculo abierto persistido", async () => {
            const doc = await guardar(limites, {funcion: "(x²-1)/(x-1)", punto: "1", lado: "ambos"});
            const g = JSON.parse(doc.querySelector("#calculo-muestras").textContent);
            esperar(g.tramos.length === 2 && doc.querySelector('[data-marca="abierta"]'), "Falta el hueco");
            esperar(doc.body.textContent.includes("Función no definida"), "Se perdió el estado de f(1)");
        }],
        ["L12 · acercamiento en infinito con guía horizontal", async () => {
            const doc = await guardar(limites, {funcion: "(3x²−1)/(2x²+x)", punto: "+∞", lado: "ambos"});
            const g = JSON.parse(doc.querySelector("#calculo-muestras").textContent);
            esperar(g.referencia === 1.5 && g.sondeo_infinito.length === 6, "Falta la cola racional o su referencia");
            const sonda = doc.querySelector("#calculo-distancia");
            const lectura = doc.querySelector(".calculo-grafica output");
            sonda.value = "5";
            sonda.dispatchEvent(new Event("input", {bubbles: true}));
            esperar(lectura.textContent.includes("x ≈ 32") && !lectura.textContent.includes("distancia")
                && !lectura.textContent.includes("fuera del encuadre"),
                "El control debe mostrar el punto en su vista inicial");
            doc.querySelector("[data-calculo-zoom]").click();
            esperar(lectura.textContent.includes("fuera del encuadre"), "Falta el aviso de muestra recortada");
            doc.querySelector("[data-calculo-restablecer]").click();
            esperar(!lectura.textContent.includes("fuera del encuadre"), "La muestra no regresó a la vista");
        }],
        ["G10 · decimal de ocho cifras, sin editar la resolución", async () => {
            const doc = await guardar(derivadas, {funcion: "(1/3)x"});
            const modo = doc.querySelector("#numeric-mode");
            const precision = doc.querySelector("#numeric-precision");
            modo.value = "decimal";
            modo.dispatchEvent(new Event("change", {bubbles: true}));
            precision.value = "8";
            precision.dispatchEvent(new Event("change", {bubbles: true}));
            esperar(doc.querySelector(".calculo-valor").textContent.includes("≈ 0.33333333"), "No se mostró la aproximación exacta a ocho cifras");
            esperar(doc.querySelector("#resultado").dataset.resultado === "vigente", "El formato alteró el cálculo");
            const f = doc.querySelector("#id_funcion");
            f.value = "x";
            f.dispatchEvent(new Event("input", {bubbles: true}));
            esperar(doc.querySelector("#resultado").dataset.resultado === "desactualizado", "No avisa del cambio de entrada");
        }],
        ["DEC-01 · precisión elegida, reapertura y valor exacto", async () => {
            let doc = await guardar(derivadas, {funcion: "0.025000000000000000000000000001*x"});
            const elegir = (id, valor) => {
                const control = doc.querySelector(id);
                control.value = valor;
                control.dispatchEvent(new Event("change", {bubbles: true}));
            };
            const lectura = () => doc.querySelector(".calculo-valor [data-numeric]").textContent;
            elegir("#numeric-mode", "decimal");
            for (const [p, valor] of [["8", "0.02500000"], ["6", "0.025000"], ["4", "0.0250"], ["2", "0.03"]]) {
                elegir("#numeric-precision", p);
                esperar(lectura() === "≈ " + valor, p + " decimales: " + lectura());
            }
            doc = await abrir(enlaceDerivada(doc));
            esperar(doc.querySelector("#numeric-mode").value === "decimal"
                && doc.querySelector("#numeric-precision").value === "2" && lectura() === "≈ 0.03",
                "La resolución no recuperó la preferencia o el valor");
            elegir("#numeric-mode", "exacto");
            esperar(lectura() === "= 25000000000000000000000000001/1000000000000000000000000000000",
                "Se perdió el racional exacto");
        }],
        ["Primitiva nula con dominio partido", async () => {
            const doc = await guardar(base + "integrales/indefinidas/", {funcion: "0/x"});
            esperar(doc.querySelector(".calculo-valor").textContent.trim() === "F(x) = 0 + C", "Familia incorrecta");
            esperar(doc.querySelector('[data-marca="abierta"]'), "Falta el hueco en cero");
        }],
        ["G05 · integral y área geométrica", async () => {
            const doc = await guardar(definida, {funcion: "x", inferior: "-1", superior: "1"});
            const g = JSON.parse(doc.querySelector("#calculo-muestras").textContent);
            esperar(g.regiones.map(r => r.signo).join(",") === "-1,1", "Faltan contribuciones firmadas");
            esperar(doc.querySelector(".calculo-evidencia").textContent.includes("Área geométrica"), "Falta el área");
        }],
        ["Muestras anchas a 320 px · la tabla desplaza en su marco", async () => {
            localStorage.setItem("pygebra-estilo", "estudio");
            localStorage.setItem("pygebra-tema", "light");
            frame.style.width = "320px";
            const doc = await guardar(derivadas, {funcion: "(123456789/7x^5-45/11x^3+987654321/13x)/(x^2+1)", punto: "1/3"});
            doc.querySelectorAll("#calculo-tabla-muestras, #calculo-tabla-muestras details").forEach(d => { d.open = true; });
            const raiz = doc.documentElement;
            esperar(raiz.scrollWidth <= raiz.clientWidth, `La página desborda ${raiz.scrollWidth - raiz.clientWidth} px`);
            const marcos = [...doc.querySelectorAll("#calculo-tabla-muestras .procedure-table")].map(t => t.parentElement);
            esperar(marcos.length && marcos.every(m => m.matches(".table-wrap")), "Las muestras no están en su marco desplazable");
            esperar(marcos.some(m => m.scrollWidth > m.clientWidth), "El caso ya no es más ancho que el marco");
        }],
        ...["estudio", "minimalista", "chocolab", "belugacalc", "heyalgb"].flatMap(estilo =>
            ["light", "dark"].map(tema => [`${estilo} · ${tema} · histórico navegable`, async () => {
                localStorage.setItem("pygebra-estilo", estilo);
                localStorage.setItem("pygebra-tema", tema);
                frame.style.width = tema === "dark" ? "320px" : "1280px";
                const doc = await abrir(historico);
                const raiz = doc.documentElement;
                esperar(raiz.dataset.estilo === estilo && raiz.dataset.theme === tema, "Apariencia incorrecta");
                const figura = doc.querySelector(".calculo-grafica");
                const ancho = figura.getBoundingClientRect().width;
                esperar(ancho > 100 && ancho <= raiz.clientWidth, "Gráfica desborda el ancho disponible");
                const input = doc.querySelector("#calculo-distancia");
                input.focus();
                esperar(doc.activeElement === input, "El control de aproximación no recibe foco");
            }])),
        ["Sin JavaScript · conclusión, procedimiento, datos y gráfica", async () => {
            frame.setAttribute("sandbox", "allow-same-origin allow-forms");
            const doc = await abrir(historico);
            esperar(doc.querySelector("#results-title") && doc.querySelector(".calculo-svg"), "Falta resultado básico");
            esperar(doc.querySelector("#calculo-procedimiento") && doc.querySelector(".procedure-table"),
                "Faltan el procedimiento o la alternativa textual");
        }],
    ];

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
    frame.remove();
    document.querySelector("#total").textContent = `${pasaron}/${casos.length} PASS`;
})();
