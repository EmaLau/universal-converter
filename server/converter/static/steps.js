/* Catene di operazioni sui PDF: l'elenco dei passaggi con le loro opzioni, usato dalla pagina principale
   (strumento "Più operazioni in fila") e dalla pagina /admin (catene salvate).
     const ed = StepsEditor({tools, formats}); box.append(ed.node); ed.set(steps); ed.get() -> passaggi, o null se manca qualcosa
   tools = strumenti di GET /api/pdf; formats = risposta di GET /api/formats. */
"use strict";
const StepsEditor = ({tools, formats, first = false}) => {
  const list = (tools.find(t => t.name === "chain")?.options.find(o => o.name === "steps")?.tools || []).map(n => tools.find(t => t.name === n)).filter(Boolean);
  const fromPdf = formats.inputs.pdf || [], all = [...new Set(Object.values(formats.inputs).flat())].sort();
  const MAX = 12, SKIP = ["file", "areas"];
  let steps = [], n = 0;
  const h = (tag, attrs = {}, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
    e.append(...kids.flat()); return e;
  };
  const pop = sel => h("span", {class: "pop"}, sel);
  const rows = h("ol", {class: "steps"}), node = h("div", {class: "stepsbox"}, rows);
  const title = s => s.tool === "convert" ? "Converti il risultato" : list.find(t => t.name === s.tool)?.title || s.tool;

  // un'opzione: il valore resta in s.options, così ridisegnare l'elenco non lo perde
  function control(s, o) {
    const id = `st${++n}`, val = s.options[o.name] ?? o.default ?? "", put = v => { s.options[o.name] = v; show(s); };
    const text = (type, extra = {}) => h("input", {type, id, value: String(val), placeholder: o.placeholder || "", autocomplete: type === "password" ? "new-password" : "off",
      required: !!o.required, maxlength: o.max_length || null, oninput: e => put(e.target.value), ...extra});
    let c;
    if (o.type === "select") {
      const known = o.choices.some(x => x[0] === String(val));
      c = pop(h("select", {id, onchange: e => put(e.target.value)}, [...o.choices, ...(known ? [] : [[String(val), String(val)]])].map(x => h("option", {value: x[0], selected: x[0] === String(val)}, x[1]))));
    } else if (o.type === "bool") c = h("input", {type: "checkbox", id, checked: val === true || val === "true", onchange: e => put(e.target.checked)});
    else if (o.type === "number") c = text("number", {min: o.min, max: o.max, step: o.integer ? 1 : "any"});
    else if (o.type === "color") c = text("color");
    else if (o.type === "password") c = text("password", {maxlength: null});
    else if (o.multiline) c = h("textarea", {id, rows: 3, maxlength: o.max_length, oninput: e => put(e.target.value)}, String(val));
    else c = text("text");
    return h("label", {class: "field" + (o.multiline ? " area-text" : "")}, h("span", {}, o.label + (o.required ? " *" : "")), c);
  }
  // opzioni che servono solo con altre: ["numbers"] (acceso o scritto) oppure ["mode=crop"]
  function show(s) {
    const tool = list.find(t => t.name === s.tool), value = k => s.options[k] ?? tool.options.find(o => o.name === k)?.default ?? "";
    for (const [o, f] of s.fields || []) if (o.when) f.classList.toggle("hidden", !o.when.some(w => { const [k, v] = w.split("="); return v === undefined ? ![false, "", "false"].includes(value(k)) : String(value(k)) === v; }));
  }
  function draw(focus) {
    rows.replaceChildren(...steps.map((s, i) => {
      const conv = s.tool === "convert", last = i === steps.length - 1;
      const btn = (text, label, go, off) => h("button", {type: "button", class: "ibtn stepbtn", title: label, "aria-label": label, disabled: !!off, onclick: go}, text);
      const swap = (a, b) => { [steps[a], steps[b]] = [steps[b], steps[a]]; draw(); };
      const head = h("div", {class: "stephead"}, h("b", {}, title(s)),
        btn("↑", "Sposta su", () => swap(i, i - 1), !i || conv), btn("↓", "Sposta giù", () => swap(i, i + 1), last || steps[i + 1].tool === "convert"),
        btn("✕", "Togli l'operazione", () => { steps.splice(i, 1); draw(); }));
      let body;
      if (conv) {
        const targets = (steps.length === 1 && first ? all : fromPdf);
        if (!targets.includes(s.target)) s.target = targets.includes("docx") ? "docx" : targets[0];
        body = [h("label", {class: "field"}, h("span", {}, "Formato"), pop(h("select", {onchange: e => { s.target = e.target.value; }}, targets.map(t => h("option", {value: t, selected: t === s.target, translate: "no"}, t.toUpperCase())))))];
      } else {
        s.fields = list.find(t => t.name === s.tool).options.filter(o => !SKIP.includes(o.type)).map(o => [o, control(s, o)]);
        body = s.fields.map(x => x[1]);
        show(s);
      }
      return h("li", {class: "step"}, head, body);
    }), h("li", {class: "stepadd"}, adder()));
    if (focus) rows.querySelector(".step:nth-last-child(2) select, .step:nth-last-child(2) input")?.focus();
  }
  function adder() {
    const full = steps.length >= MAX, ends = steps.at(-1)?.tool === "convert";
    const sel = h("select", {"aria-label": "Aggiungi un'operazione", disabled: full, onchange: e => {
      const step = {tool: e.target.value, options: {}};
      if (step.tool === "convert") steps.push({...step, target: "docx"}); else steps.splice(ends ? steps.length - 1 : steps.length, 0, step);
      draw(true);
    }}, h("option", {value: ""}, full ? `Al massimo ${MAX} operazioni` : "Aggiungi un'operazione…"),
      list.map(t => h("option", {value: t.name}, t.title)), !ends && fromPdf.length ? h("option", {value: "convert"}, "Converti il risultato") : "");
    return pop(sel);
  }
  draw();
  return {
    node, title,
    set(next) { steps = next.map(s => ({tool: s.tool, target: s.target, options: {...s.options}})); draw(); },
    get() {
      const sel = rows.querySelector(".stepadd select");
      sel.setCustomValidity(steps.length ? "" : UC_I18N.tr("Aggiungi almeno un'operazione"));
      sel.oninput = () => sel.setCustomValidity("");
      for (const f of rows.querySelectorAll("input,textarea,select")) if (!f.closest(".hidden") && !f.reportValidity()) return null;
      return steps.map(s => {
        const skip = new Set((s.fields || []).filter(([, f]) => f.classList.contains("hidden")).map(([o]) => o.name));
        const options = Object.fromEntries(Object.entries(s.options).filter(([k]) => !skip.has(k)));
        return s.tool === "convert" ? {tool: "convert", target: s.target, options} : {tool: s.tool, options};
      });
    },
  };
};
