(() => {
    "use strict";
    const plano = document.getElementById("plano-analisis");
    if (!plano || !window.Plotly) return;
    const datos = JSON.parse(document.getElementById("datos-plano-analisis").textContent);
    const estilo = document.documentElement;
    const color = token => getComputedStyle(estilo).getPropertyValue(token).trim();
    // Escala igual en ambos ejes sin media gráfica vacía: la altura sigue la proporción de los datos
    // (300–520 px de trazo) y el rango x crece como mucho un 20 %; si aún sobra ancho, el trazo se
    // estrecha y queda centrado (constrain: "domain").
    const MARGEN = {l: 49, r: 18, b: 70, t: 21};
    function encuadre() {
        const [x0, x1] = datos.x, ancho = x1 - x0, altoDatos = datos.y[1] - datos.y[0];
        const px = (plano.clientWidth || 640) - MARGEN.l - MARGEN.r;
        const trazo = Math.min(520, Math.max(300, px * altoDatos / ancho));
        const extra = (Math.min(altoDatos * px / trazo, 1.2 * ancho) - ancho) / 2;
        return {alto: Math.round(trazo) + MARGEN.t + MARGEN.b, x: extra > 0 ? [x0 - extra, x1 + extra] : datos.x};
    }
    // Lo que se estudia lleva la marca; el campo queda en segundo plano salvo que sea lo único trazado.
    const hayCurva = datos.series.some(s => s.tipo === "curva");
    function opciones() {
        const {alto, x} = encuadre();
        const eje = {gridcolor: color("--color-border"), zerolinecolor: color("--color-muted"), fixedrange: false};
        return {
            xaxis: {...eje, range: x, constrain: "domain", title: {text: "x"}}, yaxis: {...eje, range: datos.y, title: {text: "y"}, scaleanchor: "x"},
            font: {color: color("--color-text")}, paper_bgcolor: "transparent", plot_bgcolor: "transparent",
            margin: MARGEN, height: alto, uirevision: "inicial",
            showlegend: true, legend: {orientation: "h", x: 0, y: -0.22},
        };
    }
    function series() {
        return datos.series.map(({puntos, tipo, nombre}) => ({
            x: puntos.map(p => p?.[0] ?? null), y: puntos.map(p => p?.[1] ?? null),
            name: nombre, type: "scatter", mode: tipo === "puntos" ? "markers" : "lines", connectgaps: false,
            line: {color: color(tipo === "campo" && hayCurva ? "--color-muted" : "--color-brand"), width: tipo === "campo" ? 1.2 : 2.5},
            marker: {symbol: "diamond", size: 10, color: color("--color-warning"), line: {color: color("--color-text"), width: 1}},
            hoverinfo: tipo === "campo" ? "skip" : undefined,
        }));
    }
    plano.hidden = false;
    const config = {responsive: true, locale: "es", displaylogo: false, scrollZoom: false,
        modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d", "toImage"]};
    Plotly.newPlot(plano, series(), opciones(), config).then(() => {
        new MutationObserver(() => Plotly.react(plano, series(), opciones(), config))
            .observe(estilo, {attributes: true, attributeFilter: ["data-theme", "data-estilo"]});
    }).catch(() => { plano.hidden = true; });
})();
