"""Control de calidad de una edición antes de publicarla.

Uso: python scripts/validar.py AAAA-MM-DD   (o la ruta a un .json, también semanales/semana-AAAA-Wss.json)
Sale con código 1 si hay errores; las advertencias no frenan la publicación.
"""
import html
import pathlib
import re
import sys
import urllib.parse

from comun import EDICIONES, consola_utf8, ediciones_anteriores, leer_json

CATEGORIAS = {"Modelos", "Herramientas", "Empresas", "Investigación", "Regulación",
              "Trabajo y sociedad", "Hardware", "Seguridad"}
CATEGORIAS_ING = {"Diseño y simulación", "Manufactura", "Robótica", "Materiales", "Energía",
                  "Mantenimiento", "Investigación"}
VERACIDAD = {"oficial", "confirmada", "sin_confirmar"}
TIPOS_FUENTE = {"oficial", "medio", "especialista", "jon"}
# Palabras mínimas y máximas de la explicación según de qué texto sale el resumen.
BASES_JON = {"resumen_escrito": (250, 550), "descripcion": (80, 300)}


def largo_telegram(texto):
    """Largo como lo cuenta Telegram: sin las etiquetas y con cada emoji contando doble."""
    visible = html.unescape(re.sub(r"<[^>]+>", "", texto))
    return len(visible.encode("utf-16-le")) // 2


def dominio(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def validar_resumen_jon(ed, E, A):
    r = ed.get("jon_resumen")
    if not ed.get("jon_video"):
        if r:
            E("Hay 'jon_resumen' pero 'jon_video' es null.")
        return
    if not isinstance(r, dict):
        E("Falta 'jon_resumen': cada video de Jon lleva su resumen largo.")
        return
    if r.get("base") not in BASES_JON:
        E(f"'jon_resumen.base' inválida ({r.get('base')!r}). Opciones: {', '.join(sorted(BASES_JON))}.")
        return
    if not isinstance(r.get("de_que_trata"), str) or not r["de_que_trata"].strip():
        E("Falta 'jon_resumen.de_que_trata'.")
    elif len(r["de_que_trata"]) > 400:
        E(f"'jon_resumen.de_que_trata' tiene {len(r['de_que_trata'])} caracteres (máx. 400).")
    parrafos = r.get("explicacion")
    if not isinstance(parrafos, list) or not all(isinstance(x, str) and x.strip() for x in parrafos):
        E("'jon_resumen.explicacion' tiene que ser una lista de párrafos (texto).")
    else:
        palabras = sum(len(x.split()) for x in parrafos)
        minimo, maximo = BASES_JON[r["base"]]
        if not minimo <= palabras <= maximo:
            E(f"'jon_resumen.explicacion' tiene {palabras} palabras (entre {minimo} y {maximo}).")
    puntos = r.get("puntos_clave")
    if not isinstance(puntos, list) or not 3 <= len(puntos) <= 10:
        E("'jon_resumen.puntos_clave' tiene que tener entre 3 y 10 puntos.")
        return
    for i, p in enumerate(puntos, 1):
        if not isinstance(p, dict) or not isinstance(p.get("texto"), str) or not p["texto"].strip():
            E(f"Punto clave {i}: falta 'texto'.")
            continue
        if len(p["texto"]) > 220:
            E(f"Punto clave {i}: tiene {len(p['texto'])} caracteres (máx. 220).")
        seg = p.get("segundo")
        if seg is not None and (not isinstance(seg, int) or isinstance(seg, bool) or seg < 0):
            E(f"Punto clave {i}: 'segundo' tiene que ser un entero ≥ 0 o null.")


def validar_noticia(n, p, jon, categorias, E, A):
    if not isinstance(n, dict):
        E(f"{p}: no es un objeto.")
        return
    for campo, maximo in (("titulo", 120), ("titulo_corto", 28), ("breve", 260), ("por_que_importa", 400)):
        v = n.get(campo)
        if not isinstance(v, str) or not v.strip():
            E(f"{p}: falta '{campo}'.")
        elif len(v) > maximo:
            E(f"{p}: '{campo}' tiene {len(v)} caracteres (máx. {maximo}).")
    if n.get("categoria") not in categorias:
        E(f"{p}: 'categoria' inválida ({n.get('categoria')!r}). Opciones: {', '.join(sorted(categorias))}.")
    if n.get("veracidad") not in VERACIDAD:
        E(f"{p}: 'veracidad' inválida ({n.get('veracidad')!r}). Opciones: {', '.join(sorted(VERACIDAD))}.")

    detalle = n.get("detalle")
    if not isinstance(detalle, list) or not all(isinstance(x, str) and x.strip() for x in detalle):
        E(f"{p}: 'detalle' tiene que ser una lista de párrafos (texto).")
    else:
        if not 2 <= len(detalle) <= 5:
            E(f"{p}: 'detalle' tiene {len(detalle)} párrafos (entre 2 y 5).")
        palabras = sum(len(x.split()) for x in detalle)
        if not 80 <= palabras <= 400:
            A(f"{p}: 'detalle' tiene {palabras} palabras (ideal 120 a 300).")

    if n.get("jon_opina") is not None and not isinstance(n.get("jon_opina"), str):
        E(f"{p}: 'jon_opina' tiene que ser texto o null.")
    seg = n.get("jon_segundo")
    if seg is not None:
        if not isinstance(seg, int) or isinstance(seg, bool) or seg < 0:
            E(f"{p}: 'jon_segundo' tiene que ser un entero ≥ 0 o null.")
        elif not jon:
            E(f"{p}: tiene 'jon_segundo' pero la edición no tiene 'jon_video'.")

    fuentes = n.get("fuentes")
    if not isinstance(fuentes, list) or not fuentes:
        E(f"{p}: necesita al menos una fuente.")
        return
    dominios = set()
    for j, f in enumerate(fuentes, 1):
        if not isinstance(f, dict) or not f.get("nombre") or not f.get("url"):
            E(f"{p}, fuente {j}: necesita 'nombre' y 'url'.")
            continue
        url = f["url"]
        if not url.startswith("https://") and not url.startswith("http://"):
            E(f"{p}, fuente {j}: la URL no empieza con http(s)://.")
        if "news.google.com" in url:
            E(f"{p}, fuente {j}: no citar links de Google Noticias; buscar la URL original.")
        if f.get("tipo") not in TIPOS_FUENTE:
            E(f"{p}, fuente {j}: 'tipo' inválido ({f.get('tipo')!r}).")
        if f.get("tipo") != "jon":
            dominios.add(dominio(url))
    tipos = [f.get("tipo") for f in fuentes if isinstance(f, dict)]
    if n.get("veracidad") == "oficial" and "oficial" not in tipos:
        E(f"{p}: dice 'oficial' pero ninguna fuente es de tipo 'oficial'.")
    if n.get("veracidad") == "confirmada" and len(dominios) < 2:
        E(f"{p}: dice 'confirmada' pero no tiene 2 fuentes de sitios distintos.")


def validar(ed, nombre_archivo=None):
    errores, avisos = [], []
    E, A = errores.append, avisos.append

    if not isinstance(ed, dict):
        return ["La edición no es un objeto JSON."], []
    fecha = ed.get("fecha")
    if not isinstance(fecha, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
        E("'fecha' falta o no tiene formato AAAA-MM-DD.")
    elif nombre_archivo and nombre_archivo != fecha:
        E(f"El archivo se llama {nombre_archivo}.json pero 'fecha' dice {fecha}.")

    intro = ed.get("intro")
    if not isinstance(intro, str) or not intro.strip():
        E("'intro' falta o está vacía.")
    elif len(intro) > 280:
        E(f"'intro' tiene {len(intro)} caracteres (máx. 280).")

    jon = ed.get("jon_video")
    if jon is not None:
        if not isinstance(jon, dict) or not jon.get("id") or not jon.get("titulo"):
            E("'jon_video' debe ser null o tener al menos 'id' y 'titulo'.")

    validar_resumen_jon(ed, E, A)

    noticias = ed.get("noticias")
    if not isinstance(noticias, list) or not noticias:
        return errores + ["'noticias' falta o está vacía."], avisos
    if not 3 <= len(noticias) <= 12:
        E(f"Hay {len(noticias)} noticias (tiene que haber entre 3 y 12).")
    elif not 6 <= len(noticias) <= 10:
        A(f"Hay {len(noticias)} noticias (lo ideal es entre 6 y 10).")

    for i, n in enumerate(noticias, 1):
        validar_noticia(n, f"Noticia {i}", jon, CATEGORIAS, E, A)

    ingenieria = ed.get("noticias_ingenieria") or []
    if not isinstance(ingenieria, list):
        E("'noticias_ingenieria' tiene que ser una lista.")
        ingenieria = []
    elif len(ingenieria) > 5:
        E(f"Hay {len(ingenieria)} noticias de ingeniería (máx. 5).")
    elif not ingenieria:
        A("Hoy no hay noticias de IA e ingeniería mecánica.")
    for i, n in enumerate(ingenieria, 1):
        validar_noticia(n, f"Noticia de ingeniería {i}", jon, CATEGORIAS_ING, E, A)

    if (ed.get("jon_resumen") or {}).get("base") == "resumen_escrito" and not any(
            isinstance(n, dict) and n.get("jon_segundo") is not None for n in noticias):
        A("Hay video de noticias de Jon, pero ninguna noticia tiene 'jon_segundo'.")

    # Repeticiones con ediciones anteriores (solo aviso).
    if isinstance(fecha, str):
        previos = {re.sub(r"\W+", "", x.get("titulo", "").lower())
                   for e in ediciones_anteriores(fecha, 3)
                   for x in e.get("noticias", []) + e.get("noticias_ingenieria", [])}
        for n in noticias + ingenieria:
            if isinstance(n, dict) and re.sub(r"\W+", "", str(n.get("titulo", "")).lower()) in previos:
                A(f"'{n.get('titulo')}': el título es igual a uno de una edición anterior.")

    # El mensaje de Telegram tiene que entrar en un solo mensaje.
    if not errores:
        from publicar import mensaje_ingenieria, mensaje_jon, mensaje_telegram
        texto, _ = mensaje_telegram(ed, "https://ejemplo.github.io/noticias-ia")
        if largo_telegram(texto) > 4096:
            E(f"El mensaje de Telegram queda de {largo_telegram(texto)} caracteres (máx. 4096): acortá 'breve' o 'intro'.")
        mensaje_ing = mensaje_ingenieria(ed, "https://ejemplo.github.io/noticias-ia")
        if mensaje_ing and largo_telegram(mensaje_ing[0]) > 4096:
            E("El mensaje de ingeniería supera los 4096 caracteres: acortá los 'breve'.")
        if largo_telegram(mensaje_jon(ed) or "") > 4096:
            E(f"El mensaje del video de Jon queda de {largo_telegram(mensaje_jon(ed))} caracteres (máx. 4096): acortá 'jon_resumen'.")
    return errores, avisos


def main():
    consola_utf8()
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    arg = sys.argv[1]
    ruta = pathlib.Path(arg) if arg.endswith(".json") else EDICIONES / f"{arg}.json"
    if not ruta.exists():
        print(f"ERROR: no existe {ruta}")
        sys.exit(1)
    try:
        ed = leer_json(ruta)
    except ValueError as e:
        print(f"ERROR: el JSON está mal formado: {e}")
        sys.exit(1)
    if ruta.stem.startswith("semana-"):
        from semanal import validar_semanal
        errores, avisos = validar_semanal(ed, ruta.stem)
    else:
        errores, avisos = validar(ed, ruta.stem)
    for a in avisos:
        print("AVISO:", a)
    for e in errores:
        print("ERROR:", e)
    if errores:
        print(f"\n{len(errores)} error(es). Corregir y volver a validar.")
        sys.exit(1)
    print("OK: la edición está lista.")


if __name__ == "__main__":
    main()
