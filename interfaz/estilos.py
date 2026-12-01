"""Hoja de estilos de la interfaz: Liquid Glass (principal), oscuro o claro + color principal."""
from PySide6.QtGui import QColor

NOMBRES_TEMAS = {"cristal": "Liquid Glass", "oscuro": "Oscuro", "claro": "Claro"}

TEMAS = {
    # Colores sólidos aproximados del cristal (para iconos y ventanas que no son transparentes)
    "cristal": {
        "fondo": "#1a1d27", "panel": "#232735", "panel2": "#2c3142", "borde": "#3a4054",
        "texto": "#ffffff", "secundario": "#c3c8d4", "camara": "#0d0f14",
    },
    "oscuro": {
        "fondo": "#14161b", "panel": "#1d2027", "panel2": "#252932", "borde": "#2e333d",
        "texto": "#e8eaed", "secundario": "#9aa0aa", "camara": "#0d0f12",
    },
    "claro": {
        "fondo": "#f3f4f6", "panel": "#ffffff", "panel2": "#eef0f3", "borde": "#dfe2e7",
        "texto": "#1f2328", "secundario": "#5f6873", "camara": "#e6e8ec",
    },
}


def colores(tema):
    return TEMAS.get(tema, TEMAS["oscuro"])


def _rgba(color, alfa):
    q = QColor(color)
    return f"rgba({q.red()}, {q.green()}, {q.blue()}, {alfa})"


def hoja_cristal(color):
    """Liquid Glass: paneles translúcidos con un brillo en el borde de arriba, sobre el
    cristal desenfocado de Windows (o un degradado si no hay cristal)."""
    claro = QColor(color).lighter(135).name()
    c = colores("cristal")
    return f"""
    QWidget {{ background: transparent; color: #ffffff; font-family: "Segoe UI Variable Text", "Segoe UI";
               font-size: 10pt; }}
    #raiz {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {_rgba(color, 0.16)}, stop:0.45 rgba(14, 16, 26, 0.50), stop:1 rgba(10, 12, 20, 0.62)); }}
    #raiz[sin_cristal="true"] {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {QColor(color).darker(420).name()}, stop:0.5 #151826, stop:1 #0d0f18); }}

    /* Ventanas que Windows no hace transparentes: fondo sólido */
    QDialog, QMessageBox, QMenu, QToolTip, QComboBox QAbstractItemView {{
        background: {c['fondo']}; color: #ffffff; border: 1px solid {c['borde']}; }}
    QMenu {{ padding: 6px; border-radius: 10px; }}
    QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['panel2']}; }}
    QToolTip {{ padding: 6px 8px; border-radius: 6px; }}

    /* Menú lateral */
    #logo {{ font-size: 13pt; font-weight: 700; padding: 20px 16px 12px 24px; }}
    #menu {{ border: none; padding: 8px 10px; outline: none; }}
    #menu::item {{ padding: 11px 14px; border-radius: 12px; margin: 3px 0; color: rgba(255,255,255,0.80); }}
    #menu::item:hover {{ background: rgba(255,255,255,0.07); }}
    #menu::item:selected {{ color: #ffffff; font-weight: 600;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.20), stop:1 rgba(255,255,255,0.08));
        border: 1px solid rgba(255,255,255,0.16); border-top-color: rgba(255,255,255,0.34); }}
    #pie_menu {{ color: rgba(255,255,255,0.45); font-size: 9pt; padding: 12px 24px; }}
    #boton_salir_menu {{ margin: 0 12px 4px 12px; padding: 10px; text-align: left; border-radius: 12px; }}
    #boton_salir_menu:hover {{ border-color: #ff6b6b; color: #ff8a8a; }}

    /* Tarjetas de cristal */
    #tarjeta {{ border-radius: 20px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.12), stop:1 rgba(255,255,255,0.05));
        border: 1px solid rgba(255,255,255,0.12); border-top-color: rgba(255,255,255,0.30); }}
    #titulo_tarjeta {{ color: rgba(255,255,255,0.60); font-size: 9pt; font-weight: 600; letter-spacing: 1px; }}
    #titulo_pagina {{ font-size: 20pt; font-weight: 700; }}
    #secundario {{ color: rgba(255,255,255,0.66); }}
    #gesto_grande {{ font-size: 20pt; font-weight: 700; }}
    #estado_texto {{ font-size: 14pt; font-weight: 700; }}
    #camara {{ background: rgba(0,0,0,0.38); border-radius: 20px; color: rgba(255,255,255,0.55);
               font-size: 12pt; border: 1px solid rgba(255,255,255,0.10); }}

    /* Botones */
    QPushButton {{ border-radius: 14px; padding: 9px 18px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.16), stop:1 rgba(255,255,255,0.07));
        border: 1px solid rgba(255,255,255,0.16); border-top-color: rgba(255,255,255,0.32); }}
    QPushButton:hover {{ background: rgba(255,255,255,0.20); border-color: {_rgba(color, 0.8)}; }}
    QPushButton:pressed {{ background: rgba(255,255,255,0.10); }}
    QPushButton:disabled {{ color: rgba(255,255,255,0.35); }}
    #boton_principal {{ color: #0b0d12; font-size: 11pt; font-weight: 700; padding: 12px; border-radius: 16px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {claro}, stop:1 {color});
        border: 1px solid rgba(255,255,255,0.45); }}
    #boton_principal:hover {{ background: {claro}; }}
    #boton_principal[activo="true"] {{ color: #ffffff;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.18), stop:1 rgba(255,255,255,0.08));
        border: 1px solid rgba(255,255,255,0.20); }}
    #boton_peligro:hover {{ border-color: #ff6b6b; color: #ff8a8a; }}

    /* Campos */
    QLineEdit, QComboBox, QSpinBox {{ background: rgba(0,0,0,0.28); border: 1px solid rgba(255,255,255,0.14);
        border-radius: 12px; padding: 7px 12px; min-height: 20px; selection-background-color: {_rgba(color, 0.5)}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {_rgba(color, 0.9)}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{ border-radius: 8px; padding: 4px; outline: none;
        selection-background-color: {c['panel2']}; selection-color: {claro}; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 6px;
        border: 1px solid rgba(255,255,255,0.30); background: rgba(0,0,0,0.25); }}
    QCheckBox::indicator:checked {{ background: {color}; border-color: {claro}; }}

    QSlider::groove:horizontal {{ height: 6px; background: rgba(255,255,255,0.12); border-radius: 3px; }}
    QSlider::sub-page:horizontal {{ border-radius: 3px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {color}, stop:1 {claro}); }}
    QSlider::handle:horizontal {{ background: #ffffff; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px;
        border: 1px solid rgba(0,0,0,0.25); }}

    QProgressBar {{ background: rgba(255,255,255,0.10); border: none; border-radius: 5px; height: 10px;
                    color: transparent; }}
    QProgressBar::chunk {{ border-radius: 5px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {color}, stop:1 {claro}); }}

    /* Listas */
    QListWidget#historial {{ border: none; outline: none; }}
    QListWidget#historial::item {{ padding: 7px 4px; border-bottom: 1px solid rgba(255,255,255,0.08); }}
    QListWidget#lista_gestos, QListWidget#lista_programas {{ border-radius: 20px; padding: 8px; outline: none;
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.12);
        border-top-color: rgba(255,255,255,0.28); }}
    QListWidget#lista_gestos::item, QListWidget#lista_programas::item {{ border-radius: 12px; margin: 2px 0; padding: 2px; }}
    QListWidget#lista_gestos::item:hover, QListWidget#lista_programas::item:hover {{ background: rgba(255,255,255,0.07); }}
    QListWidget#lista_gestos::item:selected, QListWidget#lista_programas::item:selected {{
        background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.18); color: #ffffff; }}
    #nombre_fila {{ font-weight: 600; }}
    #aviso {{ background: rgba(255, 179, 64, 0.14); border: 1px solid rgba(255, 179, 64, 0.35);
              border-radius: 12px; padding: 8px 12px; color: #ffd08a; }}
    #vista_previa_valor {{ color: {claro}; font-weight: 600; }}
    #tarjeta_activos {{ color: rgba(255,255,255,0.85); }}

    /* Asistente */
    #paso {{ color: rgba(255,255,255,0.55); padding: 5px 12px; border-radius: 13px; }}
    #paso[actual="true"] {{ color: #0b0d12; font-weight: 700;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {claro}, stop:1 {color}); }}
    #superpuesto {{ background: rgba(0,0,0,0.45); color: white; font-size: 44pt; font-weight: 700;
                    border-radius: 24px; padding: 10px 30px; border: 1px solid rgba(255,255,255,0.25); }}
    #puntos_muestras {{ color: {color}; font-size: 18pt; letter-spacing: 4px; }}
    #muestra_color {{ border-radius: 15px; padding: 0; }}

    QScrollArea, #contenido_scroll {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px; }}
    QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.22); border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    /* Ventanas flotantes */
    #aviso_flotante {{ border-radius: 16px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(44,48,64,0.92), stop:1 rgba(24,27,38,0.92));
        border: 1px solid rgba(255,255,255,0.16); border-top-color: rgba(255,255,255,0.40);
        border-left: 4px solid {color}; }}
    #aviso_flotante_texto {{ font-size: 12pt; font-weight: 700; }}
    #aviso_flotante_detalle {{ color: rgba(255,255,255,0.65); }}
    #vista_flotante {{ background: #000; border: 2px solid {_rgba(color, 0.8)}; border-radius: 16px; }}
    """


def hoja_de_estilos(tema, color):
    if tema == "cristal":
        return hoja_cristal(color)
    c = colores(tema)
    return f"""
    QWidget {{
        background: {c['fondo']}; color: {c['texto']};
        font-family: "Segoe UI"; font-size: 10pt;
    }}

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
