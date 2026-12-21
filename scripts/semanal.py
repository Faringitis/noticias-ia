"""Resumen semanal del domingo: semana, control de calidad, página, Telegram y mail.

Lo escribe la rutina semanal en semanales/semana-AAAA-Wss.json (ver RUTINA_SEMANAL.md).
Uso: python scripts/semanal.py                    muestra la semana de hoy (id, desde, hasta)
     python scripts/semanal.py --fecha AAAA-MM-DD muestra la semana que contiene esa fecha
"""
import argparse
import datetime as dt
import re

from comun import EDICIONES, MESES, consola_utf8, fecha_larga, hoy_ar, leer_json

SECCIONES = {"n": "noticias", "m": "noticias_ingenieria"}
TIPOS_OPORTUNIDAD = {"Beca": "🎓", "Curso": "📘", "Concurso": "🏆", "Pasantía": "💼", "Charla": "🎤", "Evento": "📅"}
# Desde esta semana el resumen trae siempre "Probalo vos" y "Oportunidades".
SEMANA_CON_EXTRAS = "2026-W50"


def semana_de(fecha):
    """(id, desde, hasta) de la semana de lunes a domingo que contiene `fecha`."""
    d = dt.date.fromisoformat(fecha)
    lunes = d - dt.timedelta(days=d.weekday())
    anio, numero, _ = d.isocalendar()
    return f"{anio}-W{numero:02d}", lunes.isoformat(), (lunes + dt.timedelta(days=6)).isoformat()


def rango(desde, hasta):
    """'7 al 13 de diciembre' o '30 de noviembre al 6 de diciembre'."""
    a, b = dt.date.fromisoformat(desde), dt.date.fromisoformat(hasta)
    if a.month == b.month:
        return f"{a.day} al {b.day} de {MESES[b.month - 1]}"
    return f"{a.day} de {MESES[a.month - 1]} al {b.day} de {MESES[b.month - 1]}"


def fecha_corta(fecha):
    d = dt.date.fromisoformat(fecha)
    return f"{d.day} de {MESES[d.month - 1]}"


def fechas_oportunidad(o):
    partes = []
    if o.get("fecha_limite"):
        partes.append(f"Inscripción hasta el {fecha_corta(o['fecha_limite'])}")
    if o.get("fecha_evento"):
        partes.append(f"Fecha: {fecha_corta(o['fecha_evento'])}")
    return " · ".join(partes) or "Sin fecha límite"


def url_valida(url):
    return isinstance(url, str) and url.startswith("https://") and "news.google.com" not in url


def dia_corto(fecha):
    return fecha_larga(fecha).rsplit(" de ", 1)[0]  # "lunes 7 de diciembre"


def noticia_de(ref):
    """La noticia diaria a la que apunta una referencia, o None."""
    ed = leer_json(EDICIONES / f"{ref.get('fecha')}.json")
    lista = (ed or {}).get(SECCIONES.get(ref.get("seccion"), ""), None) or []
    numero = ref.get("numero")
    if isinstance(numero, int) and 1 <= numero <= len(lista):
        return lista[numero - 1]
    return None


def confianza_ref(ref, con_fuentes=True):
    """La confianza de la noticia diaria a la que apunta la referencia (la semana no la cambia)."""
    from publicar import texto_confianza
    n = noticia_de(ref)
    return texto_confianza(n, con_fuentes) if n else ""


def fuentes_texto(item):
    nombres = [f["nombre"] for f in item.get("fuentes") or []][:3]
    return "Fuentes de la novedad: " + ", ".join(nombres) if nombres else ""


def url_ref(base_url, ref):
    return f"{base_url.rstrip('/')}/{ref['fecha']}.html#{ref['seccion']}{ref['numero']}"


def pagina_de(s, base_url):
    return f"{base_url.rstrip('/')}/semana-{s['semana']}.html"


# ------------------------------------------------------------------ Control de calidad

def validar_semanal(s, nombre_archivo=None):
    from validar import dominio, largo_telegram

    errores, avisos = [], []
    E, A = errores.append, avisos.append
    if not isinstance(s, dict):
        return ["El resumen no es un objeto JSON."], []

    semana = s.get("semana")
    if not isinstance(semana, str) or not re.fullmatch(r"\d{4}-W\d{2}", semana):
        E("'semana' falta o no tiene formato AAAA-Wss.")
    elif nombre_archivo and nombre_archivo != f"semana-{semana}":
        E(f"El archivo se llama {nombre_archivo}.json pero 'semana' dice {semana}.")
    for campo in ("desde", "hasta"):
        if not isinstance(s.get(campo), str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s[campo]):
            E(f"'{campo}' falta o no tiene formato AAAA-MM-DD.")
    if errores:
        return errores, avisos
    if semana_de(s["hasta"]) != (semana, s["desde"], s["hasta"]):
        E(f"'desde' y 'hasta' no coinciden con la semana {semana} (de lunes a domingo).")

    titulo = s.get("titulo")
    if not isinstance(titulo, str) or not titulo.strip() or len(titulo) > 120:
        E("'titulo' falta o tiene más de 120 caracteres.")

    panorama = s.get("panorama")
    if not isinstance(panorama, list) or not all(isinstance(p, str) and p.strip() for p in panorama):
        E("'panorama' tiene que ser una lista de párrafos (texto).")
    else:
        palabras = sum(len(p.split()) for p in panorama)
        if not 1 <= len(panorama) <= 3:
            E(f"'panorama' tiene {len(panorama)} párrafos (entre 1 y 3).")
        if not 80 <= palabras <= 320:
            E(f"'panorama' tiene {palabras} palabras (entre 80 y 320).")
        if len(panorama[0]) > 900:
            E("El primer párrafo de 'panorama' va en Telegram: máximo 900 caracteres.")

    def fuentes_ok(item, p):
        for j, f in enumerate(item.get("fuentes") or [], 1):
            if not isinstance(f, dict) or not f.get("nombre") or not f.get("url"):
                E(f"{p}, fuente {j}: necesita 'nombre' y 'url'.")
            elif not f["url"].startswith(("https://", "http://")) or "news.google.com" in f["url"]:
                E(f"{p}, fuente {j}: URL inválida o de Google Noticias.")
            elif not dominio(f["url"]):
                E(f"{p}, fuente {j}: URL sin dominio.")

    items = s.get("lo_mas_importante")
    if not isinstance(items, list) or not 4 <= len(items) <= 7:
        E("'lo_mas_importante' tiene que tener entre 4 y 7 noticias.")
        items = items if isinstance(items, list) else []
    vistas = set()
    for i, it in enumerate(items, 1):
        p = f"Lo más importante {i}"
        if not isinstance(it, dict):
            E(f"{p}: no es un objeto.")
            continue
        for campo, maximo in (("titulo", 120), ("titulo_corto", 28), ("explicacion", 600)):
            v = it.get(campo)
            if not isinstance(v, str) or not v.strip():
                E(f"{p}: falta '{campo}'.")
            elif len(v) > maximo:
                E(f"{p}: '{campo}' tiene {len(v)} caracteres (máx. {maximo}).")
        ref = it.get("ref")
        if not isinstance(ref, dict) or ref.get("seccion") not in SECCIONES:
            E(f"{p}: 'ref' tiene que ser {{fecha, seccion: n o m, numero}}.")
        elif not (s["desde"] <= str(ref.get("fecha")) <= s["hasta"]):
            E(f"{p}: 'ref.fecha' ({ref.get('fecha')}) no es de esta semana.")
        elif noticia_de(ref) is None:
            E(f"{p}: 'ref' no apunta a ninguna noticia ({ref}).")
        else:
            clave = (ref["fecha"], ref["seccion"], ref["numero"])
            if clave in vistas:
                E(f"{p}: la misma noticia aparece dos veces.")
            vistas.add(clave)
        fuentes_ok(it, p)

    historias = s.get("historias_en_curso") or []
    if not isinstance(historias, list) or len(historias) > 4:
        E("'historias_en_curso' tiene que ser una lista de 0 a 4 temas.")
        historias = []
    for i, h in enumerate(historias, 1):
        p = f"Historia en curso {i}"
        if not isinstance(h, dict):
            E(f"{p}: no es un objeto.")
            continue
        for campo, maximo in (("tema", 80), ("que_paso", 600), ("que_sigue", 300)):
            v = h.get(campo)
            if not isinstance(v, str) or not v.strip():
                E(f"{p}: falta '{campo}'.")
            elif len(v) > maximo:
                E(f"{p}: '{campo}' tiene {len(v)} caracteres (máx. {maximo}).")
        fuentes_ok(h, p)

    ing = s.get("ingenieria")
    if ing is not None and (not isinstance(ing, str) or not ing.strip() or len(ing) > 700):
        E("'ingenieria' tiene que ser un texto de hasta 700 caracteres, o null.")

    mirar = s.get("para_la_semana_que_viene")
    if not isinstance(mirar, list) or not 2 <= len(mirar) <= 5 or not all(
            isinstance(x, str) and x.strip() and len(x) <= 240 for x in mirar):
        E("'para_la_semana_que_viene' tiene que tener de 2 a 5 textos de hasta 240 caracteres.")

    def textos(item, p, campos):
        for campo, maximo in campos:
            v = item.get(campo)
            if not isinstance(v, str) or not v.strip():
                E(f"{p}: falta '{campo}'.")
            elif len(v) > maximo:
                E(f"{p}: '{campo}' tiene {len(v)} caracteres (máx. {maximo}).")

    obligatorias = semana >= SEMANA_CON_EXTRAS
    pr = s.get("probalo")
    if pr is None:
        if obligatorias:
            E("Falta 'probalo' (la herramienta de la semana).")
    elif not isinstance(pr, dict):
        E("'probalo' tiene que ser un objeto.")
    else:
        textos(pr, "Probalo vos", (("herramienta", 60), ("que_es", 300), ("para_que_te_sirve", 400),
                                   ("costo", 120), ("ojo", 300)))
        pasos = pr.get("pasos")
        if not isinstance(pasos, list) or not 3 <= len(pasos) <= 6 or not all(
                isinstance(x, str) and x.strip() and len(x) <= 220 for x in pasos):
            E("Probalo vos: 'pasos' tiene que tener de 3 a 6 pasos de hasta 220 caracteres.")
        if not url_valida(pr.get("url")):
            E("Probalo vos: 'url' tiene que ser el enlace oficial (https).")
        fuentes_ok(pr, "Probalo vos")

    ops = s.get("oportunidades")
    if ops is None:
        if obligatorias:
            E("Falta 'oportunidades' (puede ser una lista vacía si no hay ninguna buena).")
        ops = []
    elif not isinstance(ops, list) or len(ops) > 6:
        E("'oportunidades' tiene que ser una lista de 0 a 6.")
        ops = []
    elif not ops:
        A("Esta semana no hay oportunidades.")
    for i, o in enumerate(ops, 1):
        p = f"Oportunidad {i}"
        if not isinstance(o, dict):
            E(f"{p}: no es un objeto.")
            continue
        textos(o, p, (("titulo", 120), ("quien", 80), ("modalidad", 60), ("para_quien", 200),
                      ("costo", 80), ("descripcion", 300)))
        if o.get("tipo") not in TIPOS_OPORTUNIDAD:
            E(f"{p}: 'tipo' inválido ({o.get('tipo')!r}). Opciones: {', '.join(TIPOS_OPORTUNIDAD)}.")
        if not url_valida(o.get("url")):
            E(f"{p}: 'url' tiene que ser el enlace oficial (https).")
        for campo in ("fecha_limite", "fecha_evento"):
            v = o.get(campo)
            if v is None:
                continue
            if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                E(f"{p}: '{campo}' tiene que ser AAAA-MM-DD o null.")
            elif v < s["hasta"]:
                E(f"{p}: '{campo}' ({v}) ya pasó: no se publican oportunidades vencidas.")

    if not errores:
        for clave, (texto, _) in mensajes_telegram(s, "https://ejemplo.github.io/noticias-ia"):
            if largo_telegram(texto) > 4096:
                E(f"El mensaje de Telegram '{clave}' queda de {largo_telegram(texto)} caracteres (máx. 4096): acortá los textos.")
    return errores, avisos


# ------------------------------------------------------------------ Telegram

def mensaje_telegram(s, base_url):
    from publicar import e

    lineas = [f"📅 <b>Resumen de la semana</b> · {e(rango(s['desde'], s['hasta']))}", "",
              f"<b>{e(s['titulo'])}</b>", "", e(s["panorama"][0]), "", "<b>Lo más importante</b>", ""]
    for i, it in enumerate(s["lo_mas_importante"], 1):
        lineas += [f"<b>{i}. {e(it['titulo'])}</b>", e(it["explicacion"]),
                   f"<i>{e(confianza_ref(it['ref'], con_fuentes=False))}</i>", ""]
    if s.get("historias_en_curso"):
        lineas += ["<b>Historias en curso</b>"]
        for h in s["historias_en_curso"]:
            lineas.append(f"• <b>{e(h['tema'])}:</b> {e(h['que_paso'])} <i>Qué sigue: {e(h['que_sigue'])}</i>")
            if fuentes_texto(h):
                lineas.append(f"  <i>{e(fuentes_texto(h))}</i>")
        lineas.append("")
    if s.get("ingenieria"):
        lineas += [f"⚙️ <b>IA e Ingeniería Mecánica:</b> {e(s['ingenieria'])}", ""]
    lineas.append("👀 <b>Para la semana que viene</b>")
    lineas += [f"• {e(x)}" for x in s["para_la_semana_que_viene"]]
    texto = "\n".join(lineas)

    botones = [{"text": f"{i} · {it['titulo_corto']}", "url": url_ref(base_url, it["ref"])}
               for i, it in enumerate(s["lo_mas_importante"], 1)]
    filas = [botones[k:k + 2] for k in range(0, len(botones), 2)]
    # Las secciones prácticas llegan en mensajes aparte; acá solo un botón a cada una, sin gastar texto.
    extras = [{"text": texto_boton, "url": f"{pagina_de(s, base_url)}#{campo}"}
              for texto_boton, campo in (("🧪 Probalo vos", "probalo"), ("🎓 Oportunidades", "oportunidades"))
              if s.get(campo)]
    if extras:
        filas.append(extras)
    filas.append([{"text": "📖 Resumen completo", "url": pagina_de(s, base_url)}])
    return texto, {"inline_keyboard": filas}


def mensaje_probalo(s):
    from publicar import e

    pr = s.get("probalo")
    if not pr:
        return None
    lineas = [f"🧪 <b>Probalo vos: {e(pr['herramienta'])}</b>", "", e(pr["que_es"]), "",
              f"<b>Para qué te sirve:</b> {e(pr['para_que_te_sirve'])}", f"<b>Costo:</b> {e(pr['costo'])}", "",
              "<b>Cómo probarlo</b>"]
    lineas += [f"{i}. {e(paso)}" for i, paso in enumerate(pr["pasos"], 1)]
    lineas += ["", f"<i>Ojo: {e(pr['ojo'])}</i>",
               f"<i>✅ Costo y pasos revisados en la página oficial el {e(fecha_corta(s['fecha']))}.</i>"]
    return "\n".join(lineas), {"inline_keyboard": [[{"text": f"Abrir {pr['herramienta']}"[:40], "url": pr["url"]}]]}


def mensaje_oportunidades(s):
    from publicar import e

    ops = s.get("oportunidades")
    if not ops:
        return None
    lineas = ["🎓 <b>Oportunidades de la semana</b>",
              "<i>Becas, cursos, concursos y charlas de IA e ingeniería.</i>",
              f"<i>✅ Cada una revisada en su página oficial el {e(fecha_corta(s['fecha']))}: requisitos, costo y "
              f"fechas. Antes de anotarte, confirmalo ahí.</i>", ""]
    for i, o in enumerate(ops, 1):
        lineas += [f"{TIPOS_OPORTUNIDAD[o['tipo']]} <b>{i}. {e(o['titulo'])}</b>", e(o["descripcion"]),
                   f"{e(o['quien'])} · {e(o['modalidad'])} · {e(o['costo'])}",
                   f"<b>{e(fechas_oportunidad(o))}</b> · Para: {e(o['para_quien'])}", ""]
    botones = [{"text": f"{i} · {o['tipo']}: {o['titulo']}"[:34], "url": o["url"]} for i, o in enumerate(ops, 1)]
    filas = [botones[k:k + 2] for k in range(0, len(botones), 2)]
    return "\n".join(lineas).rstrip(), {"inline_keyboard": filas}


def mensajes_telegram(s, base_url):
    """Los mensajes del domingo, en orden: [(clave de registro, (texto, teclado)), ...]."""
    mensajes = [("telegram", mensaje_telegram(s, base_url)),
                ("telegram_probalo", mensaje_probalo(s)),
                ("telegram_oportunidades", mensaje_oportunidades(s))]
    return [(clave, m) for clave, m in mensajes if m]


# ------------------------------------------------------------------ Mail

def html_mail(s, base_url):
    from publicar import e

    azul = "color:#3b5bdb"
    partes = [f'<div style="font-size:16px;line-height:1.55;color:#3d3d39;margin:8px 0">{e(p)}</div>'
              for p in s["panorama"]]
    partes.append('<div style="font-size:19px;font-weight:700;color:#1d1d1b;margin:18px 0 4px">Lo más importante</div>')
    for i, it in enumerate(s["lo_mas_importante"], 1):
        partes.append(
            f'<div style="padding:12px 0;border-top:1px solid #e3e1d9">'
            f'<div style="font-size:17px;font-weight:700;line-height:1.3;color:#1d1d1b">{i}. {e(it["titulo"])}</div>'
            f'<div style="font-size:15px;line-height:1.5;color:#3d3d39;margin-top:4px">{e(it["explicacion"])}</div>'
            f'<div style="margin-top:6px;font-size:14px;font-weight:600;color:#3d3d39">{e(confianza_ref(it["ref"]))}</div>'
            f'<div style="margin-top:6px"><a href="{e(url_ref(base_url, it["ref"]))}" style="{azul};font-size:14px;'
            f'font-weight:600;text-decoration:none">Ver la noticia del {e(dia_corto(it["ref"]["fecha"]))} →</a></div></div>')
    if s.get("historias_en_curso"):
        partes.append('<div style="font-size:19px;font-weight:700;color:#1d1d1b;margin:18px 0 4px">Historias en curso</div>')
        for h in s["historias_en_curso"]:
            partes.append(f'<div style="font-size:15px;line-height:1.5;color:#3d3d39;margin:8px 0">'
                          f'<strong>{e(h["tema"])}:</strong> {e(h["que_paso"])}<br><em>Qué sigue: {e(h["que_sigue"])}</em></div>')
    if s.get("ingenieria"):
        partes.append(f'<div style="padding:12px 14px;background:#eef2ff;border-radius:10px;font-size:15px;line-height:1.5;'
                      f'color:#1d1d1b;margin-top:14px">⚙️ <strong>IA e Ingeniería Mecánica:</strong> {e(s["ingenieria"])}</div>')
    titulo_seccion = '<div style="font-size:19px;font-weight:700;color:#1d1d1b;margin:18px 0 4px">{}</div>'
    pr = s.get("probalo")
    if pr:
        pasos = "".join(f"<li>{e(x)}</li>" for x in pr["pasos"])
        partes.append(titulo_seccion.format(f"🧪 Probalo vos: {e(pr['herramienta'])}"))
        partes.append(f'<div style="font-size:15px;line-height:1.5;color:#3d3d39">{e(pr["que_es"])}<br><br>'
                      f'<strong>Para qué te sirve:</strong> {e(pr["para_que_te_sirve"])}<br>'
                      f'<strong>Costo:</strong> {e(pr["costo"])}</div>'
                      f'<ol style="margin:8px 0;padding-left:20px;line-height:1.5;color:#3d3d39">{pasos}</ol>'
                      f'<div style="font-size:14px;color:#5f5e58"><em>Ojo: {e(pr["ojo"])}</em></div>'
                      f'<div style="margin-top:6px"><a href="{e(pr["url"])}" style="{azul};font-weight:600">Abrir {e(pr["herramienta"])} →</a></div>')
    if s.get("oportunidades"):
        partes.append(titulo_seccion.format("🎓 Oportunidades de la semana"))
        for o in s["oportunidades"]:
            partes.append(f'<div style="padding:10px 0;border-top:1px solid #e3e1d9;font-size:15px;line-height:1.5;color:#3d3d39">'
                          f'<strong>{TIPOS_OPORTUNIDAD[o["tipo"]]} {e(o["titulo"])}</strong><br>{e(o["descripcion"])}<br>'
                          f'{e(o["quien"])} · {e(o["modalidad"])} · {e(o["costo"])}<br>'
                          f'<strong>{e(fechas_oportunidad(o))}</strong> · Para: {e(o["para_quien"])}<br>'
                          f'<a href="{e(o["url"])}" style="{azul};font-weight:600">Ver la página oficial →</a></div>')
    partes.append('<div style="font-size:19px;font-weight:700;color:#1d1d1b;margin:18px 0 4px">👀 Para la semana que viene</div><ul style="margin:6px 0;padding-left:20px;line-height:1.5;color:#3d3d39">')
    partes += [f"<li>{e(x)}</li>" for x in s["para_la_semana_que_viene"]]
    partes.append("</ul>")
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;background:#f6f5f1">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f5f1"><tr><td align="center" style="padding:12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:640px;background:#ffffff;border-radius:14px">
<tr><td style="padding:20px;font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;text-align:left">
  <div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#5f5e58;font-weight:600">Resumen de la semana · {e(rango(s['desde'], s['hasta']))}</div>
  <div style="font-size:22px;font-weight:700;color:#1d1d1b;margin:4px 0 6px;line-height:1.3">{e(s['titulo'])}</div>
{''.join(partes)}
  <div style="padding-top:16px;font-size:12px;color:#5f5e58"><a href="{e(pagina_de(s, base_url))}" style="{azul}">Ver el resumen en la web</a></div>
</td></tr></table></td></tr></table></body></html>"""


def texto_mail(s, base_url):
    partes = [f"Resumen de la semana · {rango(s['desde'], s['hasta'])}", "", s["titulo"], ""]
    partes += [x for p in s["panorama"] for x in (p, "")]
    partes += ["LO MÁS IMPORTANTE", ""]
    for i, it in enumerate(s["lo_mas_importante"], 1):
        partes += [f"{i}. {it['titulo']}", it["explicacion"], url_ref(base_url, it["ref"]), ""]
    for h in s.get("historias_en_curso") or []:
        partes += [f"{h['tema']}: {h['que_paso']} Qué sigue: {h['que_sigue']}", ""]
    if s.get("ingenieria"):
        partes += [f"IA e Ingeniería Mecánica: {s['ingenieria']}", ""]
    pr = s.get("probalo")
    if pr:
        partes += [f"PROBALO VOS: {pr['herramienta']}", pr["que_es"], f"Para qué te sirve: {pr['para_que_te_sirve']}",
                   f"Costo: {pr['costo']}"] + [f"{i}. {x}" for i, x in enumerate(pr["pasos"], 1)]
        partes += [f"Ojo: {pr['ojo']}", pr["url"], ""]
    if s.get("oportunidades"):
        partes += ["OPORTUNIDADES DE LA SEMANA", ""]
        for o in s["oportunidades"]:
            partes += [f"{o['tipo']}: {o['titulo']}", o["descripcion"],
                       f"{o['quien']} · {o['modalidad']} · {o['costo']} · {fechas_oportunidad(o)}", o["url"], ""]
    partes += ["PARA LA SEMANA QUE VIENE"] + [f"- {x}" for x in s["para_la_semana_que_viene"]]
    partes += ["", pagina_de(s, base_url)]
    return "\n".join(partes)


# ------------------------------------------------------------------ Página

def html_semanal(s):
    from publicar import e, html_pagina

    def fuentes(item):
        lista = item.get("fuentes") or []
        if not lista:
            return ""
        enlaces = " · ".join(f'<a href="{e(f["url"])}" target="_blank" rel="noopener">{e(f["nombre"])}</a>' for f in lista)
        return f'<p class="nota-base">Fuentes de la novedad: {enlaces}</p>'

    partes = ['<nav class="nav"><span></span><a href="archivo.html">Archivo</a><span></span></nav>',
              f'<header><p class="sobre">Resumen de la semana · {e(rango(s["desde"], s["hasta"]))}</p>'
              f'<h1>{e(s["titulo"])}</h1>']
    partes += [f'<p class="intro">{e(p)}</p>' for p in s["panorama"]]
    partes.append('</header><h2 class="seccion">Lo más importante</h2>')
    for i, it in enumerate(s["lo_mas_importante"], 1):
        ref = it["ref"]
        partes.append(f'<article class="nota semana-item"><div class="meta"><span class="num">{i}</span>'
                      f'<span class="chip ver-{e(noticia_de(ref)["veracidad"]) if noticia_de(ref) else ""}">'
                      f'{e(confianza_ref(ref))}</span></div>'
                      f'<h2>{e(it["titulo"])}</h2><p>{e(it["explicacion"])}</p>{fuentes(it)}'
                      f'<p><a href="{ref["fecha"]}.html#{ref["seccion"]}{ref["numero"]}">'
                      f'Ver la noticia del {e(dia_corto(ref["fecha"]))} →</a></p></article>')
    if s.get("historias_en_curso"):
        partes.append('<h2 class="seccion">Historias en curso</h2>')
        for h in s["historias_en_curso"]:
            partes.append(f'<article class="nota semana-item"><h2>{e(h["tema"])}</h2><p>{e(h["que_paso"])}</p>'
                          f'<div class="caja importa"><strong>Qué sigue</strong><p>{e(h["que_sigue"])}</p></div>'
                          f'{fuentes(h)}</article>')
    if s.get("ingenieria"):
        partes.append(f'<h2 class="seccion">⚙️ IA e Ingeniería Mecánica</h2><div class="caja importa"><p>{e(s["ingenieria"])}</p></div>')
    pr = s.get("probalo")
    if pr:
        pasos = "".join(f"<li>{e(x)}</li>" for x in pr["pasos"])
        partes.append(f'<h2 class="seccion" id="probalo">🧪 Probalo vos: {e(pr["herramienta"])}</h2>'
                      f'<article class="nota semana-item"><p>{e(pr["que_es"])}</p>'
                      f'<p><strong>Para qué te sirve:</strong> {e(pr["para_que_te_sirve"])}</p>'
                      f'<p><strong>Costo:</strong> {e(pr["costo"])}</p><h3>Cómo probarlo</h3><ol class="mirar">{pasos}</ol>'
                      f'<div class="caja jon"><strong>Ojo</strong><p>{e(pr["ojo"])}</p></div>'
                      f'<p><a href="{e(pr["url"])}" target="_blank" rel="noopener">Abrir {e(pr["herramienta"])} →</a></p>'
                      f'{fuentes(pr)}</article>')
    if s.get("oportunidades"):
        partes.append('<h2 class="seccion" id="oportunidades">🎓 Oportunidades de la semana</h2>')
        for o in s["oportunidades"]:
            partes.append(f'<article class="nota semana-item"><div class="meta"><span class="chip">'
                          f'{TIPOS_OPORTUNIDAD[o["tipo"]]} {e(o["tipo"])}</span><span class="chip">{e(o["costo"])}</span></div>'
                          f'<h2>{e(o["titulo"])}</h2><p>{e(o["descripcion"])}</p>'
                          f'<p>{e(o["quien"])} · {e(o["modalidad"])}<br><strong>{e(fechas_oportunidad(o))}</strong><br>'
                          f'Para: {e(o["para_quien"])}</p>'
                          f'<p><a href="{e(o["url"])}" target="_blank" rel="noopener">Ver la página oficial →</a></p></article>')
    partes.append('<h2 class="seccion">👀 Para la semana que viene</h2><ul class="mirar">')
    partes += [f"<li>{e(x)}</li>" for x in s["para_la_semana_que_viene"]]
    partes.append("</ul>")
    return html_pagina(f"Resumen de la semana · {rango(s['desde'], s['hasta'])}", "\n".join(partes), s["titulo"])


def main():
    consola_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", default=hoy_ar())
    args = ap.parse_args()
    print(*semana_de(args.fecha))


if __name__ == "__main__":
    main()
