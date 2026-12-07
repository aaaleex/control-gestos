"""Genera la web en catalán e inglés a partir de web/index.html (el original, en castellano).

    .venv\\Scripts\\python scripts\\generar_idiomas.py            (escribe web/en/ y web/ca/)
    .venv\\Scripts\\python scripts\\generar_idiomas.py --faltan    (lista los textos sin traducir)
    .venv\\Scripts\\python scripts\\generar_idiomas.py --claves    (escribe scripts/i18n/claves.txt)

Los textos traducidos están en scripts/i18n/en.json y ca.json: «texto en castellano» -> «traducción».
Un texto que no esté en el diccionario se queda en castellano. Hay que volver a ejecutar este script
cada vez que cambies web/index.html, y subir también web/en/ y web/ca/.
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
IDIOMAS = {
    "en": {"nombre": "English", "locale": "en_US", "fecha": "en-GB"},
    "ca": {"nombre": "Català", "locale": "ca_ES", "fecha": "ca-ES"},
}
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
    h = h.replace('<link rel="canonical" href="%s/">' % SITIO, '<link rel="canonical" href="%s/%s/">' % (SITIO, lang))
    h = h.replace('<meta property="og:url" content="%s/">' % SITIO, '<meta property="og:url" content="%s/%s/">' % (SITIO, lang))
    h = h.replace('<meta property="og:locale" content="es_ES">', '<meta property="og:locale" content="%s">' % info["locale"])
    if (WEB / ("og-%s.png" % lang)).exists():
        h = h.replace("%s/og.png" % SITIO, "%s/og-%s.png" % (SITIO, lang))
    # El selector de idioma señala la página actual
    h = h.replace('<a href="/" hreflang="es" lang="es" aria-current="true">', '<a href="/" hreflang="es" lang="es">')
    h = h.replace('<a href="/%s/" hreflang="%s" lang="%s">' % (lang, lang, lang), '<a href="/%s/" hreflang="%s" lang="%s" aria-current="true">' % (lang, lang, lang))
    return h


def main():
    origen = (WEB / "index.html").read_text(encoding="utf-8").replace("\r\n", "\n")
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
                print("  ", k[:110])
            continue
        carpeta = WEB / lang
        carpeta.mkdir(exist_ok=True)
        (carpeta / "index.html").write_text(generar(lang, origen, d), encoding="utf-8", newline="\n")
        print("%s: %d textos sin traducir (se quedan en castellano)" % (lang, len(faltan)))


if __name__ == "__main__":
    main()
