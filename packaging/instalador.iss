; Instalador de control-gestos (Inno Setup 6).
;
; No lo compiles a mano: usa packaging\construir.bat o la release de GitHub Actions, que
; primero construyen el programa con PyInstaller (dist\control-gestos) y luego llaman a:
;   ISCC /DVersion=2.0.0 /DVersionNumerica=2.0.0.0 /DCarpetaPrograma=...\dist\control-gestos
;        /DSalida=...\dist /DTextos=...\build\inno instalador.iss
;
; - Instalación POR USUARIO, sin pedir administrador: %LOCALAPPDATA%\Programs\control-gestos.
; - AppId fijo: instalar una versión nueva encima actualiza la anterior (misma carpeta, mismos
;   accesos, una sola entrada en «Aplicaciones instaladas»). ¡No lo cambies nunca!
; - Los datos del usuario están en %APPDATA%\control-gestos: el instalador no los toca y el
;   desinstalador solo los borra si el usuario lo confirma.

#ifndef Version
  #define Version "0.0.0-dev"
#endif
#ifndef VersionNumerica
  #define VersionNumerica "0.0.0.0"
#endif
#ifndef CarpetaPrograma
  #define CarpetaPrograma "..\dist\control-gestos"
#endif
#ifndef Salida
  #define Salida "..\dist"
#endif
#ifndef Textos
  ; LICENSE y THIRD_PARTY_NOTICES en UTF-8 con BOM (los prepara construir.py)
  #define Textos "..\build\inno"
#endif

#define Nombre "control-gestos"
#define Exe "control-gestos.exe"

[Setup]
AppId={{F7822A6B-B1B3-4FC7-B520-12BE6AE160A0}
AppName={#Nombre}
AppVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher=Àlex Angulo Valdés
AppPublisherURL=https://control-gestos.vercel.app/
AppSupportURL=https://github.com/aaaleex/control-gestos/issues
AppUpdatesURL=https://control-gestos.vercel.app/#instalar
AppCopyright=© 2026 Àlex Angulo Valdés · Licencia MIT
VersionInfoVersion={#VersionNumerica}
VersionInfoProductVersion={#VersionNumerica}
VersionInfoProductTextVersion={#Version}
VersionInfoDescription=Instalador de {#Nombre}
; Por usuario: sin UAC, en %LOCALAPPDATA%\Programs
PrivilegesRequired=lowest
DefaultDirName={userpf}\{#Nombre}
DisableProgramGroupPage=yes
DisableDirPage=auto
UsePreviousAppDir=yes
UsePreviousTasks=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Salida}
OutputBaseFilename={#Nombre}-setup-{#Version}
; Identidad visual: todo sale de packaging/icono/logo.svg (packaging/generar_icono.py)
SetupIconFile=icono.ico
UninstallDisplayIcon={app}\{#Exe},0
; Imágenes del asistente (lateral y cabecera) en 100/125/150/200 %: Inno elige la de la escala
WizardImageFile=icono\asistente-100.bmp,icono\asistente-125.bmp,icono\asistente-150.bmp,icono\asistente-200.bmp
WizardSmallImageFile=icono\asistente-pequena-100.bmp,icono\asistente-pequena-125.bmp,icono\asistente-pequena-150.bmp,icono\asistente-pequena-200.bmp
WizardImageStretch=no
; Avisa al Explorador de que cambien los iconos: al instalar encima de una versión con otro
; icono, los accesos y la barra de tareas muestran el nuevo sin reiniciar
ChangesAssociations=yes
UninstallDisplayName={#Nombre}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LicenseFile={#Textos}\LICENSE.txt
InfoBeforeFile={#Textos}\THIRD_PARTY_NOTICES.txt
; Si el programa sigue abierto (p. ej. no responde al aviso de cerrarse), se cierra
CloseApplications=force
CloseApplicationsFilter=*.exe,*.dll,*.pyd
RestartApplications=no
ShowLanguageDialog=no
; ---------- Firma (opcional; ver CODE_SIGNING_POLICY.md y packaging/construir.py) ----------
; Sin nada definido, el instalador sale sin firmar (como hasta ahora).
#ifdef ConSignTool
; Certificado propio en este PC: Inno firma el instalador, el desinstalador y sus copias
; temporales al compilar. construir.py pasa /Sfirma="signtool.exe sign ... $f".
SignTool=firma
SignedUninstaller=yes
#endif
#ifdef FirmaDesinstalador
; Firma en remoto (SignPath): Inno no puede llamar a la firma mientras compila. Una primera
; compilación deja aquí el desinstalador sin firmar, se firma fuera y la segunda lo incrusta.
SignedUninstaller=yes
SignedUninstallerDir={#FirmaDesinstalador}
#endif

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
es.GrupoAccesos=Accesos directos:
es.TareaEscritorio=Crear un acceso directo en el escritorio
es.GrupoInicio=Al encender el PC:
es.TareaIniciar=Iniciar control-gestos con Windows (arranca desactivado, sin encender la cámara)
es.Abrir=Abrir control-gestos
es.AbrirComentario=Controla tu PC con gestos de la mano
es.CerrarComentario=Cierra control-gestos del todo
es.BorrarDatos=¿Quieres borrar también tu configuración, tus gestos propios y tus estadísticas?%n%n%1%n%nSi vas a volver a instalar control-gestos, elige «No» y lo encontrarás todo como lo dejaste.

[Tasks]
Name: "escritorio"; Description: "{cm:TareaEscritorio}"; GroupDescription: "{cm:GrupoAccesos}"; Flags: unchecked
Name: "iniciar"; Description: "{cm:TareaIniciar}"; GroupDescription: "{cm:GrupoInicio}"; Flags: unchecked

[InstallDelete]
; Al actualizar, fuera las bibliotecas de la versión anterior (no deben mezclarse con las nuevas)
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licencias"

[Files]
Source: "{#CarpetaPrograma}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Mismos nombres y sitios que usa la app (sistema/inicio_windows.py)
; El icono es el del .exe (índice 0); AppUserModelID igual que main.py para que la ventana se
; agrupe con el acceso anclado en la barra de tareas
Name: "{userprograms}\{#Nombre}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#Exe}"; IconIndex: 0; Comment: "{cm:AbrirComentario}"; AppUserModelID: "control-gestos"
Name: "{userprograms}\Cerrar {#Nombre}"; Filename: "{app}\{#Exe}"; Parameters: "--cerrar"; WorkingDir: "{app}"; IconFilename: "{app}\{#Exe}"; IconIndex: 0; Comment: "{cm:CerrarComentario}"
Name: "{userdesktop}\{#Nombre}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#Exe}"; IconIndex: 0; Comment: "{cm:AbrirComentario}"; AppUserModelID: "control-gestos"; Tasks: escritorio
Name: "{userstartup}\{#Nombre}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#Exe}"; IconIndex: 0; Tasks: iniciar

[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:Abrir}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Accesos que la propia app puede haber creado (botón de Ajustes o casilla «Iniciar con Windows»)
Type: files; Name: "{userstartup}\{#Nombre}.lnk"
Type: files; Name: "{userdesktop}\{#Nombre}.lnk"
Type: files; Name: "{userprograms}\{#Nombre}.lnk"
Type: files; Name: "{userprograms}\Cerrar {#Nombre}.lnk"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
// Pide a la copia abierta que se cierre sola (guarda la configuración y apaga la cámara).
// Si no responde, CloseApplications=force la cierra después.
procedure CerrarProgramaAbierto(Carpeta: String);
var
  Codigo: Integer;
begin
  if FileExists(Carpeta + '\{#Exe}') then
    Exec(Carpeta + '\{#Exe}', '--cerrar --silencioso', Carpeta, SW_HIDE, ewWaitUntilTerminated, Codigo);
end;

function PrepareToInstall(var NecesitaReiniciar: Boolean): String;
begin
  CerrarProgramaAbierto(ExpandConstant('{app}'));
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  CerrarProgramaAbierto(ExpandConstant('{app}'));
  Result := True;
end;

procedure CurUninstallStepChanged(Paso: TUninstallStep);
var
  Datos: String;
begin
  if Paso <> usPostUninstall then
    exit;
  Datos := ExpandConstant('{userappdata}\{#Nombre}');
  if not DirExists(Datos) then
    exit;
  // En una desinstalación silenciosa NUNCA se borran los datos
  if UninstallSilent then
    exit;
  if MsgBox(FmtMessage(CustomMessage('BorrarDatos'), [Datos]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    DelTree(Datos, True, True, True);
end;
