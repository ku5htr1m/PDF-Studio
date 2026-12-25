#define MyAppName "PDF Studio"
#define MyAppVersion "1.0.2"
#define MyAppPublisher "Kamenica.Net"

[Setup]
AppId={{21AFAD28-E564-4B53-9A22-22B0604F691A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://kamenica.net/?lang=en&view=programs
DefaultDirName={localappdata}\Programs\PDF Studio
DefaultGroupName=PDF Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
OutputDir=..\release
OutputBaseFilename=PDF-Studio-1.0.2-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\pdfstudio\icon.ico
UninstallDisplayIcon={app}\PDFStudio.exe
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=PDF Studio offline PDF editor installer
VersionInfoProductName={#MyAppName}
VersionInfoVersion=1.0.2.0
VersionInfoProductVersion=1.0.2.0
VersionInfoProductTextVersion=1.0.2

[Files]
Source: "..\dist\PDFStudio\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSES\*"; DestDir: "{app}\LICENSES"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\PRIVACY.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\PDF Studio"; Filename: "{app}\PDFStudio.exe"
Name: "{group}\Uninstall PDF Studio"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\PDFStudio.exe"; Description: "Open PDF Studio"; Flags: nowait postinstall skipifsilent
