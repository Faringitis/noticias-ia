// Noticias de IA: el informe diario de Santiago (Faringitis/noticias-ia), con la confianza de cada noticia.
const RAW = "https://raw.githubusercontent.com/Faringitis/noticias-ia/main/", SITE = "https://faringitis.github.io/noticias-ia/";
const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const sayDay = (day, locale, options = { weekday: "short", month: "short", day: "numeric" }) => formatOf(locale, { ...options, timeZone: "UTC" }).format(new Date(day * DAY));
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o });
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    round: (icon, label, action, args, o) => Button({ action, args, hidden: o?.hidden }, Icon(icon, { label, font: 17, color: gray, width: 32, height: 32, ...o, hidden: undefined })),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };
const { well, ink, gray, accent, t, second, round, root } = system({ ground: { light: "#2046B4", dark: "#132D77" }, well: { light: "#173796", dark: "#0B1F5B" }, ink: { light: "#FFFFFF", dark: "#FFFFFF" }, gray: { light: "#FFFFFFC7", dark: "#FFFFFFB8" }, accent: { light: "#F6DA6F", dark: "#F6DA6F" }, muted: { light: "#FFFFFFBF", dark: "#FFFFFF9E" } });
const LEFT = { textAlign: "leading", maxWidth: "infinity", frameAlign: "leading" };
const need = (n, w, s) => Math.ceil(n * s * 0.56 / (w * 0.85)), room = (h, s) => Math.floor((h + 3) / (s * 1.2 + 3));
const fit = (n, w, h, sizes, strict) => sizes.find(s => need(n, w, s) <= room(h, s)) || (strict ? 0 : sizes[sizes.length - 1]);
// La confianza, con palabras y un símbolo propio (se lee también sin color).
const TRUST = { oficial: ["seal-check", "Oficial"], confirmada: ["checks", "Confirmada"], sin_confirmar: ["question", "Sin confirmar"] };

const pick = (n, fecha, prefix, i) => ({ title: String(n.titulo || ""), short: String(n.titulo_corto || n.titulo || ""),
  trust: TRUST[n.veracidad] ? n.veracidad : "sin_confirmar",
  from: (n.fuentes || []).filter(f => f && f.tipo !== "jon" && f.nombre).slice(0, 2).map(f => String(f.nombre)).join(", "),
  ing: prefix === "m", url: SITE + fecha + ".html#" + prefix + i });

widget = {
  layout: 2,
  initialState: { fecha: null, news: [] }, refreshMinutes: 60,
  async load(ctx) {
    const r = await fetch(RAW + "estado/enviados.json");
    if (!r.ok) throw new Error("HTTP " + r.status + " for sent list: " + (await r.text()).slice(0, 200));
    const sent = await r.json(), fecha = Object.keys(sent).filter(k => /^\d{4}-\d{2}-\d{2}$/.test(k) && sent[k] && sent[k].telegram).sort().pop();
    if (!fecha) throw new Error("no report sent yet");
    const e = await fetch(RAW + "ediciones/" + fecha + ".json");
    if (!e.ok) throw new Error("HTTP " + e.status + " for edition: " + (await e.text()).slice(0, 200));
    const ed = await e.json();
    ctx.state.fecha = fecha;
    ctx.state.news = [...(ed.noticias || []).map((n, i) => pick(n, fecha, "n", i + 1)), ...(ed.noticias_ingenieria || []).map((n, i) => pick(n, fecha, "m", i + 1))].filter(n => n.title).slice(0, 14);
  },
  leftOut: { small: ["refresh"] },
  actions: { async refresh(ctx) { await widget.load(ctx); } },
  render(ctx) {
    const W = ctx.width, H = ctx.height, f = ctx.family, w = W - 40, list = ctx.state.news || [], top = list[0], xl = f === "extraLarge";
    const base = { ...root, spacing: 0, align: "leading" }, headed = { ...base, padding: { horizontal: 4, bottom: 4 } };
    const day = ctx.state.fecha ? dayOf(ctx.state.fecha, "UTC") : NaN, today = dayOf(ctx.now, "America/Argentina/Buenos_Aires");
    const when = isNaN(day) ? "" : day === today ? "hoy" : sayDay(day, ctx.locale, { weekday: "short", day: "numeric" });
    if (!top) return VStack(base, Icon("newspaper", { font: 40, style: "duotone", color: ink, fill: accent, label: "Noticias" }), Spacer(),
      t(ctx.loadError ? "Sin noticias por ahora" : "Noticias de IA", f === "small" ? 17 : 20, "semibold", { lineLimit: 2, ...LEFT }),
      second(ctx.loadError ? "Más tarde" : "El informe llega a las 6:45", 15, { lineLimit: 2, padding: { top: 4 } }));
    // El motivo: el sello de confianza que lleva cada noticia, con su símbolo y su palabra.
    const word = n => TRUST[n.trust][1] + (n.ing ? " · Ingeniería" : "");
    const stamp = (n, size = 13, extra = "", short = false) => HStack({ spacing: 4, ...LEFT },
      Icon(TRUST[n.trust][0], { font: 17, color: accent, style: "fill", label: TRUST[n.trust][1] }),
      second((short ? TRUST[n.trust][1] : word(n)) + extra, size));
    const again = round("arrow-clockwise", "Actualizar", "refresh", {}, { frameAlign: "trailing" });
    const head = (label, size = 17) => Header({ height: 32, padding: { trailing: f === "small" ? 0 : 32 } }, t(label, size, "semibold", { minScale: 0.8, ...LEFT }));
    // Una fila: el título corto del editor y su sello. Toda la fila abre la noticia.
    const row = (n, h, size) => Link(n.url, VStack({ spacing: 2, height: h, maxWidth: "infinity", frameAlign: "leading" }, t(n.short, size, "semibold", { lineLimit: 1, ...LEFT }), stamp(n, size)));
    if (f === "small") {
      const h = H - 68;
      return VStack(headed, List({ id: "news", spacing: 0 }, head("IA " + (when || "hoy"), 15),
        list.map(n => VStack({ spacing: 4, height: h, maxWidth: "infinity", frameAlign: "topLeading" }, t(n.short, 13, "semibold", { lineLimit: 3, ...LEFT }), Spacer({ minLength: 0 }),
          Link(n.url, HStack({ height: 32 }, stamp(n, 13, "", true)))))));
    }
    if (f === "medium") return ZStack({ ...headed, align: "topTrailing" }, List({ id: "news", spacing: 0 }, head(list.length + " noticias" + (when ? " · " + when : "")),
      list.map(n => row(n, (H - 68) / 2, 13))), again);
    // Grande: la noticia principal como tapa de diario, con su título entero; después las demás en filas.
    const rest = list.slice(1), rh = 48, band = xl ? 96 : 0, rows = xl ? 5 : 4;
    const lh = H - 72 - band - rh * Math.min(rows, rest.length) - (xl ? 8 : 4);
    const lead = Link(top.url, VStack({ align: "leading", spacing: 6, width: w, height: lh },
      xl ? second("Noticias de IA · " + (when || ""), 15) : null, t(top.short, xl ? 28 : 20, "bold", { lineLimit: 2, ...LEFT }), Spacer({ minLength: 0 }), stamp(top, 15)));
    // Extra grande: cuántas noticias hay de cada nivel de confianza.
    const MEANS = { oficial: "de la empresa", confirmada: "2 medios", sin_confirmar: "1 fuente o rumor" };
    const ONE = { oficial: "oficial", confirmada: "confirmada", sin_confirmar: "sin confirmar" }, MANY = { oficial: "oficiales", confirmada: "confirmadas", sin_confirmar: "sin confirmar" };
    const tally = VStack({ align: "leading", spacing: 4, height: band, padding: { top: 8 } }, Object.keys(TRUST).map(k => HStack({ spacing: 6, ...LEFT },
      Icon(TRUST[k][0], { font: 17, color: accent, style: "fill", label: TRUST[k][1] }),
      second((c => c + " " + (c === 1 ? ONE[k] : MANY[k]))(list.filter(n => n.trust === k).length) + ": " + MEANS[k], 15))));
    return VStack({ ...base, padding: { horizontal: 4, top: 4 } }, lead, xl ? tally : null,
      ZStack({ align: "topTrailing", padding: { top: xl ? 8 : 4 } }, List({ id: "news", spacing: 0 }, head(xl ? "Más noticias" : rest.length + " más · " + (when || "")), rest.map(n => row(n, rh, 13))), again));
  },
  lockScreen: {
    circular: ctx => VStack({ spacing: 0 }, Icon("newspaper", { font: 17, label: "Noticias de IA" }), Text(String((ctx.state.news || []).length), { font: 20, weight: "semibold", lineLimit: 1, minScale: 0.6 })),
    rectangular: ctx => { const n = (ctx.state.news || [])[0];
      return VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" }, Text("IA · " + (ctx.state.news || []).length + " noticias", { font: 15, weight: "semibold", lineLimit: 1 }),
        Text(n ? n.short : "Llega a las 6:45", { font: 15, lineLimit: 1, minScale: 0.6, color: "secondary" }),
        Text(n ? TRUST[n.trust][1] : "", { font: 15, lineLimit: 1, color: "secondary" })); },
    inline: ctx => Text("IA: " + (ctx.state.news || []).length + " noticias hoy"),
  },
  extraWide: ctx => widget.render(ctx),
};
