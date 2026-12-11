"""Genera la web en catalán, inglés, francés, alemán, portugués e italiano a partir de web/index.html (el original, en castellano).

    .venv\\Scripts\\python scripts\\generar_idiomas.py            (escribe web/ca/, en/, fr/, de/, pt/ e it/)
    .venv\\Scripts\\python scripts\\generar_idiomas.py --faltan    (lista los textos sin traducir)
    .venv\\Scripts\\python scripts\\generar_idiomas.py --claves    (escribe scripts/i18n/claves.txt)

Los textos traducidos están en scripts/i18n/<idioma>.json: «texto en castellano» -> «traducción».
Un texto que no esté en el diccionario se queda en castellano. Hay que volver a ejecutar este script
cada vez que cambies web/index.html, y subir también las carpetas generadas. Para añadir un idioma: una entrada en TODOS, su <idioma>.json y su nombre en web/idioma.js.
"""
import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
DICC = Path(__file__).resolve().parent / "i18n"
SITIO = "https://control-gestos.vercel.app"
# Todos los idiomas de la web, en el orden del selector. El castellano es el original (web/index.html).
TODOS = {
    "es": {"nombre": "Español", "locale": "es_ES", "fecha": "es-ES"},
    "ca": {"nombre": "Català", "locale": "ca_ES", "fecha": "ca-ES"},
    "en": {"nombre": "English", "locale": "en_US", "fecha": "en-GB"},
    "fr": {"nombre": "Français", "locale": "fr_FR", "fecha": "fr-FR"},
    "de": {"nombre": "Deutsch", "locale": "de_DE", "fecha": "de-DE"},
    "pt": {"nombre": "Português", "locale": "pt_PT", "fecha": "pt-PT"},
    "it": {"nombre": "Italiano", "locale": "it_IT", "fecha": "it-IT"},
}
IDIOMAS = {k: v for k, v in TODOS.items() if k != "es"}
NO_TRADUCIR = {v["nombre"] for v in TODOS.values()} | {"ES", "CA", "EN", "FR", "DE", "PT", "IT"}


def ruta_idioma(lang):
    return "/" if lang == "es" else "/%s/" % lang


def bloque_hreflang():
    l = ['<link rel="alternate" hreflang="%s" href="%s%s">' % (k, SITIO, ruta_idioma(k)) for k in TODOS]
    l.append('<link rel="alternate" hreflang="x-default" href="%s/">' % SITIO)
    return "<!--HREFLANG-->" + "\n".join(l) + "<!--/HREFLANG-->"


def bloque_menu(actual, etiqueta="Idioma"):
    items = []
    for k, v in TODOS.items():
        cur = ' aria-current="true"' if k == actual else ""
        items.append('<li><a href="%s" hreflang="%s" lang="%s"%s>%s<small>%s</small></a></li>' % (ruta_idioma(k), k, k, cur, v["nombre"], k.upper()))
    globo = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.9 5.6 3.9 9s-1.3 6.4-3.9 9c-2.6-2.6-3.9-5.6-3.9-9S9.4 5.6 12 3z"/></svg>'
    return '<!--LANGMENU--><details class="lang" id="lang"><summary aria-label="%s">%s<b>%s</b></summary><ul>%s</ul></details><!--/LANGMENU-->' % (actual.upper() + " · " + etiqueta, globo, actual.upper(), "".join(items))


def poner_bloques(h, actual, etiqueta="Idioma"):
    h = re.sub(r"<!--HREFLANG-->.*?<!--/HREFLANG-->", lambda m: bloque_hreflang(), h, flags=re.S)
    h = re.sub(r"<!--LANGMENU-->.*?<!--/LANGMENU-->", lambda m: bloque_menu(actual, etiqueta), h, flags=re.S)
    return h
BLOQUES = re.compile(r"(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>)", re.S)
LITERAL = re.compile(r"'((?:[^'\\\n]|\\.)+)'|\"((?:[^\"\\\n]|\\.)+)\"|`((?:[^`\\]|\\.)+)`")
ATRIBUTOS = ("aria-label", "alt", "title", "placeholder")
META_TEXTO = re.compile(r'(<meta\s+(?:name|property)="(?:description|og:description|og:title|og:image:alt|twitter:title|twitter:description|twitter:image:alt)"\s+content=")([^"]*)(")')


def normalizar(t):
    return " ".join(html.unescape(t).split())


def es_js_traducible(t):
    if not re.search(r"[A-Za-zÁ-ú]{2,}", t) or re.fullmatch(r"[a-z][a-zA-Z0-9_\-]*", t):
        return False
    if re.search(r"^(#|\.|https?:|\[|\w+\[|\w+:|M\d|rgba?\(|translate|var\(|\d)", t):
        return False
    if not (re.search(r"[A-ZÁ-Ú]", t[0]) or re.search(r"[áéíóúñ¿¡…→]", t)):
        return False
    return not (re.search(r"[{}]|=>|\$\{", t) and not re.search(r"[áéíóúñ]", t))


def partir(texto):
    """Devuelve la lista de (es_codigo, contenido) del html: bloques de código y trozos de marcado."""
    return [(i % 2 == 1, p) for i, p in enumerate(BLOQUES.split(texto))]


def claves(origen):
    """Todos los textos traducibles del html, en orden y sin repetir."""
    vistas = {}
    origen = re.sub(r"<!--LANGMENU-->.*?<!--/LANGMENU-->", "", origen, flags=re.S)

    def anotar(t):
        if t and re.search(r"[A-Za-zÁ-ú]{2,}", t):
            vistas.setdefault(t, None)

    for codigo, trozo in partir(origen):
        if codigo:
            if 'type="application/ld+json"' in trozo[:80]:
                datos = json.loads(re.search(r">(.*)</script>", trozo, re.S).group(1))
                recorrer(datos, anotar)
            elif "<script" in trozo[:8] and "importmap" not in trozo[:80]:
                for m in LITERAL.finditer(re.sub(r"(?m)^\s*//.*$", "", trozo)):
                    t = m.group(1) or m.group(2) or m.group(3)
                    if es_js_traducible(t):
                        anotar(t)
            continue
        for m in re.finditer(r">([^<>]+)<", trozo):
            anotar(normalizar(m.group(1)))
        for a in ATRIBUTOS:
            for m in re.finditer(r'\b%s="([^"]*)"' % a, trozo):
                anotar(normalizar(m.group(1)))
        for m in META_TEXTO.finditer(trozo):
            anotar(normalizar(m.group(2)))
    return list(vistas)


def recorrer(nodo, f):
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k in ("name", "text", "description"):
                if isinstance(v, str):
                    f(v)
            recorrer(v, f)
    elif isinstance(nodo, list):
        for v in nodo:
            recorrer(v, f)


def traducir_json(nodo, d, lang):
    if isinstance(nodo, dict):
        for k, v in list(nodo.items()):
            if k in ("name", "text", "description") and isinstance(v, str):
                nodo[k] = d.get(v, v)
            elif k == "inLanguage":
                nodo[k] = lang
            else:
                traducir_json(v, d, lang)
    elif isinstance(nodo, list):
        for v in nodo:
            traducir_json(v, d, lang)


def esc_js(t, comilla):
    return t.replace("\\", "\\\\").replace(comilla, "\\" + comilla)


def traducir_js(codigo, d):
    claves_js = sorted((k for k in d if es_js_traducible(k)), key=len, reverse=True)
    for k in claves_js:
        v = d[k]
        for q in ("'", '"'):
            codigo = codigo.replace(q + k + q, q + esc_js(v, q) + q)
    return codigo


def rutas_absolutas(h):
    h = h.replace("./vendor/", "/vendor/")
    h = re.sub(r"""(["'`(=])vendor/""", r"\1/vendor/", h)
    h = h.replace("fetch('versiones.json'", "fetch('/versiones.json'")
    for pagina in ("privacidad.html", "cambios.html", "og.png"):
        h = h.replace('href="%s"' % pagina, 'href="/%s"' % pagina)
    return h


def generar(lang, origen, d):
    info = IDIOMAS[lang]
    salida = []
    for codigo, trozo in partir(origen):
        if codigo:
            if 'type="application/ld+json"' in trozo[:80]:
                m = re.search(r"(<script[^>]*>)(.*)(</script>)", trozo, re.S)
                datos = json.loads(m.group(2))
                traducir_json(datos, d, lang)
                trozo = m.group(1) + json.dumps(datos, ensure_ascii=False) + m.group(3)
            elif "importmap" not in trozo[:80] and trozo.startswith("<script"):
                m = re.search(r"(<script[^>]*>)(.*)(</script>)", trozo, re.S)
                cuerpo = traducir_js(m.group(2), d)
                cuerpo = cuerpo.replace("toLocaleDateString('es-ES'", "toLocaleDateString('%s'" % info["fecha"])
                trozo = m.group(1) + cuerpo + m.group(3)
            salida.append(trozo)
            continue

        def texto(m):
            crudo = m.group(1)
            k = normalizar(crudo)
            if k in d:
                izq = crudo[: len(crudo) - len(crudo.lstrip())]
                der = crudo[len(crudo.rstrip()):]
                return ">" + izq + html.escape(d[k], quote=False) + der + "<"
            return m.group(0)

        trozo = re.sub(r">([^<>]+)<", texto, trozo)
        for a in ATRIBUTOS:
            trozo = re.sub(r'\b%s="([^"]*)"' % a,
                           lambda m, a=a: '%s="%s"' % (a, html.escape(d[normalizar(m.group(1))], quote=True)) if normalizar(m.group(1)) in d else m.group(0), trozo)
        trozo = META_TEXTO.sub(lambda m: m.group(1) + (html.escape(d[normalizar(m.group(2))], quote=True) if normalizar(m.group(2)) in d else m.group(2)) + m.group(3), trozo)
        salida.append(trozo)
    h = rutas_absolutas("".join(salida))
    h = h.replace('<html lang="es">', '<html lang="%s">' % lang)
    h = poner_bloques(h, lang, html.escape(d.get("Idioma", "Idioma"), quote=True))
    h = h.replace('<link rel="canonical" href="%s/">' % SITIO, '<link rel="canonical" href="%s/%s/">' % (SITIO, lang))
    h = h.replace('<meta property="og:url" content="%s/">' % SITIO, '<meta property="og:url" content="%s/%s/">' % (SITIO, lang))
    h = h.replace('<meta property="og:locale" content="es_ES">', '<meta property="og:locale" content="%s">' % info["locale"])
    if (WEB / ("og-%s.png" % lang)).exists():
        h = h.replace("%s/og.png" % SITIO, "%s/og-%s.png" % (SITIO, lang))
    return h


def main():
    origen = (WEB / "index.html").read_text(encoding="utf-8").replace("\r\n", "\n")
    nuevo = poner_bloques(origen, "es")
    if nuevo != origen:
        (WEB / "index.html").write_text(nuevo, encoding="utf-8", newline="\n")
        origen = nuevo
    todas = claves(origen)
    if "--claves" in sys.argv:
        (DICC / "claves.txt").write_text("\n".join(todas), encoding="utf-8")
        print(len(todas), "textos -> scripts/i18n/claves.txt")
        return
    for lang in IDIOMAS:
        ruta = DICC / (lang + ".json")
        d = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
        faltan = [k for k in todas if k not in d]
        if "--faltan" in sys.argv:
            print("== %s: faltan %d de %d" % (lang, len(faltan), len(todas)))
            for k in faltan:
                if k not in NO_TRADUCIR:
                    print("  ", k[:110])
            continue
        carpeta = WEB / lang
        carpeta.mkdir(exist_ok=True)
        (carpeta / "index.html").write_text(generar(lang, origen, d), encoding="utf-8", newline="\n")
        print("%s: %d textos sin traducir (se quedan en castellano)" % (lang, len(faltan)))


if __name__ == "__main__":
    main()
