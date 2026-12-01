"""Hoja de estilos de la interfaz: Liquid Glass (principal), oscuro o claro + color principal."""
from PySide6.QtGui import QColor

from interfaz.estilos_cristal import hoja_cristal

NOMBRES_TEMAS = {"cristal": "Liquid Glass", "cristal_oscuro": "Liquid Glass oscuro",
                 "oscuro": "Oscuro", "claro": "Claro"}
TEMAS_CLAROS = {"cristal", "claro"}  # barra de título clara y textos oscuros

TEMAS = {
    # Colores sólidos aproximados del cristal (para iconos y ventanas que no son transparentes)
    "cristal": {
        "fondo": "#f5f5f7", "panel": "#ffffff", "panel2": "#e8e8ed", "borde": "#d2d2d7",
        "texto": "#1d1d1f", "secundario": "#6e6e73", "camara": "#14161e", "apagado": "#d1d1d6",
    },
    "cristal_oscuro": {
        "fondo": "#1c1c1e", "panel": "#2c2c2e", "panel2": "#3a3a3c", "borde": "#48484a",
        "texto": "#ffffff", "secundario": "#c7c7cc", "camara": "#0d0f14", "apagado": "#5b616b",
    },
    "oscuro": {
        "fondo": "#14161b", "panel": "#1d2027", "panel2": "#252932", "borde": "#2e333d",
        "texto": "#e8eaed", "secundario": "#9aa0aa", "camara": "#0d0f12", "apagado": "#5b616b",
    },
    "claro": {
        "fondo": "#f3f4f6", "panel": "#ffffff", "panel2": "#eef0f3", "borde": "#dfe2e7",
        "texto": "#1f2328", "secundario": "#5f6873", "camara": "#e6e8ec", "apagado": "#c9ced6",
    },
}


def colores(tema):
    return TEMAS.get(tema, TEMAS["oscuro"])


def _rgba(color, alfa):
    q = QColor(color)
    return f"rgba({q.red()}, {q.green()}, {q.blue()}, {alfa})"


def hoja_de_estilos(tema, color):
    if tema in ("cristal", "cristal_oscuro"):
        return hoja_cristal(color, claro=tema == "cristal")
    c = colores(tema)
    return f"""
    QWidget {{
        background: {c['fondo']}; color: {c['texto']};
        font-family: "Segoe UI"; font-size: 10pt;
    }}

    #barra_lateral {{ background: {c['panel']}; border: 1px solid {c['borde']}; border-radius: 16px; }}
    #barra_lateral QLabel, #barra_lateral QListWidget {{ background: transparent; }}

    /* Menú lateral */
    #menu {{ background: {c['panel']}; border: none; border-right: 1px solid {c['borde']};
             padding: 8px; outline: none; }}
    #menu::item {{ padding: 10px 14px; border-radius: 8px; margin: 2px 0; }}
    #menu::item:hover {{ background: {c['panel2']}; }}
    #menu::item:selected {{ background: {c['panel2']}; color: {color}; font-weight: 600; }}
    #logo {{ background: {c['panel']}; font-size: 13pt; font-weight: 700; padding: 18px 16px 10px 22px; }}
    #boton_salir_menu {{ background: {c['panel']}; border: 1px solid {c['borde']}; border-radius: 8px;
                         margin: 0 10px 4px 10px; padding: 10px; text-align: left; }}
    #boton_salir_menu:hover {{ border-color: #e5534b; color: #e5534b; }}
    #pie_menu {{ background: {c['panel']}; color: {c['secundario']}; font-size: 9pt; padding: 12px 22px; }}

    /* Tarjetas */
    #tarjeta {{ background: {c['panel']}; border: 1px solid {c['borde']}; border-radius: 12px; }}
    #tarjeta QLabel {{ background: transparent; }}
    #titulo_tarjeta {{ color: {c['secundario']}; font-size: 9pt; font-weight: 600;
                      text-transform: uppercase; letter-spacing: 1px; }}
    #titulo_pagina {{ font-size: 18pt; font-weight: 700; }}
    #secundario {{ color: {c['secundario']}; }}
    #gesto_grande {{ font-size: 20pt; font-weight: 700; }}
    #estado_texto {{ font-size: 14pt; font-weight: 700; }}

    #camara {{ background: {c['camara']}; border-radius: 12px; color: {c['secundario']};
               font-size: 12pt; }}

    /* Botones */
    QPushButton {{ background: {c['panel2']}; border: 1px solid {c['borde']};
                   border-radius: 8px; padding: 8px 16px; }}
    QPushButton:hover {{ border-color: {color}; }}
    #boton_principal {{ background: {color}; color: #0b0d10; border: none;
                        font-size: 11pt; font-weight: 700; padding: 12px; }}
    #boton_principal {{ min-height: 22px; }}
    #boton_principal:hover {{ background: {color}; border: 2px solid {c['texto']}; }}
    #boton_principal[activo="true"] {{ background: {c['panel2']}; color: {c['texto']};
                                       border: 1px solid {c['borde']}; }}

    /* Barra de confianza */
    QProgressBar {{ background: {c['panel2']}; border: none; border-radius: 4px;
                    height: 8px; text-align: center; color: transparent; }}
    QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}

    /* Historial */
    QListWidget#historial {{ background: {c['panel']}; border: none; outline: none; }}
    QListWidget#historial::item {{ padding: 6px 4px; border-bottom: 1px solid {c['borde']}; }}

    /* Campos */
    QLineEdit, QComboBox {{ background: {c['panel2']}; border: 1px solid {c['borde']};
                            border-radius: 8px; padding: 6px 10px; min-height: 20px; }}
    QLineEdit:focus, QComboBox:focus {{ border-color: {color}; }}
    QSpinBox {{ background: {c['panel2']}; border: 1px solid {c['borde']}; border-radius: 8px;
                padding: 6px 10px; }}
    #vista_previa_valor {{ color: {color}; font-weight: 600; }}
    QListWidget#lista_programas {{ background: {c['panel']}; border: 1px solid {c['borde']};
                                   border-radius: 10px; padding: 4px; }}
    QDialog, QMessageBox {{ background: {c['fondo']}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['borde']};
                                   selection-background-color: {c['panel2']};
                                   selection-color: {color}; outline: none; }}
    QFormLayout QLabel, QFrame#tarjeta QLabel {{ background: transparent; }}
    QCheckBox {{ background: transparent; spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px;
                            border: 1px solid {c['borde']}; background: {c['panel2']}; }}
    QCheckBox::indicator:checked {{ background: {color}; border-color: {color}; }}

    QSlider {{ background: transparent; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['panel2']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {color}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {c['texto']}; width: 14px; height: 14px;
                                  margin: -5px 0; border-radius: 7px; }}

    /* Lista de gestos */
    QListWidget#lista_gestos {{ background: {c['panel']}; border: 1px solid {c['borde']};
                                border-radius: 12px; padding: 6px; outline: none; }}
    QListWidget#lista_gestos::item {{ border-radius: 8px; margin: 1px 0; }}
    QListWidget#lista_gestos::item:hover {{ background: {c['panel2']}; }}
    QListWidget#lista_gestos::item:selected {{ background: {c['panel2']};
                                               border-left: 3px solid {color}; }}
    QListWidget#lista_gestos QWidget {{ background: transparent; }}
    #nombre_fila {{ font-weight: 600; }}

    /* Asistente */
    #paso {{ color: {c['secundario']}; padding: 4px 10px; border-radius: 12px; }}
    #paso[actual="true"] {{ color: #0b0d10; background: {color}; font-weight: 700; }}
    #superpuesto {{ background: rgba(0, 0, 0, 150); color: white; font-size: 44pt;
                    font-weight: 700; border-radius: 16px; padding: 10px 28px; }}
    #puntos_muestras {{ color: {color}; font-size: 18pt; letter-spacing: 4px; }}
    #boton_peligro:hover {{ border-color: #e5534b; color: #e5534b; }}

    /* Apariencia y ajustes */
    QScrollArea, #contenido_scroll {{ background: {c['fondo']}; border: none; }}
    QRadioButton {{ background: transparent; spacing: 8px; }}
    QRadioButton::indicator {{ width: 16px; height: 16px; border-radius: 8px;
                               border: 1px solid {c['borde']}; background: {c['panel2']}; }}
    QRadioButton::indicator:checked {{ background: {color}; border: 4px solid {c['panel2']}; }}
    #muestra_color {{ border-radius: 15px; padding: 0; }}

    /* Ventanas flotantes */
    #aviso_flotante {{ background: {c['panel']}; border: 1px solid {c['borde']};
                       border-left: 4px solid {color}; border-radius: 10px; }}
    #aviso_flotante QLabel {{ background: transparent; }}
    #aviso_flotante_texto {{ font-size: 12pt; font-weight: 700; }}
    #aviso_flotante_detalle {{ color: {c['secundario']}; }}
    #vista_flotante {{ background: #000; border: 2px solid {color}; border-radius: 10px; }}
    #aviso {{ background: {c['panel2']}; border-radius: 8px; padding: 8px 10px;
              color: #f0b35a; }}

    QScrollBar:vertical {{ background: transparent; width: 8px; }}
    QScrollBar::handle:vertical {{ background: {c['borde']}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
    """
