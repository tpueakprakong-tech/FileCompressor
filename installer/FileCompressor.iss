; ============================================================
;  FileCompressor installer  (Inno Setup script)
;  Builds a single FileCompressor_Setup.exe that installs the
;  app AND its tools (ffmpeg, ffprobe, Ghostscript) so it works
;  on any Windows PC with no extra downloads.
;  Rebuild with:
;    "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" FileCompressor.iss
; ============================================================

#define MyAppName "FileCompressor"
#define MyAppVersion "1.0"
#define MyAppPublisher "Brain Not Found"
#define MyAppExeName "FileCompressor.exe"

[Setup]
; A unique ID so Windows tracks installs/uninstalls cleanly. Do not change it between versions.
AppId={{8B5C2A4E-3F1D-4C9A-9E7B-FC0010CAFE01}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=payload\icon.ico
OutputDir=.
OutputBaseFilename=FileCompressor_Setup
; ffmpeg / ffprobe / Ghostscript are 64-bit
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
; Everything staged in payload\ goes next to the exe. The app finds
; ffmpeg/ffprobe/gswin64c right beside FileCompressor.exe automatically.
Source: "payload\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Filename: "{app}\{#MyAppExeName}"; Flags: nowait postinstall skipifsilent
