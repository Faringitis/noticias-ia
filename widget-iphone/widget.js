// Noticias de IA: el informe diario de Santiago (Faringitis/noticias-ia). Cada noticia con la baldosa de su tema y su confianza.
const RAW = "https://raw.githubusercontent.com/Faringitis/noticias-ia/main/", SITE = "https://faringitis.github.io/noticias-ia/";
const DAY = 86400000, AR = "America/Argentina/Buenos_Aires";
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
const { ink, gray, accent, t, second, round, root } = system({ ground: { light: "#FFFFFF", dark: "#141416" }, well: { light: "#F2F2F0", dark: "#222226" }, ink: { light: "#1D1D1B", dark: "#F2F2F0" }, gray: { light: "#1D1D1BB3", dark: "#F2F2F0B8" }, accent: { light: "#3B5BDB", dark: "#8EA6FF" } });
const LEFT = { textAlign: "leading", maxWidth: "infinity", frameAlign: "leading" };
// Cada tema con su ícono y su color. Las de ingeniería llevan el engranaje.
const TOPIC = { "Modelos": ["brain", "#7048E8"], "Herramientas": ["wrench", "#0C8599"], "Empresas": ["buildings", "#1971C2"], "Investigación": ["flask", "#C2255C"],
  "Regulación": ["scales", "#C05A00"], "Trabajo y sociedad": ["users", "#2B8A3E"], "Hardware": ["cpu", "#5C5F66"], "Seguridad": ["shield", "#C92A2A"] };
const GEAR = ["gear-six", "#9C36B5"], WEEK = ["calendar-star", "#1D1D1B"];
const TRUST = { oficial: ["seal-check", "Oficial"], confirmada: ["checks", "Confirmada"], sin_confirmar: ["question", "Sin confirmar"] };
const ok = r => r.ok ? r.json() : r.text().then(x => { throw new Error("HTTP " + r.status + ": " + x.slice(0, 200)); });

const pick = (n, fecha, prefix, i) => ({ title: String(n.titulo || ""), short: String(n.titulo_corto || n.titulo || ""), desc: String(n.breve || ""),
  cat: String(n.categoria || ""), trust: TRUST[n.veracidad] ? n.veracidad : "sin_confirmar", ing: prefix === "m",
  from: (n.fuentes || []).filter(f => f && f.tipo !== "jon" && f.nombre).slice(0, 2).map(f => String(f.nombre)).join(", "),
  url: SITE + fecha + ".html#" + prefix + i });

widget = {
  layout: 2,
  initialState: { fecha: null, news: [], weekly: null }, refreshMinutes: 60,
  async load(ctx) {
    const sent = await ok(await fetch(RAW + "estado/enviados.json")), keys = Object.keys(sent).filter(k => sent[k] && sent[k].telegram);
    const fecha = keys.filter(k => /^\d{4}-\d{2}-\d{2}$/.test(k)).sort().pop(), semana = keys.filter(k => /^semana-\d{4}-W\d{2}$/.test(k)).sort().pop();
    if (!fecha) throw new Error("no report sent yet");
    const ed = await ok(await fetch(RAW + "ediciones/" + fecha + ".json"));
    ctx.state.fecha = fecha;
    ctx.state.news = [...(ed.noticias || []).map((n, i) => pick(n, fecha, "n", i + 1)), ...(ed.noticias_ingenieria || []).map((n, i) => pick(n, fecha, "m", i + 1))].filter(n => n.title).slice(0, 14);
    if (semana) { const s = await ok(await fetch(RAW + "semanales/" + semana + ".json"));
      ctx.state.weekly = { hasta: String(s.hasta || ""), desde: String(s.desde || ""), title: String(s.titulo || ""), url: SITE + semana + ".html" }; }
  },
  leftOut: { small: ["refresh"] },
  actions: { async refresh(ctx) { await widget.load(ctx); } },
  render(ctx) {
    const W = ctx.width, H = ctx.height, f = ctx.family, w = W - 40, xl = f === "extraLarge";
    const day = ctx.state.fecha ? dayOf(ctx.state.fecha, "UTC") : NaN, today = dayOf(ctx.now, AR);
    const when = isNaN(day) ? "" : day === today ? "hoy" : sayDay(day, ctx.locale, { weekday: "short", day: "numeric" });
    const wk = ctx.state.weekly, showWeek = wk && wk.hasta && today - dayOf(wk.hasta, "UTC") >= 0 && today - dayOf(wk.hasta, "UTC") <= 1;
    const news = ctx.state.news || [], general = news.filter(n => !n.ing), ing = news.filter(n => n.ing);
    const items = [...(showWeek ? [{ week: true, short: "Resumen semanal", title: wk.title, url: wk.url }] : []), ...news], top = general[0] || news[0];
    const base = { ...root, spacing: 0, align: "leading" }, headed = { ...base, padding: { horizontal: 4, bottom: 4 } };
    if (!top) return VStack(base, Icon("newspaper", { font: 40, style: "duotone", color: ink, fill: accent, label: "Noticias" }), Spacer(),
      t(ctx.loadError ? "Sin noticias por ahora" : "Noticias de IA", f === "small" ? 17 : 20, "semibold", { lineLimit: 2, ...LEFT }),
      second(ctx.loadError ? "Más tarde" : "El informe llega a las 6:45", 15, { lineLimit: 2, padding: { top: 4 } }));
    // El motivo: la baldosa de color del tema, con su ícono.
    const look = n => n.week ? WEEK : n.ing ? GEAR : TOPIC[n.cat] || ["newspaper", "#5C5F66"];
    const tile = n => Icon(look(n)[0], { font: 20, color: "#FFFFFF", style: "fill", width: 36, height: 36, background: look(n)[1], cornerRadius: 10,
      label: n.week ? "Resumen semanal" : n.ing ? "Ingeniería" : n.cat || "Noticia" });
    const meta = (n, size = 13, from = false, icon = true) => n.week ? second((wk.desde && wk.hasta ? "Del " + sayDay(dayOf(wk.desde, "UTC"), ctx.locale, { day: "numeric" }) + " al " + sayDay(dayOf(wk.hasta, "UTC"), ctx.locale, { day: "numeric", month: "short" }) : "Domingo"), size, LEFT) :
      HStack({ spacing: 4, ...LEFT }, icon ? Icon(TRUST[n.trust][0], { font: 17, color: accent, style: "fill", label: TRUST[n.trust][1] }) : null,
        second(TRUST[n.trust][1] + " · " + (n.ing ? "Ingeniería" : n.cat) + (from && n.from ? " · " + n.from : ""), size));
    const again = round("arrow-clockwise", "Actualizar", "refresh", {}, { frameAlign: "trailing" });
    const head = (label, size = 17) => Header({ height: 32, padding: { trailing: f === "small" ? 0 : 32 } }, t(label, size, "semibold", { minScale: 0.8, ...LEFT }));
    const count = news.length + " noticias" + (when ? " · " + when : "");
    // Una fila: baldosa, título y su línea de confianza y tema. Toda la fila abre la noticia.
    const row = (n, h, size, title = n.short, lines = 1) => Link(n.url, HStack({ spacing: 12, height: h, maxWidth: "infinity", frameAlign: "leading" }, tile(n),
      VStack({ spacing: 4, ...LEFT }, t(title, size, "semibold", { lineLimit: lines, ...LEFT }), meta(n, size, false, false))));
    if (f === "small") {
      const h = H - 68;
      return VStack(headed, List({ id: "news", spacing: 0 }, Header({ height: 32 }, second("IA " + (when || "hoy"), 13, LEFT)),
        items.map(n => VStack({ spacing: 4, height: h, maxWidth: "infinity", frameAlign: "topLeading" },
          HStack({ spacing: 8, ...LEFT }, Link(n.url, tile(n)), n.week ? null : Icon(TRUST[n.trust][0], { font: 17, color: accent, style: "fill", label: TRUST[n.trust][1] })),
          Spacer({ minLength: 0 }), t(n.short, n.short.length > 22 ? 13 : 15, "semibold", { lineLimit: 3, ...LEFT })))));
    }
    // Mediano: el título entero cuando entra en 3 líneas; si no, el título corto del editor.
    if (f === "medium") return ZStack({ ...headed, align: "topTrailing" }, List({ id: "news", spacing: 0 }, head(count),
      items.map(n => row(n, (H - 68) / 2, 13))), again);
    // Grande y extra grande: la noticia principal arriba (en extra grande, con su descripción); después las demás.
    const rest = items.filter(n => n !== top), rh = 48, rows = xl ? 5 : 4;
    const lh = H - 72 - rh * Math.min(rows, rest.length) - 8;
    const lead = Link(top.url, xl
      ? VStack({ align: "leading", spacing: 8, width: w, height: lh }, HStack({ spacing: 12 }, tile(top), meta(top, 13)),
          t(top.short, 15, "bold", { lineLimit: 2, ...LEFT }), second(top.desc, 13, { lineLimit: 8, ...LEFT }), Spacer({ minLength: 0 }))
      : HStack({ spacing: 12, align: "top", width: w, height: lh, frameAlign: "topLeading" }, tile(top), VStack({ spacing: 6, ...LEFT }, t(top.short, 15, "bold", { lineLimit: 2, ...LEFT }), meta(top, 13))));
    return VStack({ ...base, padding: { horizontal: 4, top: 4 } }, lead,
      ZStack({ align: "topTrailing", padding: { top: 8 } }, List({ id: "news", spacing: 0 }, head(rest.filter(n => !n.week).length + " más · " + (when || "")), rest.map(n => row(n, rh, 13))), again));
  },
  lockScreen: {
    circular: ctx => VStack({ spacing: 0 }, Icon("newspaper", { font: 17, label: "Noticias de IA" }), Text(String((ctx.state.news || []).length), { font: 20, weight: "semibold", lineLimit: 1, minScale: 0.6 })),
    rectangular: ctx => { const n = (ctx.state.news || [])[0];
      return VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" }, Text("IA · " + (ctx.state.news || []).length + " noticias", { font: 15, weight: "semibold", lineLimit: 1 }),
        Text(n ? n.short : "Llega a las 6:45", { font: 15, lineLimit: 1, minScale: 0.6, color: "secondary" }),
        Text(n ? TRUST[n.trust][1] + " · " + (n.ing ? "Ingeniería" : n.cat) : "", { font: 15, lineLimit: 1, minScale: 0.6, color: "secondary" })); },
    inline: ctx => Text("IA: " + (ctx.state.news || []).length + " noticias hoy"),
  },
  extraWide: ctx => widget.render(ctx),
};
