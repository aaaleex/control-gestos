"""Lo que dice Windows: versión, modo claro/oscuro, "reducir animaciones" y transparencia.

`tipo_fondo()` decide el efecto de cristal según la versión (función pura, probada en
tests/test_sistema_tema.py):
  Windows 11 22H2+ (compilación 22621)  -> "nativo": acrílico/Mica de DWM, no va a tirones
  Windows 10 y Windows 11 21H2          -> "clasico": acrílico antiguo, que SÍ va a tirones al
                                           mover la ventana (se quita mientras se mueve)
  sin soporte / transparencia apagada   -> "opaco": degradado sin transparencia
"""
import ctypes
import sys

try:
    import winreg
except ImportError:  # fuera de Windows (pruebas)
    winreg = None

PERSONALIZAR = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
WIN10, WIN11, WIN11_22H2 = 10240, 22000, 22621


def compilacion():
    """Número de compilación de Windows (p. ej. 26200). 0 si no se sabe.

    Ojo: el registro dice "Windows 10" incluso en Windows 11; la compilación no engaña."""
    try:
        return sys.getwindowsversion().build
    except AttributeError:
        return 0


def nombre_windows(numero=None):
    from interfaz.idioma import tr
    numero = compilacion() if numero is None else numero
    if numero >= WIN11:
        return tr("Windows 11 (compilación {n})", n=numero)
    if numero >= WIN10:
        return tr("Windows 10 (compilación {n})", n=numero)
    return tr("Windows (versión desconocida)")


def tipo_fondo(numero, reducida=False, transparencia_windows=True):
    """"nativo", "clasico" u "opaco" (ver arriba)."""
    if reducida or not transparencia_windows or numero < WIN10:
        return "opaco"
    return "nativo" if numero >= WIN11_22H2 else "clasico"


def _leer(clave, nombre, defecto):
    if winreg is None:
        return defecto
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave) as k:
            return winreg.QueryValueEx(k, nombre)[0]
    except OSError:
        return defecto


def modo_sistema():
    """'claro' u 'oscuro' según la configuración de Windows para las aplicaciones."""
    return "claro" if _leer(PERSONALIZAR, "AppsUseLightTheme", 1) else "oscuro"


def transparencia_sistema():
    """¿Están activados los efectos de transparencia en Windows (Personalización > Colores)?"""
    return bool(_leer(PERSONALIZAR, "EnableTransparency", 1))


def reducir_animaciones():
    """True si Windows pide no animar (Accesibilidad > Efectos visuales > Efectos de animación)."""
    SPI_GETCLIENTAREAANIMATION = 0x1042
    valor = ctypes.c_int(1)
    try:
        ctypes.windll.user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(valor), 0)
    except (AttributeError, OSError):
        return False
    return not valor.value
