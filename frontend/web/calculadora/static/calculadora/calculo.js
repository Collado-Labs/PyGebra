(() => {
    "use strict";
    const datos = JSON.parse(document.querySelector("#calculo-muestras").textContent);
    const figura = document.querySelector(".calculo-grafica");
    const svg = figura.querySelector("svg");
    const [a, b, inferior, superior] = datos.ventana;
    const px = x => 42 + (x - a) / (b - a) * 520;
    const py = y => 253 - (y - inferior) / (superior - inferior) * 234;
    const capa = svg.querySelector("[data-calculo-capa]");
    const rotulos = svg.querySelectorAll("[data-calculo-eje]");
    // Punto decimal y signo menos, como el resto de PyGebra y los rótulos que trae el servidor.
    const cifras = n => {
        const f = new Intl.NumberFormat("en", {maximumSignificantDigits: n, useGrouping: false});
        return {format: v => f.format(v).replace("-", "−")};
    };
    const formato = cifras(7);
    const eje = cifras(4);
    const controlesVista = figura.querySelector("[data-calculo-controles]");
    const acercar = controlesVista.querySelector("[data-calculo-zoom]");
    const restaurar = controlesVista.querySelector("[data-calculo-restablecer]");
    let encuadre = datos.ventana;
    // La lupa amplía la curva, no los puntos: su radio se compensa (los trazos, con non-scaling-stroke).
    const puntos = Array.from(capa.querySelectorAll("circle"), c => [c, Number(c.getAttribute("r"))]);
    const radios = s => puntos.forEach(([c, r]) => c.setAttribute("r", r / s));

    function enfocar(x0, x1, y0, y1) {
        const sx = (b - a) / (x1 - x0);
        const sy = (superior - inferior) / (y1 - y0);
        capa.setAttribute("transform", `translate(42 19) scale(${sx} ${sy}) translate(${-px(x0)} ${-py(y1)})`);
        radios(Math.sqrt(sx * sy));
        const valores = [x0, x1, y0, y1];
        rotulos.forEach(rotulo => { rotulo.textContent = eje.format(valores[rotulo.dataset.calculoEje]); });
        acercar.setAttribute("aria-pressed", "true");
        encuadre = valores;
        figura.dispatchEvent(new Event("calculo-encuadre"));
    }

    controlesVista.hidden = false;
    acercar.addEventListener("click", () => {
        const ancho = (b - a) * .60;
        const alto = (superior - inferior) * .60;
        const x = datos.punto ?? (a + b) / 2;
        const y = datos.imagen ?? datos.referencia ?? (inferior + superior) / 2;
        const x0 = Math.max(a, Math.min(b - ancho, x - ancho / 2));
        const y0 = Math.max(inferior, Math.min(superior - alto, y - alto / 2));
        enfocar(x0, x0 + ancho, y0, y0 + alto);
    });
    restaurar.addEventListener("click", () => {
        capa.removeAttribute("transform");
        radios(1);
        const valores = datos.ventana;
        rotulos.forEach(rotulo => { rotulo.textContent = eje.format(valores[rotulo.dataset.calculoEje]); });
        acercar.setAttribute("aria-pressed", "false");
        encuadre = valores;
        figura.dispatchEvent(new Event("calculo-encuadre"));
    });

    const controles = figura.querySelector("[data-calculo-sondeo]");
    if (!controles) return;
    const lado = controles.querySelector("select");
    const distancia = controles.querySelector("input");
    const sonda = svg.querySelector("[data-sonda]");
    const secante = svg.querySelector("[data-secante]");
    const salida = controles.querySelector("output");

    function mostrar() {
        const muestras = datos.sondeo_infinito ?? datos.sondeos[lado.value];
        distancia.max = muestras.length - 1;
        const [x, y] = muestras[Number(distancia.value)];
        const cx = px(x);
        const cy = py(y);
        sonda.setAttribute("cx", cx);
        sonda.setAttribute("cy", cy);
        sonda.setAttribute("visibility", "visible");
        const d = Math.abs(x - datos.punto);
        let lectura = `x ≈ ${formato.format(x)} · f(x) ≈ ${formato.format(y)}`;
        if (!datos.sondeo_infinito) lectura += ` · distancia ≈ ${formato.format(d)}`;
        if (datos.imagen !== null && figura.dataset.operacion === "derivada") {
            const m = (y - datos.imagen) / (x - datos.punto);
            if (Number.isFinite(m)) {
                secante.setAttribute("d", `M${px(datos.punto)},${py(datos.imagen)} L${cx},${cy}`);
                lectura += ` · pendiente secante ≈ ${formato.format(m)}`;
            }
        }
        const [x0, x1, y0, y1] = encuadre;
        if (x < x0 || x > x1 || y < y0 || y > y1) lectura += " · fuera del encuadre";
        distancia.setAttribute("aria-valuetext", datos.sondeo_infinito
            ? `x aproximadamente ${formato.format(x)}` : `Distancia aproximada ${formato.format(d)}`);
        salida.textContent = lectura;
    }

    controles.hidden = false;
    figura.addEventListener("calculo-encuadre", mostrar);
    lado?.addEventListener("change", mostrar);
    distancia.addEventListener("input", mostrar);
    mostrar();
})();
