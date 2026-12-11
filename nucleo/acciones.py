"""Catálogo de acciones que se pueden ejecutar en el PC.

En la configuración, cada gesto tiene una acción como {"tipo": "subir_volumen"}.
Algunas llevan un valor, p. ej. {"tipo": "abrir_web", "valor": "https://..."}.

Para añadir una acción nueva:
  - Si es una combinación de teclas fija, basta una línea con `_teclas(...)` en ACCIONES.
  - Si no, escribe una función que reciba el diccionario de la acción y devuelva un
    texto corto de lo que hizo (o None si no hizo nada), y añádela con `_accion(...)`.
"""
import ctypes
import os
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

import win32com.client
from pynput.keyboard import Controller as Teclado
from pynput.keyboard import Key, KeyCode
from pynput.mouse import Button
from pynput.mouse import Controller as Raton

teclado = Teclado()
raton = Raton()

# La aplicación pone aquí la función que desactiva el reconocimiento
al_desactivar = None

# Recordamos si fuimos nosotros quienes minimizamos, para que restaurar
# solo actúe en ese caso
_ventanas_minimizadas = False


# ---------- Teclas ----------

# Nombres que se aceptan para los modificadores (además de los de pynput)
MODIFICADORES = {"ctrl": Key.ctrl, "control": Key.ctrl, "alt": Key.alt, "altgr": Key.alt_gr,
                 "alt_gr": Key.alt_gr, "shift": Key.shift, "mayus": Key.shift,
                 "cmd": Key.cmd, "win": Key.cmd, "windows": Key.cmd}


def interpretar_teclas(texto):
    """'<ctrl>+<shift>+t' -> [Key.ctrl, Key.shift, KeyCode('T')]. Lanza ValueError si no vale.

    Se admiten modificadores (ctrl, alt, shift, win), teclas con nombre (esc, tab, enter,
    f5, left, page_down, media_play_pause...) y caracteres sueltos (a, 1, +, ...).
    """
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("no hay ninguna tecla")
    # "+" como tecla: "<ctrl>++" -> ["<ctrl>", "+"]
    partes = [p for p in texto.replace("++", "+<mas>").split("+") if p.strip()]
    teclas = []
    for parte in partes:
        nombre = parte.strip().strip("<>").lower()
        if nombre == "mas":
            teclas.append(KeyCode.from_char("+"))
        elif nombre in MODIFICADORES:
            teclas.append(MODIFICADORES[nombre])
        elif nombre in Key.__members__:
            teclas.append(Key[nombre])
        elif len(nombre) == 1:
            if nombre.isascii() and nombre.isalnum():
                teclas.append(KeyCode.from_vk(ord(nombre.upper())))  # igual en cualquier teclado
            else:
                teclas.append(KeyCode.from_char(nombre))
        else:
            raise ValueError(f"tecla desconocida «{parte.strip()}»")
    return teclas


NOMBRES_TECLAS = {
    "ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "altgr": "AltGr", "alt_gr": "AltGr",
    "shift": "Mayús", "mayus": "Mayús", "cmd": "Win", "win": "Win", "windows": "Win",
    "left": "←", "right": "→", "up": "↑", "down": "↓", "esc": "Esc", "tab": "Tab",
    "enter": "Intro", "space": "Espacio", "backspace": "Retroceso", "delete": "Supr",
    "insert": "Insert", "home": "Inicio", "end": "Fin", "page_up": "RePág", "page_down": "AvPág",
    "print_screen": "ImprPant", "mas": "+", "media_volume_up": "Volumen +",
    "media_volume_down": "Volumen −", "media_volume_mute": "Silencio",
    "media_play_pause": "Play/Pausa", "media_next": "Siguiente", "media_previous": "Anterior",
    "media_stop": "Stop",
}


def legible_teclas(texto):
    """'<ctrl>+<shift>+t' -> 'Ctrl + Mayús + T'"""
    texto = (texto or "").replace("++", "+<mas>")
    partes = []
    for parte in texto.split("+"):
        nombre = parte.strip().strip("<>")
        if not nombre:
            continue
        clave = nombre.lower()
        partes.append(NOMBRES_TECLAS.get(clave) or (clave.upper() if len(clave) <= 3 else nombre))
    return " + ".join(partes)


def _pulsar(*teclas):
    """Pulsa una combinación (las teclas en orden) y la suelta en orden inverso."""
    for t in teclas:
        teclado.press(t)
    for t in reversed(teclas):
        teclado.release(t)


def _teclas_fijas(texto, resultado):
    """Crea una acción que pulsa siempre la misma combinación."""
    teclas = interpretar_teclas(texto)

    def funcion(accion):
        _pulsar(*teclas)
        return resultado
    return funcion


def pulsar_atajo(accion):
    texto = accion.get("valor", "")
    _pulsar(*interpretar_teclas(texto))
    return f"Teclas {legible_teclas(texto)}"


def escribir_texto(accion):
    texto = accion.get("valor", "")
    teclado.type(texto)
    return f"Escrito: {texto[:30]}"


# ---------- Ventanas ----------

def _shell():
    return win32com.client.Dispatch("Shell.Application")


def minimizar_ventanas(accion):
    global _ventanas_minimizadas
    _shell().MinimizeAll()
    _ventanas_minimizadas = True
    return "Ventanas minimizadas"


def restaurar_ventanas(accion):
    global _ventanas_minimizadas
    if not _ventanas_minimizadas:
        return None  # no habíamos minimizado nada: no tocamos las ventanas
    _shell().UndoMinimizeALL()
    _ventanas_minimizadas = False
    return "Ventanas restauradas"


def minimizar_ventana_actual(accion):
    ventana = ctypes.windll.user32.GetForegroundWindow()
    ctypes.windll.user32.ShowWindow(ventana, 6)  # SW_MINIMIZE
    return "Ventana minimizada"


def maximizar_ventana_actual(accion):
    """Maximiza la ventana activa, o la devuelve a su tamaño si ya lo estaba."""
    user32 = ctypes.windll.user32
    ventana = user32.GetForegroundWindow()
    if user32.IsZoomed(ventana):
        user32.ShowWindow(ventana, 9)  # SW_RESTORE
        return "Ventana a tamaño normal"
    user32.ShowWindow(ventana, 3)  # SW_MAXIMIZE
    return "Ventana maximizada"


# ---------- Ratón ----------

def clic_izquierdo(accion):
    raton.click(Button.left)
    return "Clic"


def doble_clic(accion):
    raton.click(Button.left, 2)
    return "Doble clic"


def clic_derecho(accion):
    raton.click(Button.right)
    return "Clic derecho"


def scroll_arriba(accion):
    raton.scroll(0, int(accion.get("valor") or 3))
    return "Scroll arriba"


def scroll_abajo(accion):
    raton.scroll(0, -int(accion.get("valor") or 3))
    return "Scroll abajo"


# ---------- Pantalla ----------

def carpeta_capturas():
    """Imágenes\\control-gestos (respeta si Imágenes está en OneDrive u otro sitio)."""
    try:
        from win32com.shell import shell, shellcon
        imagenes = Path(shell.SHGetKnownFolderPath(shellcon.FOLDERID_Pictures))
    except Exception:
        imagenes = Path.home() / "Pictures"
    return imagenes / "control-gestos"


def captura_pantalla(accion):
    from PIL import ImageGrab  # solo se carga si se usa
    carpeta = carpeta_capturas()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / time.strftime("captura_%Y-%m-%d_%H-%M-%S.png")
    ImageGrab.grab(all_screens=True).save(ruta)  # la pantalla, nunca la cámara
    return f"Captura guardada en {ruta.name}"


def apagar_pantalla(accion):
    # Envía "apagar monitor" a todas las ventanas; se enciende al mover el ratón o pulsar una tecla
    ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)  # WM_SYSCOMMAND, SC_MONITORPOWER
    return "Pantalla apagada"


# ---------- Abrir cosas ----------

# Esquemas de enlace que Windows sabe abrir pero que no son «un programa o un juego» y se han
# usado para atacar (Follina con ms-msdt, búsquedas remotas con search-ms, documentos remotos
# con ms-word...). Un enlace así nunca se abre desde un gesto, aunque venga de un archivo importado.
ESQUEMAS_BLOQUEADOS = {"file", "javascript", "vbscript", "data", "about", "res", "mk", "its", "ms-its", "hcp",
                       "ms-msdt", "search-ms", "search", "ms-search", "ms-officecmd", "ms-word", "ms-excel",
                       "ms-powerpoint", "ms-access", "ms-visio", "ms-project", "ms-publisher", "ms-appinstaller",
                       "ms-cxh", "ms-cxh-full", "shell", "ldap", "mhtml", "jar", "smb"}


def esquema_bloqueado(destino):
    if "://" not in destino:
        return False
    return destino.split(":", 1)[0].strip().lower() in ESQUEMAS_BLOQUEADOS


def abrir_programa(accion):
    """Programa (.exe), acceso directo (.lnk) o enlace de juego (steam://, com.epicgames...)."""
    destino = accion.get("valor", "").strip().strip('"')
    if esquema_bloqueado(destino):
        return f"No se abren enlaces «{destino.split(':', 1)[0]}:» por seguridad"
    if "://" not in destino and not Path(destino).exists():
        return f"No encuentro «{destino}»"
    os.startfile(destino)
    return f"Abierto {accion.get('nombre') or Path(destino).stem or destino}"


def abrir_carpeta(accion):
    ruta = accion.get("valor", "").strip().strip('"')
    if not Path(ruta).is_dir():
        return f"No existe la carpeta {ruta}"
    os.startfile(ruta)
    return f"Abierta la carpeta {Path(ruta).name}"


def abrir_web(accion):
    url = accion.get("valor", "").strip()
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url   # «file:», «javascript:»... quedan como texto de una dirección web
    webbrowser.open(url)
    return f"Abierta {url}"


def ejecutar_comando(accion):
    """Ejecuta un comando de Windows (como en cmd), sin ventana y sin esperar a que termine."""
    comando = accion.get("valor", "")
    # shell=True a propósito: es la acción «Ejecutar un comando» (como escribirlo en cmd) y el
    # comando lo escribe el propio usuario. Si llega en un archivo importado, el gesto viene
    # apagado y hay que confirmar el comando antes de activarlo (pantallas/gestos.py).
    subprocess.Popen(comando, shell=True, creationflags=subprocess.CREATE_NO_WINDOW)  # noqa: S602
    return f"Ejecutado: {comando[:30]}"


# ---------- Sistema ----------

def bloquear_equipo(accion):
    ctypes.windll.user32.LockWorkStation()
    return "Equipo bloqueado"


def suspender_equipo(accion):
    ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
    return "Suspendiendo…"


def desactivar_reconocimiento(accion):
    if al_desactivar:
        al_desactivar()
    return "Reconocimiento desactivado"


def ninguna(accion):
    return None


# ---------- Acciones propias (varios pasos seguidos) ----------

# La aplicación pone aquí la lista config["acciones_propias"] (la misma, no una copia):
# [{"id", "nombre", "pasos": [{"tipo": ..., "valor": ...}, {"tipo": "esperar", "valor": "1"}]}]
acciones_propias = []
PAUSA_ENTRE_PASOS = 0.08  # segundos: da tiempo a Windows entre un paso y el siguiente


def buscar_propia(propia_id):
    return next((a for a in acciones_propias if a["id"] == propia_id), None)


def _pasos_de(accion):
    propia = buscar_propia(accion.get("valor")) if accion["tipo"] == "mi_accion" else None
    return [p for p in propia["pasos"] if p["tipo"] != "mi_accion"] if propia else []


def es_delicada(accion):
    """¿Hay que mantener el gesto más tiempo? Una acción propia lo es si algún paso lo es."""
    if accion["tipo"] == "mi_accion":
        return any(p["tipo"] in DELICADAS for p in _pasos_de(accion))
    return accion["tipo"] in DELICADAS


def necesita_revision(accion):
    """¿Abre o ejecuta cosas? (al importar, llega marcada para revisar)"""
    if accion["tipo"] == "mi_accion":
        return any(ACCIONES.get(p["tipo"], {}).get("revisar_al_importar") for p in _pasos_de(accion))
    return ACCIONES.get(accion["tipo"], {}).get("revisar_al_importar", False)


def esperar(accion):
    return None  # solo tiene sentido dentro de una acción propia (ver _ejecutar_pasos)


def _ejecutar_pasos(pasos):
    """Ejecuta los pasos en orden, en un hilo aparte (las esperas no congelan la ventana)."""
    import pythoncom
    pythoncom.CoInitialize()  # las acciones de ventanas usan COM, que lo necesita en cada hilo
    try:
        for paso in pasos:
            if paso["tipo"] == "esperar":
                time.sleep(_segundos(paso.get("valor")))
            else:
                ejecutar(paso)
                time.sleep(PAUSA_ENTRE_PASOS)
    finally:
        pythoncom.CoUninitialize()


def _segundos(valor, por_defecto=0.5):
    try:
        return min(30.0, max(0.0, float(str(valor).replace(",", "."))))
    except ValueError:
        return por_defecto


def ejecutar_mi_accion(accion):
    propia = buscar_propia(accion.get("valor"))
    if propia is None:
        return "Esa acción propia ya no existe"
    pasos = [dict(p) for p in _pasos_de(accion)]
    if not pasos:
        return f"«{propia['nombre']}» no tiene pasos"
    threading.Thread(target=_ejecutar_pasos, args=(pasos,), daemon=True).start()
    return f"{propia['nombre']} ({len(pasos)} paso{'s' if len(pasos) != 1 else ''})"


# ---------- Catálogo ----------

def _accion(nombre, funcion, grupo, descripcion="", delicada=False, parametro=None,
            revisar_al_importar=False):
    """
    delicada: exige mantener el gesto más tiempo (y no se puede usar con un movimiento).
    parametro: qué valor hay que pedir al usuario, o None. Diccionario con:
        tipo: "teclas", "texto", "programa", "carpeta", "web", "comando" o "numero"
        etiqueta: texto que se muestra junto al campo
    revisar_al_importar: al importar un gesto con esta acción, llega marcado para revisar.
    """
    return {"nombre": nombre, "funcion": funcion, "grupo": grupo, "descripcion": descripcion,
            "delicada": delicada, "parametro": parametro,
            "revisar_al_importar": revisar_al_importar}


def _teclas(nombre, teclas, grupo, resultado=None, **opciones):
    """Acción que pulsa siempre la misma combinación de teclas."""
    return _accion(nombre, _teclas_fijas(teclas, resultado or nombre), grupo,
                   descripcion=f"Pulsa {legible_teclas(teclas)}.", **opciones)


def _param(tipo, etiqueta):
    return {"tipo": tipo, "etiqueta": etiqueta}


# nombre interno -> datos de la acción (el orden es el de los desplegables)
ACCIONES = {
    "ninguna": _accion("Ninguna", ninguna, "General", "El gesto no hace nada (útil para probarlo)."),

    # Tus acciones: lo que tú quieras
    "pulsar_atajo": _accion("Pulsar una combinación de teclas", pulsar_atajo, "Personalizadas",
                            "Pulsa las teclas que elijas, p. ej. Ctrl+Shift+T o Win+E.",
                            parametro=_param("teclas", "Teclas"), revisar_al_importar=True),
    "escribir_texto": _accion("Escribir un texto", escribir_texto, "Personalizadas",
                              "Escribe el texto como si lo tecleases.",
                              parametro=_param("texto", "Texto"), revisar_al_importar=True),
    "abrir_programa": _accion("Abrir un programa o juego", abrir_programa, "Personalizadas",
                              "Un .exe, un acceso directo o un juego de Steam/Epic.",
                              parametro=_param("programa", "Programa o juego"), revisar_al_importar=True),
    "abrir_web": _accion("Abrir una web", abrir_web, "Personalizadas",
                         "Se abre en tu navegador predeterminado.",
                         parametro=_param("web", "Dirección web"), revisar_al_importar=True),
    "abrir_carpeta": _accion("Abrir una carpeta", abrir_carpeta, "Personalizadas",
                             "Se abre en el Explorador de archivos.",
                             parametro=_param("carpeta", "Carpeta"), revisar_al_importar=True),
    "ejecutar_comando": _accion("Ejecutar un comando", ejecutar_comando, "Personalizadas",
                                "Como escribirlo en cmd. Solo para usuarios avanzados.",
                                delicada=True, parametro=_param("comando", "Comando"),
                                revisar_al_importar=True),

    # Ventanas
    "minimizar_ventanas": _accion("Minimizar todas las ventanas", minimizar_ventanas, "Ventanas",
                                  "Deja ver el escritorio."),
    "restaurar_ventanas": _accion("Restaurar las ventanas", restaurar_ventanas, "Ventanas",
                                  "Solo si antes las minimizó un gesto."),
    "minimizar_ventana_actual": _accion("Minimizar la ventana actual", minimizar_ventana_actual, "Ventanas"),
    "maximizar_ventana_actual": _accion("Maximizar / restaurar la ventana actual",
                                        maximizar_ventana_actual, "Ventanas"),
    "cambiar_ventana": _teclas("Cambiar de ventana", "<alt>+<tab>", "Ventanas"),
    "vista_tareas": _teclas("Vista de tareas", "<cmd>+<tab>", "Ventanas"),
    "ajustar_izquierda": _teclas("Ajustar ventana a la izquierda", "<cmd>+<left>", "Ventanas"),
    "ajustar_derecha": _teclas("Ajustar ventana a la derecha", "<cmd>+<right>", "Ventanas"),
    "escritorio_siguiente": _teclas("Escritorio virtual siguiente", "<ctrl>+<cmd>+<right>", "Ventanas"),
    "escritorio_anterior": _teclas("Escritorio virtual anterior", "<ctrl>+<cmd>+<left>", "Ventanas"),
    "pantalla_completa": _teclas("Pantalla completa", "<f11>", "Ventanas"),
    "cerrar_ventana": _teclas("Cerrar la ventana actual", "<alt>+<f4>", "Ventanas",
                              "Ventana cerrada", delicada=True),

    # Sonido y música
    "subir_volumen": _teclas("Subir volumen", "<media_volume_up>", "Sonido y música", "Volumen +"),
    "bajar_volumen": _teclas("Bajar volumen", "<media_volume_down>", "Sonido y música", "Volumen −"),
    "silenciar": _teclas("Silenciar / quitar silencio", "<media_volume_mute>", "Sonido y música"),
    "reproducir_pausar": _teclas("Reproducir / pausar", "<media_play_pause>", "Sonido y música"),
    "siguiente_cancion": _teclas("Siguiente canción", "<media_next>", "Sonido y música"),
    "cancion_anterior": _teclas("Canción anterior", "<media_previous>", "Sonido y música"),
    "detener_musica": _teclas("Detener la reproducción", "<media_stop>", "Sonido y música"),

    # Navegador y documentos
    "pestana_siguiente": _teclas("Pestaña siguiente", "<ctrl>+<tab>", "Navegador y documentos"),
    "pestana_anterior": _teclas("Pestaña anterior", "<ctrl>+<shift>+<tab>", "Navegador y documentos"),
    "nueva_pestana": _teclas("Nueva pestaña", "<ctrl>+t", "Navegador y documentos"),
    "reabrir_pestana": _teclas("Reabrir la pestaña cerrada", "<ctrl>+<shift>+t", "Navegador y documentos"),
    "cerrar_pestana": _teclas("Cerrar la pestaña", "<ctrl>+w", "Navegador y documentos"),
    "pagina_atras": _teclas("Atrás", "<alt>+<left>", "Navegador y documentos"),
    "pagina_adelante": _teclas("Adelante", "<alt>+<right>", "Navegador y documentos"),
    "recargar": _teclas("Recargar la página", "<f5>", "Navegador y documentos"),
    "zoom_mas": _teclas("Ampliar (zoom +)", "<ctrl>+<mas>", "Navegador y documentos"),
    "zoom_menos": _teclas("Reducir (zoom −)", "<ctrl>+-", "Navegador y documentos"),
    "pagina_arriba": _teclas("Página arriba", "<page_up>", "Navegador y documentos"),
    "pagina_abajo": _teclas("Página abajo", "<page_down>", "Navegador y documentos"),
    "copiar": _teclas("Copiar", "<ctrl>+c", "Navegador y documentos"),
    "pegar": _teclas("Pegar", "<ctrl>+v", "Navegador y documentos"),
    "deshacer": _teclas("Deshacer", "<ctrl>+z", "Navegador y documentos"),
    "rehacer": _teclas("Rehacer", "<ctrl>+y", "Navegador y documentos"),
    "guardar": _teclas("Guardar", "<ctrl>+s", "Navegador y documentos"),

    # Ratón
    "clic_izquierdo": _accion("Clic", clic_izquierdo, "Ratón", "Clic izquierdo donde esté el puntero."),
    "doble_clic": _accion("Doble clic", doble_clic, "Ratón"),
    "clic_derecho": _accion("Clic derecho", clic_derecho, "Ratón"),
    "scroll_arriba": _accion("Scroll arriba", scroll_arriba, "Ratón",
                             parametro=_param("numero", "Líneas")),
    "scroll_abajo": _accion("Scroll abajo", scroll_abajo, "Ratón",
                            parametro=_param("numero", "Líneas")),

    # Pantalla
    "captura_pantalla": _accion("Captura de pantalla", captura_pantalla, "Pantalla",
                                "Se guarda en Imágenes\\control-gestos."),
    "recorte_pantalla": _teclas("Recortar parte de la pantalla", "<cmd>+<shift>+s", "Pantalla"),
    "apagar_pantalla": _accion("Apagar la pantalla", apagar_pantalla, "Pantalla",
                               "Se vuelve a encender al mover el ratón."),

    # Windows
    "abrir_explorador": _teclas("Abrir el Explorador de archivos", "<cmd>+e", "Windows"),
    "abrir_configuracion": _teclas("Abrir la Configuración", "<cmd>+i", "Windows"),
    "buscar": _teclas("Buscar en Windows", "<cmd>+s", "Windows"),
    "emojis": _teclas("Panel de emojis", "<cmd>+.", "Windows"),
    "administrador_tareas": _teclas("Administrador de tareas", "<ctrl>+<shift>+<esc>", "Windows"),
    "bloquear_equipo": _accion("Bloquear el equipo", bloquear_equipo, "Windows", delicada=True),
    "suspender_equipo": _accion("Suspender el equipo", suspender_equipo, "Windows", delicada=True),

    # control-gestos
    "desactivar_reconocimiento": _accion("Desactivar el reconocimiento", desactivar_reconocimiento,
                                         "control-gestos", "Apaga la cámara (vuelve con el atajo)."),

    # Especiales: no salen como tales en el selector
    "mi_accion": _accion("Acción propia", ejecutar_mi_accion, "Mis acciones",
                         "Una de tus acciones de varios pasos (página Acciones).",
                         parametro=_param("mi_accion", "Acción propia")),
    "esperar": _accion("Esperar", esperar, "Pasos", "Pausa entre dos pasos de una acción propia.",
                       parametro=_param("segundos", "Segundos")),
}
ESPECIALES = {"mi_accion", "esperar"}

GRUPOS = list(dict.fromkeys(a["grupo"] for t, a in ACCIONES.items() if t not in ESPECIALES))
DELICADAS = {tipo for tipo, a in ACCIONES.items() if a["delicada"]}


def nombre_accion(accion):
    if accion["tipo"] == "mi_accion":
        propia = buscar_propia(accion.get("valor"))
        return f"★ {propia['nombre']}" if propia else "★ (acción propia borrada)"
    if accion["tipo"] == "esperar":
        return f"Esperar {_segundos(accion.get('valor')):g} s"
    datos = ACCIONES.get(accion["tipo"])
    nombre = datos["nombre"] if datos else accion["tipo"]
    if accion.get("valor"):
        valor = accion["valor"]
        if datos and datos["parametro"] and datos["parametro"]["tipo"] == "teclas":
            valor = legible_teclas(valor)
        nombre += f": {accion.get('nombre') or valor}"
    return nombre


def detalle_para_revisar(accion):
    """Líneas con lo que hará de verdad la acción, para confirmarla antes de activar un gesto
    importado: siempre el valor real (no el «nombre» que trae el archivo, que podría disfrazar
    un comando) y, en una acción propia, cada paso."""
    pasos = _pasos_de(accion) if accion["tipo"] == "mi_accion" else [accion]
    lineas = []
    for paso in pasos:
        datos = ACCIONES.get(paso["tipo"])
        nombre = datos["nombre"] if datos else paso["tipo"]
        valor = str(paso.get("valor", "")).strip()
        lineas.append(f"{nombre}: {valor}" if valor else nombre)
    return lineas


def ejecutar(accion):
    """Ejecuta la acción. Devuelve el texto de resultado o None si no hizo nada."""
    datos = ACCIONES.get(accion["tipo"])
    if datos is None:
        return f"Acción desconocida: {accion['tipo']}"
    parametro = datos["parametro"]
    opcional = parametro and parametro["tipo"] in ("numero", "segundos")
    if parametro and not opcional and not str(accion.get("valor", "")).strip():
        return f"Falta configurar: {parametro['etiqueta']}"
    try:
        return datos["funcion"](accion)
    except Exception as error:  # una acción que falla no debe tumbar el programa
        return f"Error en «{datos['nombre']}»: {error}"
