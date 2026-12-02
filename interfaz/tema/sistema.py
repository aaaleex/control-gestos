"""Lo que dice Windows: versión, modo claro/oscuro, "reducir animaciones" y transparencia."""
import ctypes
import sys
import winreg

PERSONALIZAR = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def compilacion():
    """Número de compilación de Windows (p. ej. 26200). 0 si no se sabe.

    Ojo: el registro puede decir "Windows 10" en Windows 11; la compilación no engaña."""
    try:
        return sys.getwindowsversion().build
    except AttributeError:
        return 0


def es_windows11():
    return compilacion() >= 22000


def tiene_fondo_de_sistema():
    """Mica / acrílico nativos de DWM (Windows 11 22H2 o posterior): no van a tirones al mover."""
    return compilacion() >= 22621


def _leer(clave, nombre, defecto):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave) as k:
            return winreg.QueryValueEx(k, nombre)[0]
    except OSError:
        return defecto


def modo_sistema():
    """'claro' u 'oscuro' según la configuración de Windows para las aplicaciones."""
    return "claro" if _leer(PERSONALIZAR, "AppsUseLightTheme", 1) else "oscuro"


def transparencia_sistema():
    """¿Están activados los efectos de transparencia en Windows?"""
    return bool(_leer(PERSONALIZAR, "EnableTransparency", 1))


def reducir_animaciones():
    """True si en Windows están desactivadas las animaciones (Accesibilidad > Efectos visuales)."""
    SPI_GETCLIENTAREAANIMATION = 0x1042
    valor = ctypes.c_int(1)
    try:
        ctypes.windll.user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(valor), 0)
    except (AttributeError, OSError):
        return False
    return not valor.value
