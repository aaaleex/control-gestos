"""Pruebas del buscador de juegos y programas, con carpetas de Steam/Epic de mentira."""
import json

import utilidades  # noqa: F401  (añade la carpeta del proyecto al path)

from sistema import programas
def test_juegos_de_steam_en_varias_bibliotecas(tmp_path):
    steam = tmp_path / "Steam"
    otra = tmp_path / "Juegos"
    (steam / "steamapps").mkdir(parents=True)
    (otra / "steamapps").mkdir(parents=True)
    ruta_otra = str(otra).replace("\\", "\\\\")
    (steam / "steamapps" / "libraryfolders.vdf").write_text(
        f'"libraryfolders"\n{{\n "0" {{ "path" "{str(steam)}" }}\n "1" {{ "path" "{ruta_otra}" }}\n}}')
    (steam / "steamapps" / "appmanifest_620.acf").write_text('"AppState" { "appid" "620" "name" "Portal 2" }')
    (otra / "steamapps" / "appmanifest_730.acf").write_text('"AppState" { "appid" "730" "name" "Counter-Strike 2" }')
    (otra / "steamapps" / "appmanifest_228980.acf").write_text(
        '"AppState" { "appid" "228980" "name" "Steamworks Common Redistributables" }')
    juegos = {j["nombre"]: j["destino"] for j in programas.juegos_steam(steam)}
    assert juegos == {"Portal 2": "steam://rungameid/620", "Counter-Strike 2": "steam://rungameid/730"}


def test_juegos_de_epic(tmp_path):
    (tmp_path / "a.item").write_text(json.dumps({"DisplayName": "Fortnite", "AppName": "Fortnite",
                                                 "AppCategories": ["public", "games"]}))
    (tmp_path / "b.item").write_text(json.dumps({"DisplayName": "Editor", "AppName": "X",
                                                 "AppCategories": ["plugins"]}))
    (tmp_path / "roto.item").write_text("{no es json")
    juegos = programas.juegos_epic(tmp_path)
    assert [j["nombre"] for j in juegos] == ["Fortnite"]
    assert juegos[0]["destino"].startswith("com.epicgames.launcher://apps/Fortnite")


def test_programas_del_menu_inicio_sin_desinstaladores_ni_repetidos(tmp_path):
    (tmp_path / "Carpeta").mkdir()
    for nombre in ("Spotify.lnk", "Carpeta/Spotify.lnk", "Uninstall Spotify.lnk", "Discord.lnk"):
        (tmp_path / nombre).write_text("")
    nombres = sorted(p["nombre"] for p in programas.programas_menu_inicio([tmp_path]))
    assert nombres == ["Discord", "Spotify"]
