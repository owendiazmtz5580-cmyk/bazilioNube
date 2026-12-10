<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bazilio · Una página web para componer</title>
<style>
  :root { --fondo:#f6f7fb; --tarjeta:#fff; --texto:#1c2030; --borde:#d9dce8; --acento:#3b5bdb; --error:#c92a2a; }
  @media (prefers-color-scheme: dark) {
    :root { --fondo:#14161f; --tarjeta:#1d2030; --texto:#e8eaf2; --borde:#34384d; --acento:#7b93ff; --error:#ff8787; }
  }
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, sans-serif; background:var(--fondo); color:var(--texto); }
  main { max-width: 1100px; margin: 0 auto; padding: 16px; }
  h1 { font-size: 1.4rem; margin: 0 0 12px; }
  section { background:var(--tarjeta); border:1px solid var(--borde); border-radius:10px; padding:12px; margin-bottom:12px; }
  h2 { font-size: 1rem; margin: 0 0 8px; }
  textarea { width:100%; min-height:200px; font: 14px/1.4 ui-monospace, Menlo, monospace; background:var(--fondo); color:var(--texto); border:1px solid var(--borde); border-radius:8px; padding:8px; }
  select, button, a.boton { font: inherit; padding: 6px 12px; border-radius:8px; border:1px solid var(--borde); background:var(--tarjeta); color:var(--texto); cursor:pointer; text-decoration:none; }
  button.principal { background:var(--acento); color:#fff; border-color:var(--acento); }
  a.boton[aria-disabled="true"] { opacity:.45; pointer-events:none; }
  .fila { display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-top:8px; }
  pre { margin:0; white-space:pre-wrap; font: 13px/1.4 ui-monospace, Menlo, monospace; }
  #error { color:var(--error); font-weight:600; }
  #rollo-caja { overflow-x:auto; border:1px solid var(--borde); border-radius:8px; background:var(--fondo); }
  #teclado-caja { overflow-x:auto; padding-bottom:6px; }
  #teclado { position:relative; height:110px; }
  .tecla { position:absolute; top:0; border:1px solid #555; border-radius:0 0 3px 3px; }
  .tecla.blanca { background:#fff; height:110px; z-index:1; }
  .tecla.negra { background:#222; height:68px; z-index:2; }
  .tecla.sonando { background:var(--acento) !important; }
  .nota-texto { font-size:12px; opacity:.7; }
</style>
</head>
<body>
<main>
  <h1>🎹 Bazilio · Una página web para componer</h1>

  <section>
    <h2>Editor</h2>
    <div class="fila" style="margin:0 0 8px">
      <label for="ejemplos">Ejemplos:</label>
      <select id="ejemplos"><option value="">— elige uno —</option></select>
    </div>
    <textarea id="codigo" spellcheck="false">Main
|:
  (:) {C4 E4 G4}
:|
</textarea>
    <div class="fila">
      <button class="principal" id="btn-ejecutar">Ejecutar</button>
      <button id="btn-reproducir" disabled>▶ Reproducir</button>
      <button id="btn-detener" disabled>■ Detener</button>
      <a class="boton" id="dl-mid" aria-disabled="true" download="bazilio.mid">Descargar .mid</a>
      <a class="boton" id="dl-ly" aria-disabled="true" download="bazilio.ly">Descargar .ly</a>
      <a class="boton" id="dl-pdf" aria-disabled="true" download="partitura.pdf">Partitura (PDF)</a>
    </div>
  </section>

  <section>
    <h2>Salida y errores</h2>
    <div id="error" role="alert"></div>
    <pre id="salida"></pre>
    <div class="nota-texto" id="resumen"></div>
  </section>

  <section>
    <h2>Rollo de piano</h2>
    <div id="rollo-caja"><svg id="rollo" width="600" height="120"></svg></div>
  </section>

  <section>
    <h2>Teclado de 88 teclas</h2>
    <div id="teclado-caja"><div id="teclado"></div></div>
  </section>
</main>

<script>
const COLORES = ["#3b5bdb", "#e8590c", "#2f9e44", "#ae3ec9", "#f08c00", "#0c8599"];
const MARGEN = 10, PX_TIEMPO = 40, PX_FILA = 10;
const TECLA_MIN = 21, TECLA_MAX = 108;
const NEGRAS = new Set([1, 3, 6, 8, 10]);
const ANCHO_BLANCA = 22, ANCHO_NEGRA = 14;

const $ = (id) => document.getElementById(id);
let ultimo = null;       // última respuesta correcta de la API
let audio = null, nodos = [], temporizadores = [];

/* ---------- Ejemplos ---------- */
fetch("/api/ejemplos").then(r => r.json()).then(lista => {
  const sel = $("ejemplos");
  lista.forEach((e, i) => {
    const o = document.createElement("option");
    o.value = i; o.textContent = e.nombre;
    sel.appendChild(o);
  });
  sel.onchange = () => { if (sel.value !== "") $("codigo").value = lista[sel.value].codigo; };
}).catch(() => {});

/* ---------- Teclado de 88 teclas ---------- */
const teclas = {};
(function dibujarTeclado() {
  const cont = $("teclado");
  let x = 0;
  for (let m = TECLA_MIN; m <= TECLA_MAX; m++) {
    const negra = NEGRAS.has(m % 12);
    const d = document.createElement("div");
    d.className = "tecla " + (negra ? "negra" : "blanca");
    d.dataset.midi = m;
    if (negra) {
      d.style.left = (x - ANCHO_NEGRA / 2) + "px";
      d.style.width = ANCHO_NEGRA + "px";
    } else {
      d.style.left = x + "px";
      d.style.width = ANCHO_BLANCA + "px";
      x += ANCHO_BLANCA;
    }
    cont.appendChild(d);
    teclas[m] = d;
  }
  cont.style.width = x + "px";
})();

/* ---------- Rollo de piano ---------- */
function dibujarRollo(canales) {
  const svg = $("rollo");
  svg.innerHTML = "";
  const eventos = canales.flatMap(c => c.eventos);
  if (!eventos.length) { svg.setAttribute("width", 600); svg.setAttribute("height", 60); return; }
  const mayor = Math.max(...eventos.map(e => e.midi)) + 1;
  const menor = Math.min(...eventos.map(e => e.midi)) - 1;
  const fin = Math.max(...eventos.map(e => e.inicio + e.dur));
  svg.setAttribute("width", MARGEN * 2 + fin * PX_TIEMPO);
  svg.setAttribute("height", (mayor - menor + 1) * PX_FILA);
  canales.forEach(c => c.eventos.forEach(e => {
    const r = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    r.setAttribute("x", MARGEN + e.inicio * PX_TIEMPO);
    r.setAttribute("y", (mayor - e.midi) * PX_FILA);
    r.setAttribute("width", e.dur * PX_TIEMPO - 2);
    r.setAttribute("height", PX_FILA - 2);
    r.setAttribute("rx", 2);
    r.setAttribute("fill", COLORES[(c.canal - 1) % COLORES.length]);
    svg.appendChild(r);
  }));
}

/* ---------- Ejecutar ---------- */
function base64ABlob(b64, tipo) {
  const bin = atob(b64), bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: tipo });
}
function activarEnlace(a, blob) {
  if (a.dataset.url) URL.revokeObjectURL(a.dataset.url);
  if (!blob) { a.removeAttribute("href"); a.dataset.url = ""; a.setAttribute("aria-disabled", "true"); return; }
  a.dataset.url = URL.createObjectURL(blob);
  a.href = a.dataset.url;
  a.removeAttribute("aria-disabled");
}

$("btn-ejecutar").onclick = async () => {
  detener();
  $("error").textContent = ""; $("salida").textContent = ""; $("resumen").textContent = "";
  try {
    const resp = await fetch("/api/ejecutar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ codigo: $("codigo").value })
    });
    const d = await resp.json();
    $("salida").textContent = (d.salida || []).join("\n");
    if (!d.ok) {
      $("error").textContent = d.error || "Error desconocido";
      ultimo = null; dibujarRollo([]);
      activarEnlace($("dl-mid"), null); activarEnlace($("dl-ly"), null); activarEnlace($("dl-pdf"), null);
      $("btn-reproducir").disabled = true;
      return;
    }
    ultimo = d;
    dibujarRollo(d.canales);
    const total = d.canales.reduce((n, c) => n + c.eventos.length, 0);
    $("resumen").textContent = total + " nota(s) en " + d.canales.length + " canal(es) · tempo " + d.tempo
      + " · " + d.canales.map(c => "canal " + c.canal + " (clave de " + (c.clave === "fa" ? "Fa" : "Sol") + ")").join(", ");
    activarEnlace($("dl-mid"), d.midi_b64 ? base64ABlob(d.midi_b64, "audio/midi") : null);
    activarEnlace($("dl-ly"), d.lilypond ? new Blob([d.lilypond], { type: "text/plain" }) : null);
    activarEnlace($("dl-pdf"), d.pdf_b64 ? base64ABlob(d.pdf_b64, "application/pdf") : null);
    $("btn-reproducir").disabled = total === 0;
  } catch (e) {
    $("error").textContent = "No se pudo contactar al servidor: " + e;
  }
};

/* ---------- Sonido con Web Audio ---------- */
const frecuencia = (midi) => 440 * Math.pow(2, (midi - 69) / 12);

$("btn-reproducir").onclick = () => {
  if (!ultimo) return;
  detener();
  // el AudioContext se crea dentro del clic: si no, el navegador lo bloquea
  audio = audio || new (window.AudioContext || window.webkitAudioContext)();
  audio.resume();
  const seg = 60 / ultimo.tempo;           // duración de una negra
  const t0 = audio.currentTime + 0.1;
  ultimo.canales.forEach(c => c.eventos.forEach(e => {
    const ini = t0 + e.inicio * seg, dur = e.dur * seg;
    const osc = audio.createOscillator(), g = audio.createGain();
    osc.type = "triangle";
    osc.frequency.value = frecuencia(e.midi);
    g.gain.setValueAtTime(0.0001, ini);
    g.gain.exponentialRampToValueAtTime(0.35, ini + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, ini + dur);
    osc.connect(g); g.connect(audio.destination);
    osc.start(ini); osc.stop(ini + dur + 0.05);
    nodos.push(osc);
    const tecla = teclas[e.midi];
    if (tecla) {
      temporizadores.push(setTimeout(() => tecla.classList.add("sonando"), (ini - audio.currentTime) * 1000));
      temporizadores.push(setTimeout(() => tecla.classList.remove("sonando"), (ini + dur - audio.currentTime) * 1000));
    }
  }));
  $("btn-detener").disabled = false;
};

function detener() {
  nodos.forEach(o => { try { o.stop(); } catch (_) {} });
  nodos = [];
  temporizadores.forEach(clearTimeout);
  temporizadores = [];
  Object.values(teclas).forEach(t => t.classList.remove("sonando"));
  $("btn-detener").disabled = true;
}
$("btn-detener").onclick = detener;
</script>
</body>
</html>
