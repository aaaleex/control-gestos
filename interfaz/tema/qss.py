"""Hoja de estilos de Qt generada a partir de los tokens y del estado del tema.

Los paneles, la barra lateral, los interruptores, los selectores segmentados y la cápsula
activa se pintan a mano (componentes/); aquí va el resto: textos, campos, listas, menús...
"""
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


def hoja():
    c = TEMA.c
    a = TEMA.acento
    at = TEMA.acento_texto   # el color principal cuando es TEXTO: siempre con contraste AA
    claro = TEMA.modo == "claro"
    acento_claro = tokens.aclarar(a, 0.18)
    sobre_acento = tokens.texto_sobre(a)
    t = tokens.TAMANO
    rc = tokens.RADIO["control"]          # radio de botones y campos (según la dirección)
    sobria = TEMA.solida
    tamano_titulo, peso_titulo = TEMA.datos_direccion["titulo"]
    foco = tokens.FOCO["grosor"]
    sb = tokens.SCROLL
    # Botones: cristal (o sólidos en las direcciones sobrias y con transparencia reducida)
    if sobria:
        boton = f"background: {c['solido2']}; border: 1px solid {c['borde_solido']};"
        boton_hover = f"background: {c['seleccion'] if 'seleccion' in c else c['solido2']}; border-color: {c['tenue']};"
    else:
        arriba = "rgba(255,255,255,0.95)" if claro else "rgba(255,255,255,0.16)"
        abajo = "rgba(255,255,255,0.70)" if claro else "rgba(255,255,255,0.07)"
        luz = "rgba(255,255,255,1)" if claro else "rgba(255,255,255,0.30)"
        lado = "rgba(255,255,255,0.75)" if claro else "rgba(255,255,255,0.10)"
        boton = (f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {arriba}, stop:1 {abajo});"
                 f"border: 1px solid {lado}; border-top-color: {luz};"
                 f"border-bottom-color: {'rgba(0,0,0,0.07)' if claro else 'rgba(0,0,0,0.3)'};")
        boton_hover = f"background: {'#ffffff' if claro else 'rgba(255,255,255,0.22)'};"
    return f"""
    QWidget {{ background: transparent; color: {c['texto']};
               font-family: "{tokens.FUENTE_TEXTO}", "{tokens.FUENTE_RESPALDO}"; font-size: {t['texto']}pt; }}

    /* Ventanas que Windows no hace transparentes: fondo sólido */
    QDialog, QMessageBox, QToolTip, QComboBox QAbstractItemView, QColorDialog {{
        background: {c['solido']}; color: {c['texto']}; }}
    QToolTip {{ border: 1px solid {c['borde_solido']}; border-radius: 8px; padding: 6px 9px; }}
    QMenu {{ background: {c['solido']}; border: 1px solid {c['borde_solido']}; border-radius: 12px; padding: 6px; }}
    QMenu::item {{ padding: 7px 18px; border-radius: 8px; }}
    QMenu::item:selected {{ background: {tokens.rgba(a, 0.16)}; }}
    QMenu::separator {{ height: 1px; background: {c['separador']}; margin: 5px 8px; }}

    /* Foco con teclado: borde del color principal (accesibilidad). Los botones e
       interruptores pintados a mano dibujan su propio anillo (solo al llegar con Tab) */
    QPushButton:focus, QLineEdit:focus {{ outline: none; }}
    QPushButton#miniatura:focus, QPushButton#tarjeta_opcion:focus {{ border: {foco}px solid {a}; }}
    QCheckBox:focus {{ outline: none; }}
    QCheckBox::indicator:focus {{ border: {foco}px solid {a}; }}
    QSlider:focus {{ outline: none; }}
    QSlider::handle:horizontal:focus {{ border: {foco}px solid {a}; }}

    /* Textos */
    #titulo_pagina {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}";
                      font-size: {tamano_titulo}pt; font-weight: {peso_titulo}; }}
    #subtitulo_pagina, #secundario {{ color: {c['secundario']}; }}
    #tenue {{ color: {c['tenue']}; font-size: {t['pequeno']}pt; }}
    #titulo_tarjeta {{ color: {c['texto'] if sobria else c['secundario']};
                       font-size: {t['texto'] if sobria else t['pequeno']}pt; font-weight: 600; }}
    #titulo_seccion {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}";
                       font-size: {t['titulo']}pt; font-weight: 650; }}
    #gesto_grande {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}";
                     font-size: {t['grande']}pt; font-weight: 700; }}
    #numero_enorme {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}";
                      font-size: {t['enorme']}pt; font-weight: 700; color: {a}; }}
    #estado_texto {{ font-size: {t['titulo']}pt; font-weight: 700; }}
    #nombre_fila, #accion_actual {{ font-weight: 600; }}
    #enlace {{ color: {at}; font-weight: 600; }}
    #chip {{ background: {tokens.rgba(a, 0.14)}; color: {tokens.legible(a, TEMA.modo, 5.5)}; border-radius: 10px; padding: 2px 9px;
             font-size: {t['pie']}pt; font-weight: 600; }}
    #aviso {{ background: {c['aviso_fondo']}; color: {c['aviso']}; border-radius: 12px; padding: 8px 12px; }}
    #vista_previa_valor {{ color: {at}; font-weight: 600; }}
    #grupo_selector {{ color: {c['secundario']}; font-size: {t['pie']}pt; font-weight: 700; padding: 10px 6px 2px 6px; }}
    #logo {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}"; font-size: {t['medio']}pt;
             font-weight: 700; }}

    /* Botones (el resorte al pulsar lo hace componentes/controles.Boton) */
    QPushButton {{ {boton} border-radius: {rc if sobria else 18}px; padding: {'6px 14px' if sobria else '8px 18px'};
                   font-weight: 500; min-height: 20px; }}
    QPushButton:hover {{ {boton_hover} }}
    QPushButton:disabled {{ color: {c['tenue']}; }}
    QPushButton#boton_principal {{ color: {sobre_acento}; font-size: {t['medio']}pt; font-weight: 600;
        padding: {'8px 18px' if sobria else '10px 22px'}; border-radius: {rc if sobria else 22}px; min-height: 24px;
        background: {a if sobria else f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {acento_claro}, stop:0.55 {a}, stop:1 {tokens.oscurecer(a, 0.06)})"};
        border: 1px solid {tokens.oscurecer(a, 0.12) if sobria else tokens.rgba(a, 0.55)};
        {'' if sobria else 'border-top-color: rgba(255,255,255,0.55);'} }}
    QPushButton#boton_principal:hover {{ background: {acento_claro}; }}
    QPushButton#boton_principal:disabled {{ background: {c['relleno']}; color: {c['tenue']}; border-color: transparent; }}
    QPushButton#boton_peligro {{ color: {c['error']}; }}
    QPushButton#boton_borde_peligro {{ background: {c['peligro_fondo']}; color: {c['peligro']};
        border: 1px solid {c['peligro_borde']}; border-radius: {rc if sobria else 18}px; padding: {'6px 14px' if sobria else '8px 18px'}; }}
    QPushButton#boton_borde_peligro:hover {{ background: {tokens.rgba(c['peligro'], 0.12)}; border-color: {c['peligro']}; }}
    QPushButton#boton_borde_peligro:disabled {{ background: transparent; color: {c['tenue']}; border-color: {c['separador']}; }}
    QPushButton#boton_plano {{ background: transparent; border: none; color: {at}; font-weight: 600; padding: 6px 10px;
                               border-radius: {rc if sobria else 18}px; }}
    QPushButton#boton_plano:disabled {{ color: {c['tenue']}; }}
    QPushButton#boton_plano:hover {{ background: {tokens.rgba(a, 0.10)}; }}
    QPushButton#chip_estado {{ background: transparent; border: none; color: {c['secundario']}; font-weight: 500;
        padding: 4px 10px; border-radius: 14px; }}
    QPushButton#chip_estado:hover {{ background: {tokens.rgba(c['texto'], 0.07)}; color: {c['texto']}; }}
    QPushButton#chip_vivo {{ background: {c['en_vivo_fondo']}; border: none; color: {c['texto']}; font-weight: 600;
        padding: 4px 12px; border-radius: 14px; }}
    QPushButton#chip_vivo:hover {{ background: {tokens.rgba(c['en_vivo'], 0.2)}; }}
    #insignia_contador {{ background: {tokens.rgba(a, tokens.TINTE_INSIGNIA)}; color: {at}; border-radius: 8px; padding: 0 6px;
        font-size: {t['pie']}pt; font-weight: 700; }}
    QFrame#tarjeta_ayuda {{ background: {c['relleno']}; border: 1px solid {c['separador']};
        border-radius: {tokens.RADIO['pequeno']}px; }}
    QFrame#fila_activo {{ border: none; border-bottom: 1px solid {c['separador']}; }}
    QFrame#fila_activo_ultima {{ border: none; }}
    #valor_optimo {{ color: {c['exito']}; font-weight: 600; }}
    #titulo_vacio {{ font-family: "{tokens.FUENTE_TITULOS}", "{tokens.FUENTE_RESPALDO}"; font-size: {t['subtitulo']}pt;
        font-weight: 650; }}
    QPushButton#boton_icono {{ background: transparent; border: none; padding: 6px; border-radius: 14px; min-height: 0; }}
    QPushButton#boton_icono:hover {{ background: {c['hover']}; }}
    QPushButton#miniatura {{ background: {c['relleno']}; border: none; border-radius: 12px; padding: 0; }}
    QPushButton#miniatura:hover {{ background: {tokens.rgba('#ff3b30', 0.16)}; }}

    /* Campos: relleno gris suave, sin borde (como en iOS) */
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {c['relleno']};
        border: 1px solid {c['borde_solido'] if sobria else 'transparent'};
        border-radius: {rc if sobria else 16}px; padding: {'6px 10px' if sobria else '7px 14px'}; min-height: 20px;
        selection-background-color: {tokens.rgba(a, 0.35)}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        background: {c['relleno_foco']}; border: {foco}px solid {a};
        padding: {'5px 9px' if sobria else '6px 13px'}; }}
    QLineEdit#buscador {{ border-radius: {rc if sobria else 18}px; padding-left: 8px; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox QAbstractItemView {{ border: 1px solid {c['borde_solido']}; border-radius: 10px; padding: 4px;
        outline: none; selection-background-color: {tokens.rgba(a, 0.16)}; selection-color: {c['texto']}; }}
    QCheckBox {{ spacing: 9px; }}
    QCheckBox::indicator {{ width: 19px; height: 19px; border-radius: 10px; border: 1.5px solid {c['tenue']}; }}
    QCheckBox::indicator:checked {{ background: {a}; border-color: {a}; }}

    QSlider {{ min-height: 24px; }}
    QSlider::groove:horizontal {{ height: 5px; background: {c['carril']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: #ffffff; width: 22px; height: 22px; margin: -9px 0;
        border-radius: 11px; border: 1px solid rgba(0,0,0,0.14); }}
    QProgressBar {{ background: {c['carril']}; border: none; border-radius: 4px; max-height: 8px; color: transparent; }}
    QProgressBar::chunk {{ border-radius: 4px; background: {a}; }}

    /* Listas */
    QListWidget {{ border: none; outline: none; }}
    QListWidget::item {{ border-radius: {tokens.RADIO["pequeno"] if sobria else 12}px; padding: 3px; margin: 1px 0; }}
    QListWidget::item:hover {{ background: {c['hover']}; }}
    QListWidget::item:selected {{ background: {tokens.rgba(a, 0.14)}; color: {c['texto']}; }}
    QListWidget#historial::item {{ padding: 7px 4px; border-radius: 0; border-bottom: 1px solid {c['separador']}; }}
    QListWidget#historial::item:selected, QListWidget#historial::item:hover {{ background: transparent; }}

    QScrollArea {{ border: none; }}
    QScrollBar:vertical {{ background: transparent; width: {sb['ancho']}px; margin: {sb['margen']}px 0; }}
    QScrollBar::handle:vertical {{ background: {sb['asa']}; border-radius: {sb['radio']}px; min-height: {sb['minimo']}px; }}
    QScrollBar::handle:vertical:hover {{ background: {sb['asa_encima']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar:horizontal {{ background: transparent; height: {sb['ancho']}px; margin: 0 {sb['margen']}px; }}
    QScrollBar::handle:horizontal {{ background: {sb['asa']}; border-radius: {sb['radio']}px; min-width: {sb['minimo']}px; }}
    QScrollBar::handle:horizontal:hover {{ background: {sb['asa_encima']}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    /* Asistente */
    #superpuesto {{ background: rgba(0,0,0,0.38); color: white; font-family: "{tokens.FUENTE_TITULOS}";
                    font-size: 64pt; font-weight: 700; border-radius: 40px; padding: 6px 40px;
                    border: 1px solid rgba(255,255,255,0.5); }}
    #indicador_mano {{ border-radius: 12px; padding: 4px 10px; font-weight: 600; }}
    #muestra_color {{ border-radius: 15px; padding: 0; }}
    """
