"""Tema Liquid Glass, inspirado en el cristal de iOS: paneles de cristal esmerilado con brillo
en los bordes, formas de píldora y mucho aire. Variante clara (la principal) y oscura.

Va encima del cristal desenfocado de Windows 11 (ver cristal.py); si no lo hay, el fondo
es un degradado suave.
"""
from PySide6.QtGui import QColor


def _rgba(color, alfa):
    q = QColor(color)
    return f"rgba({q.red()}, {q.green()}, {q.blue()}, {alfa})"


PALETAS = {
    "claro": {
        "texto": "#1d1d1f", "secundario": "rgba(60, 60, 67, 0.62)", "tenue": "rgba(60, 60, 67, 0.38)",
        # Velo sobre el cristal de Windows (el acrílico claro sale grisáceo sin él)
        "velo1": "rgba(255, 255, 255, 0.62)", "velo2": "rgba(246, 248, 253, 0.50)", "velo3": "rgba(236, 240, 250, 0.58)",
        "sin1": "#f7f8fc", "sin2": "#eef1f8", "sin3": "#e4e9f4",
        # Paneles de cristal
        "panel1": "rgba(255, 255, 255, 0.82)", "panel2": "rgba(255, 255, 255, 0.58)",
        "brillo": "rgba(255, 255, 255, 1.0)", "lado": "rgba(255, 255, 255, 0.75)", "sombra": "rgba(0, 0, 0, 0.07)",
        "boton1": "rgba(255, 255, 255, 0.95)", "boton2": "rgba(255, 255, 255, 0.70)", "boton_hover": "#ffffff",
        "relleno": "rgba(118, 118, 128, 0.12)", "relleno_foco": "rgba(118, 118, 128, 0.18)",
        "linea": "rgba(60, 60, 67, 0.12)", "hover": "rgba(0, 0, 0, 0.04)",
        "seleccion": "rgba(255, 255, 255, 0.92)", "carril": "rgba(120, 120, 128, 0.20)",
        "camara": "rgba(20, 22, 30, 0.82)", "texto_camara": "rgba(255, 255, 255, 0.6)",
        "solido": "#f5f5f7", "solido2": "#e8e8ed", "borde_solido": "#d2d2d7",
        "barra": "rgba(0, 0, 0, 0.22)", "aviso_fondo": "rgba(255, 149, 0, 0.12)",
        "aviso_borde": "rgba(255, 149, 0, 0.35)", "aviso_texto": "#9a5b00",
        "flotante1": "rgba(255, 255, 255, 0.96)", "flotante2": "rgba(246, 247, 251, 0.96)",
    },
    "oscuro": {
        "texto": "#ffffff", "secundario": "rgba(235, 235, 245, 0.62)", "tenue": "rgba(235, 235, 245, 0.38)",
        "velo1": "rgba(28, 30, 40, 0.55)", "velo2": "rgba(16, 18, 26, 0.55)", "velo3": "rgba(10, 12, 20, 0.66)",
        "sin1": "#20232f", "sin2": "#151826", "sin3": "#0d0f18",
        "panel1": "rgba(255, 255, 255, 0.13)", "panel2": "rgba(255, 255, 255, 0.05)",
        "brillo": "rgba(255, 255, 255, 0.34)", "lado": "rgba(255, 255, 255, 0.12)", "sombra": "rgba(0, 0, 0, 0.25)",
        "boton1": "rgba(255, 255, 255, 0.17)", "boton2": "rgba(255, 255, 255, 0.07)", "boton_hover": "rgba(255, 255, 255, 0.22)",
        "relleno": "rgba(118, 118, 128, 0.24)", "relleno_foco": "rgba(118, 118, 128, 0.32)",
        "linea": "rgba(255, 255, 255, 0.09)", "hover": "rgba(255, 255, 255, 0.06)",
        "seleccion": "rgba(255, 255, 255, 0.14)", "carril": "rgba(120, 120, 128, 0.32)",
        "camara": "rgba(0, 0, 0, 0.40)", "texto_camara": "rgba(255, 255, 255, 0.55)",
        "solido": "#1c1c1e", "solido2": "#2c2c2e", "borde_solido": "#3a3a3c",
        "barra": "rgba(255, 255, 255, 0.22)", "aviso_fondo": "rgba(255, 159, 10, 0.14)",
        "aviso_borde": "rgba(255, 159, 10, 0.35)", "aviso_texto": "#ffd08a",
        "flotante1": "rgba(44, 44, 46, 0.94)", "flotante2": "rgba(28, 28, 30, 0.94)",
    },
}


def hoja_cristal(color, claro=True):
    p = PALETAS["claro" if claro else "oscuro"]
    acento = QColor(color)
    acento_claro = acento.lighter(118).name()
    texto_boton = "#ffffff" if acento.lightness() < 170 else "#0b0d12"
    return f"""
    QWidget {{ background: transparent; color: {p['texto']};
               font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 10pt; }}
    #raiz {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {p['velo1']}, stop:0.55 {p['velo2']}, stop:1 {p['velo3']}); }}
    #raiz[sin_cristal="true"] {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {p['sin1']}, stop:0.5 {p['sin2']}, stop:1 {p['sin3']}); }}

    /* Ventanas que Windows no hace transparentes: fondo sólido */
    QDialog, QMessageBox, QMenu, QToolTip, QComboBox QAbstractItemView {{
        background: {p['solido']}; color: {p['texto']}; border: 1px solid {p['borde_solido']}; }}
    QMenu {{ padding: 6px; border-radius: 12px; }}
    QMenu::item {{ padding: 7px 18px; border-radius: 8px; }}
    QMenu::item:selected {{ background: {_rgba(color, 0.16)}; color: {p['texto']}; }}
    QToolTip {{ padding: 6px 9px; border-radius: 8px; }}

    /* Menú lateral */
    #logo {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 14pt; font-weight: 700;
             padding: 20px 14px 12px 18px; }}
    #menu {{ border: none; padding: 6px 10px; outline: none; }}
    #menu::item {{ padding: 10px 14px; border-radius: 19px; margin: 2px 0; color: {p['texto']}; }}
    #menu::item:hover {{ background: {p['hover']}; }}
    #menu::item:selected {{ background: {_rgba(color, 0.14)}; color: {color}; font-weight: 600;
        border: 1px solid {_rgba(color, 0.10)}; }}
    #pie_menu {{ color: {p['tenue']}; font-size: 9pt; padding: 12px 24px; }}
    #boton_salir_menu {{ margin: 0 8px 4px 8px; padding: 10px 14px; text-align: left; border-radius: 19px; }}
    #boton_salir_menu:hover {{ color: #ff3b30; }}

    /* Tarjetas de cristal: brillo blanco arriba y a los lados, un poco de sombra abajo */
    /* Las tarjetas y la barra lateral las pinta PanelCristal (reflejo, borde de luz, sombra) */
    #tarjeta, #barra_lateral {{ background: transparent; border: none; }}
    #titulo_tarjeta {{ color: {p['secundario']}; font-size: 9pt; font-weight: 600; }}
    #titulo_pagina {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 26pt; font-weight: 700; }}
    #secundario {{ color: {p['secundario']}; }}
    #gesto_grande {{ font-size: 21pt; font-weight: 700; }}
    #estado_texto {{ font-size: 15pt; font-weight: 700; }}
    #camara {{ background: {p['camara']}; border-radius: 24px; color: {p['texto_camara']}; font-size: 12pt; }}

    /* Botones: píldoras de cristal; el principal, de color */
    QPushButton {{ border-radius: 19px; padding: 9px 20px; font-weight: 500;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['boton1']}, stop:1 {p['boton2']});
        border: 1px solid {p['lado']}; border-top-color: {p['brillo']}; border-bottom-color: {p['sombra']}; }}
    QPushButton:hover {{ background: {p['boton_hover']}; }}
    QPushButton:pressed {{ background: {p['relleno_foco']}; }}
    QPushButton:disabled {{ color: {p['tenue']}; }}
    #boton_principal {{ color: {texto_boton}; font-size: 11pt; font-weight: 600; padding: 12px; border-radius: 23px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {acento_claro}, stop:0.5 {color}, stop:1 {acento.darker(108).name()});
        border: 1px solid {_rgba(color, 0.6)}; border-top-color: rgba(255,255,255,0.55); }}
    #boton_principal:hover {{ background: {acento_claro}; }}
    #boton_principal {{ min-height: 22px; }}
    #boton_principal:disabled {{ background: {p['relleno']}; color: {p['tenue']}; border-color: transparent; }}
    #boton_principal[activo="true"] {{ color: {p['texto']};
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['boton1']}, stop:1 {p['boton2']});
        border: 1px solid {p['lado']}; border-top-color: {p['brillo']}; }}
    #boton_peligro {{ color: #ff3b30; }}
    #boton_enlace {{ background: transparent; border: none; color: {color}; padding: 4px 6px; font-weight: 600; }}
    #boton_enlace:hover {{ text-decoration: underline; }}

    /* Campos: relleno gris suave, sin borde (como en iOS) */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {p['relleno']}; border: 1px solid transparent;
        border-radius: 18px; padding: 7px 14px; min-height: 20px; selection-background-color: {_rgba(color, 0.35)}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        background: {p['relleno_foco']}; border-color: {_rgba(color, 0.7)}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{ border-radius: 10px; padding: 4px; outline: none;
        selection-background-color: {_rgba(color, 0.16)}; selection-color: {p['texto']}; }}
    QCheckBox, QRadioButton {{ spacing: 9px; }}
    QCheckBox::indicator {{ width: 19px; height: 19px; border-radius: 10px;
        border: 1.5px solid {p['tenue']}; background: transparent; }}
    QCheckBox::indicator:checked {{ background: {color}; border-color: {color}; }}

    QSlider::groove:horizontal {{ height: 5px; background: {p['carril']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {color}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: #ffffff; width: 22px; height: 22px; margin: -9px 0;
        border-radius: 11px; border: 1px solid rgba(0,0,0,0.12); }}

    QProgressBar {{ background: {p['carril']}; border: none; border-radius: 4px; height: 8px; color: transparent; }}
    QProgressBar::chunk {{ border-radius: 4px; background: {color}; }}

    /* Listas */
    QListWidget#historial {{ border: none; outline: none; }}
    QListWidget#historial::item {{ padding: 7px 4px; border-bottom: 1px solid {p['linea']}; }}
    QListWidget#lista_gestos, QListWidget#lista_programas, QListWidget#lista_acciones,
    QListWidget#lista_pasos {{ border-radius: 24px; padding: 8px; outline: none;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['panel1']}, stop:1 {p['panel2']});
        border: 1px solid {p['lado']}; border-top-color: {p['brillo']}; border-bottom-color: {p['sombra']}; }}
    QListWidget#lista_gestos::item, QListWidget#lista_programas::item, QListWidget#lista_acciones::item,
    QListWidget#lista_pasos::item {{ border-radius: 14px; margin: 1px 0; padding: 3px; }}
    QListWidget#lista_gestos::item:hover, QListWidget#lista_programas::item:hover,
    QListWidget#lista_acciones::item:hover, QListWidget#lista_pasos::item:hover {{ background: {p['hover']}; }}
    QListWidget#lista_gestos::item:selected, QListWidget#lista_programas::item:selected,
    QListWidget#lista_acciones::item:selected, QListWidget#lista_pasos::item:selected {{
        background: {_rgba(color, 0.14)}; color: {p['texto']}; }}
    QListWidget QWidget {{ background: transparent; }}
    #nombre_fila {{ font-weight: 600; }}
    #aviso {{ background: {p['aviso_fondo']}; border: 1px solid {p['aviso_borde']}; border-radius: 14px;
              padding: 8px 12px; color: {p['aviso_texto']}; }}
    #vista_previa_valor {{ color: {color}; font-weight: 600; }}
    #accion_actual {{ font-weight: 600; font-size: 10.5pt; }}
    #grupo_selector {{ color: {p['secundario']}; font-size: 8.5pt; font-weight: 700; padding: 10px 6px 2px 6px; }}
    #chip {{ background: {_rgba(color, 0.14)}; color: {color}; border-radius: 10px; padding: 2px 8px;
             font-size: 8.5pt; font-weight: 600; }}
    #miniatura {{ background: {p['relleno']}; border-radius: 12px; }}
    #miniatura:hover {{ background: {_rgba('#ff3b30', 0.16)}; }}

    /* Asistente */
    #paso {{ color: {p['secundario']}; padding: 6px 14px; border-radius: 15px; }}
    #paso[actual="true"] {{ color: {texto_boton}; font-weight: 600; background: {color}; }}
    #superpuesto {{ background: rgba(0,0,0,0.35); color: white; font-size: 46pt; font-weight: 700;
                    border-radius: 28px; padding: 10px 32px; border: 1px solid rgba(255,255,255,0.45); }}
    #puntos_muestras {{ color: {color}; font-size: 18pt; letter-spacing: 4px; }}
    #muestra_color {{ border-radius: 15px; padding: 0; }}
    #indicador_mano {{ border-radius: 12px; padding: 4px 10px; font-weight: 600; }}

    QScrollArea, #contenido_scroll {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 6px 2px; }}
    QScrollBar::handle:vertical {{ background: {p['barra']}; border-radius: 3px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    /* Ventanas flotantes */
    #aviso_flotante {{ border-radius: 20px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['flotante1']}, stop:1 {p['flotante2']});
        border: 1px solid {p['lado']}; border-top-color: {p['brillo']}; border-bottom-color: {p['sombra']}; }}
    #aviso_flotante_texto {{ font-size: 12pt; font-weight: 700; }}
    #aviso_flotante_detalle {{ color: {p['secundario']}; }}
    #vista_flotante {{ background: #000; border: 2px solid {_rgba(color, 0.8)}; border-radius: 20px; }}
    """
