// Ejecuta el estadistica.js real sobre un DOM mínimo, sin navegador: el recuento bajo «Observaciones»
// y las fichas para ordenar. Lee una lista de casos por la entrada estándar y escribe lo que muestra
// cada uno. Lo usa tests/test_estadistica_entrada.py.
import fs from "node:fs";
import vm from "node:vm";

const casos = JSON.parse(fs.readFileSync(0, "utf8"));
const codigo = fs.readFileSync(new URL("../frontend/web/calculadora/static/calculadora/estadistica.js", import.meta.url), "utf8");

class Event {
    constructor(type) { this.type = type; }
}

function nodo(propiedades = {}) {
    const oyentes = {};
    return Object.assign({
        hijos: [],
        addEventListener(nombre, oyente) { (oyentes[nombre] ||= []).push(oyente); },
        dispatchEvent(evento) { (oyentes[evento.type] || []).forEach(oyente => oyente(evento)); },
        replaceChildren() { this.hijos = []; },
        append(...nuevos) { this.hijos.push(...nuevos); },
        querySelector() { return this.hijos.find(hijo => hijo.className === "estadistica-ficha") || null; },
        focus() {},
    }, propiedades);
}

const salida = casos.map(({ datos, escala = "", pulsar = false }) => {
    const fichas = nodo();
    const presentes = {
        "#id_datos": nodo({ value: datos, scrollTop: 0 }), "#id_escala": nodo({ value: escala }),
        "[data-numeros]": nodo(), "[data-recuento]": nodo(), "[data-fichas]": fichas,
    };
    const document = nodo({ querySelector: selector => presentes[selector] ?? null, createElement: () => nodo() });
    vm.runInNewContext(codigo, { document, window: nodo(), Event });
    const botones = () => fichas.hidden ? [] : fichas.hijos.filter(hijo => hijo.className === "estadistica-ficha");
    const ofrecidas = botones().map(boton => boton.textContent);
    // Como la persona: se añade la primera ficha hasta que no quede ninguna.
    for (let i = 0; pulsar && i < ofrecidas.length && botones().length; i += 1) botones()[0].dispatchEvent(new Event("click"));
    return {
        recuento: presentes["[data-recuento]"].textContent, fichas: ofrecidas,
        escala: presentes["#id_escala"].value, restantes: botones().length,
    };
});

process.stdout.write(JSON.stringify(salida));
