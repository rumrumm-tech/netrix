; Inno Setup script for the Netrix Windows installer (per-user install, no admin needed).
; Built by tools/package.py: iscc /DAppVersion=x.y.z /DSourceDir=... /DOutputDir=... netrix.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6E8B2C51-4D7A-4B8E-9C3F-2A1D5E7F9B04}
AppName=Netrix
AppVersion={#AppVersion}
AppVerName=Netrix {#AppVersion}
AppPublisher=Netrix contributors
AppPublisherURL=https://github.com/rumrumm-tech/netrix
AppSupportURL=https://github.com/rumrumm-tech/netrix/issues
DefaultDirName={autopf}\Netrix
DefaultGroupName=Netrix
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir={#OutputDir}
OutputBaseFilename=Netrix-{#AppVersion}-setup
SetupIconFile={#SourceDir}\..\..\src\netrix\data\icons\netrix.ico
UninstallDisplayIcon={app}\netrix.exe
LicenseFile={#SourceDir}\..\..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "association"; Description: ".netrix"; GroupDescription: "{cm:AssocFileExtension,Netrix,.netrix}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Netrix"; Filename: "{app}\netrix.exe"
Name: "{group}\{cm:UninstallProgram,Netrix}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Netrix"; Filename: "{app}\netrix.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.netrix\OpenWithProgids"; ValueType: string; ValueName: "Netrix.Project"; ValueData: ""; Flags: uninsdeletevalue; Tasks: association
Root: HKA; Subkey: "Software\Classes\Netrix.Project"; ValueType: string; ValueName: ""; ValueData: "Netrix project"; Flags: uninsdeletekey; Tasks: association
Root: HKA; Subkey: "Software\Classes\Netrix.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\netrix.exe,0"; Tasks: association
Root: HKA; Subkey: "Software\Classes\Netrix.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\netrix.exe"" ""%1"""; Tasks: association

[Run]
Filename: "{app}\netrix.exe"; Description: "{cm:LaunchProgram,Netrix}"; Flags: nowait postinstall skipifsilent
