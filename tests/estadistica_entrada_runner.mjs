// Ejecuta el estadistica.js real sobre un DOM mínimo, sin navegador: el recuento bajo «Observaciones»
// y las fichas para ordenar. Lee una lista de casos por la entrada estándar y escribe lo que muestra
// cada uno. Con los casos llega el data-sin-asignar del cuadro (o ninguno). Lo usa tests/test_estadistica_entrada.py.
import fs from "node:fs";
import vm from "node:vm";

const { sinAsignar, casos } = JSON.parse(fs.readFileSync(0, "utf8"));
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
        replaceChildren(...nuevos) { this.hijos = nuevos; },
        setAttribute(nombre, valor) { this[nombre] = valor; },
        append(...nuevos) { this.hijos.push(...nuevos); },
        querySelector() { return this.hijos.find(hijo => hijo.className === "estadistica-ficha") || null; },
        focus() {},
    }, propiedades);
}

// Una sola carga de la página: cada caso es volver a escribir en los dos cuadros.
const fichas = nodo();
const presentes = {
    "#id_datos": nodo({ value: "", scrollTop: 0, dataset: sinAsignar === null ? {} : { sinAsignar } }), "#id_escala": nodo({ value: "" }),
    "[data-numeros]": nodo(), "[data-recuento]": nodo(), "[data-fichas]": fichas,
};
const document = nodo({ querySelector: selector => presentes[selector] ?? null, createElement: () => nodo() });
vm.runInNewContext(codigo, { document, window: nodo(), Event });

const salida = casos.map(({ datos, escala = "", pulsar = false }) => {
    presentes["#id_datos"].value = datos;
    presentes["#id_escala"].value = escala;
    presentes["#id_datos"].dispatchEvent(new Event("input"));
    const botones = () => fichas.hidden ? [] : fichas.hijos.filter(hijo => hijo.className === "estadistica-ficha");
    const ofrecidas = botones().map(boton => boton.textContent);
    // Como la persona: se añade la primera ficha hasta que no quede ninguna.
    for (let i = 0; pulsar && i < ofrecidas.length && botones().length; i += 1) botones()[0].dispatchEvent(new Event("click"));
    return {
        recuento: presentes["[data-recuento]"].textContent, fichas: ofrecidas,
        escala: presentes["#id_escala"].value, restantes: botones().length,
        aviso: fichas.hidden ? "" : fichas.hijos.find(hijo => hijo.className === "field-help")?.textContent ?? "",
        rol: fichas.role ?? "",
    };
});

process.stdout.write(JSON.stringify(salida));
