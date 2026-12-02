"""Herramienta de desarrollo: envuelve en tr("...") los textos visibles de la interfaz.

Solo toca cadenas normales (no f-strings) en las posiciones de texto de llamadas conocidas
(QLabel(texto), Boton(texto), setText(texto), setToolTip(texto)...), nunca nombres de
iconos u objectName. Añade `from interfaz.idioma import tr` si hace falta.

    .venv\\Scripts\\python -m herramientas.envolver_textos interfaz/pantallas/*.py
"""
import io
import re
import sys
import tokenize
from pathlib import Path

# llamada -> (posiciones con texto, argumentos con nombre que son texto)
REGLAS = {
    "QLabel": ({0}, set()), "Boton": ({0}, {"ayuda"}), "QPushButton": ({0}, set()), "QCheckBox": ({0}, set()),
    "QAction": ({0}, set()), "CasillaInterruptor": ({0, 1}, set()), "fila": ({0, 2}, {"descripcion"}),
    "campo": ({0, 2}, set()), "seccion": ({0, 1}, set()), "pagina_con_scroll": ({0, 1}, set()),
    "comprobacion": ({0}, set()), "texto": ({0}, set()), "ficha": ({0}, set()),
    "setText": ({0}, set()), "setToolTip": ({0}, set()), "setPlaceholderText": ({0}, set()),
    "setAccessibleName": ({0}, set()), "setWindowTitle": ({0}, set()), "setInformativeText": ({0}, set()),
    "addItem": ({0}, set()), "addRow": ({0}, set()), "addButton": ({0}, set()), "addTab": ({1}, set()),
    "question": ({1, 2}, set()), "warning": ({1, 2}, set()), "information": ({1, 2}, set()),
    "getSaveFileName": ({1}, set()), "getOpenFileName": ({1}, set()), "getColor": ({2}, set()),
    "showMessage": ({1}, set()), "anadir_historial": ({0, 1}, set()), "poner_gesto": ({0}, set()),
    "superponer": ({0}, set()), "mostrar": ({0, 1}, set()), "_marcar": ({2}, set()),
    "Interruptor": (set(), {"nombre_accesible"}), "Segmentado": (set(), {"nombre_accesible"}),
    "SelectorOpciones": (set(), {"nombre_accesible"}), "Deslizador": (set(), {"nombre_accesible"}),
    "VistaCamara": ({0}, set()), "panel_con_capa": (set(), {"titulo"}),
}
COMUNES = {"placeholderText", "nombre_accesible", "toolTip"}   # en cualquier llamada


def _es_texto(token):
    t = token.string
    prefijo = re.match(r"^[a-zA-Z]*", t).group(0).lower()
    if "f" in prefijo or "b" in prefijo:
        return False
    contenido = t[len(prefijo):].strip("'\"")
    return bool(contenido.strip()) and any(c.isalpha() for c in contenido)


def envolver(codigo):
    tokens = list(tokenize.generate_tokens(io.StringIO(codigo).readline))
    pila = []          # [nombre, posición, nombre_argumento, nivel]
    trozos = []        # (inicio, fin) de cada grupo de cadenas a envolver
    anterior = None
    grupo = None
    for i, tok in enumerate(tokens):
        if tok.type == tokenize.OP and tok.string in "([{":
            nombre = anterior.string if (tok.string == "(" and anterior is not None and anterior.type == tokenize.NAME) else None
            pila.append([nombre, 0, None])
        elif tok.type == tokenize.OP and tok.string in ")]}":
            if pila:
                pila.pop()
        elif tok.type == tokenize.OP and tok.string == "," and pila:
            pila[-1][1] += 1
            pila[-1][2] = None
        elif tok.type == tokenize.OP and tok.string == "=" and pila and anterior is not None and anterior.type == tokenize.NAME:
            pila[-1][2] = anterior.string
        if tok.type == tokenize.STRING and pila and pila[-1][0] is not None and _es_texto(tok):
            nombre, posicion, clave = pila[-1]
            ya = anterior is not None and anterior.type == tokenize.OP and anterior.string == "(" and \
                i >= 2 and tokens[i - 2].string == "tr"
            posiciones, claves = REGLAS.get(nombre, (set(), set()))
            vale = (clave is None and posicion in posiciones) or (clave is not None and (clave in claves or clave in COMUNES))
            if vale and not ya and nombre != "tr":
                if grupo is not None and grupo[2] == id(pila[-1]) and anterior is not None and anterior.type in (tokenize.STRING, tokenize.NL):
                    grupo[1] = tok.end   # cadena pegada a la anterior ("a" "b")
                else:
                    grupo = [tok.start, tok.end, id(pila[-1])]
                    trozos.append(grupo)
                anterior = tok
                continue
        if tok.type not in (tokenize.NL, tokenize.COMMENT):
            anterior = tok
            if tok.type != tokenize.STRING:
                grupo = None
    # Fuera los grupos pegados a una f-string ("texto " f"{valor}"): esos se traducen a mano
    fstrings = {getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_END") if hasattr(tokenize, n)}
    posiciones = {t.start: i for i, t in enumerate(tokens)}
    finales = {t.end: i for i, t in enumerate(tokens)}

    def vecino(i, paso):
        i += paso
        while 0 <= i < len(tokens) and tokens[i].type in (tokenize.NL, tokenize.COMMENT):
            i += paso
        return tokens[i] if 0 <= i < len(tokens) else None

    def aislado(grupo):
        antes = vecino(posiciones[grupo[0]], -1)
        despues = vecino(finales[grupo[1]], 1)
        for t in (antes, despues):
            if t is not None and (t.type == tokenize.STRING or t.type in fstrings):
                return False
        return True
    trozos = [g for g in trozos if aislado(g)]
    if not trozos:
        return codigo, 0
    lineas = codigo.splitlines(keepends=True)
    inicio_linea = [0]
    for linea in lineas:
        inicio_linea.append(inicio_linea[-1] + len(linea))

    def offset(pos):
        return inicio_linea[pos[0] - 1] + pos[1]
    resultado = codigo
    for inicio, fin, _ in sorted(trozos, key=lambda t: t[0], reverse=True):
        a, b = offset(inicio), offset(fin)
        resultado = resultado[:a] + "tr(" + resultado[a:b] + ")" + resultado[b:]
    return resultado, len(trozos)


def anadir_importacion(codigo):
    if re.search(r"^from interfaz\.idioma import .*\btr\b", codigo, re.M):
        return codigo
    import ast
    arbol = ast.parse(codigo)
    ultima = max((n.end_lineno for n in arbol.body if isinstance(n, (ast.Import, ast.ImportFrom))), default=0)
    lineas = codigo.splitlines(keepends=True)
    lineas.insert(ultima, "from interfaz.idioma import tr\n")
    return "".join(lineas)


def main(rutas):
    total = 0
    for ruta in rutas:
        ruta = Path(ruta)
        codigo = ruta.read_text(encoding="utf-8-sig")
        nuevo, n = envolver(codigo)
        if n:
            nuevo = anadir_importacion(nuevo)
            compile(nuevo, str(ruta), "exec")   # que siga siendo Python válido
            ruta.write_text(nuevo, encoding="utf-8")
        print(f"{ruta}: {n} textos")
        total += n
    print("total:", total)


if __name__ == "__main__":
    main(sys.argv[1:])
