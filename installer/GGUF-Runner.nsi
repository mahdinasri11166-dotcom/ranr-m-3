;;; Elf Ranr NSIS — Windows 10/11, install-speed oriented
; Event flow: .onInit -> pages -> sections -> Finish (optional RUN)
; توسعه نو — newdevelopmentir@gmail.com

!define APP_NAME "Elf Ranr"
!define APP_VERSION "4.90.1"
!define APP_PUBLISHER "Tosee No"
!define APP_URL "https://github.com/newdevelopmentir/Elf-Ranr"
!define APP_DIR "Elf-Ranr"

Name "${APP_NAME}"
OutFile "Output\Elf-Ranr-Setup-${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\${APP_DIR}"
InstallDirRegKey HKCU "Software\${APP_PUBLISHER}\${APP_NAME}" "InstallDir"
RequestExecutionLevel user
Unicode true

; --- Performance ---
; lzma non-solid: faster extract on target PC (build EXE a bit larger)
SetCompressor lzma
SetCompressorDictSize 8
SetDatablockOptimize on
SetOverwrite on
CRCCheck on
BrandingText "Elf Ranr — Tosee No"

!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!include "WinVer.nsh"
!include "nsDialogs.nsh"

; Installer access gate
!define INSTALL_AUTH_USER "boz33"
!define INSTALL_AUTH_PASS "khar66"
Var AuthUser
Var AuthPass
Var AuthDialog
Var AuthUserCtl
Var AuthPassCtl
Var AuthTries


!define MUI_ABORTWARNING
!define MUI_ICON "assets\app.ico"
!define MUI_UNICON "assets\app.ico"
!define MUI_WELCOMEPAGE_TITLE "${APP_NAME} ${APP_VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Windows 7-11 (x64). Local model: Win10/11 only.$\r$\nOffline Python 3.11 + application.$\r$\nDesktop shortcut will be created."
Page custom AuthPageCreate AuthPageLeave
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
; Components page skipped for faster, simpler install (desktop+start always)
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\RUN_GUI.bat"
!define MUI_FINISHPAGE_RUN_TEXT "Launch Elf Ranr"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\docs\INSTALL_WINDOWS.md"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Install guide"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"


; ========== Installer login ==========
Function AuthPageCreate
  nsDialogs::Create 1018
  Pop $AuthDialog
  ${If} $AuthDialog == error
    Abort
  ${EndIf}
  ${NSD_CreateLabel} 0 0 100% 24u "Authentication required. Enter username and password to continue installation."
  Pop $0
  ${NSD_CreateLabel} 0 28u 100% 12u "Username:"
  Pop $0
  ${NSD_CreateText} 0 42u 100% 14u ""
  Pop $AuthUserCtl
  ${NSD_CreateLabel} 0 64u 100% 12u "Password:"
  Pop $0
  ${NSD_CreatePassword} 0 78u 100% 14u ""
  Pop $AuthPassCtl
  nsDialogs::Show
FunctionEnd

Function AuthPageLeave
  ${NSD_GetText} $AuthUserCtl $AuthUser
  ${NSD_GetText} $AuthPassCtl $AuthPass
  ${If} $AuthUser == "${INSTALL_AUTH_USER}"
  ${AndIf} $AuthPass == "${INSTALL_AUTH_PASS}"
    Return
  ${EndIf}
  IntOp $AuthTries $AuthTries + 1
  ${If} $AuthTries >= 5
    MessageBox MB_ICONSTOP|MB_OK "Too many failed attempts. Install cancelled."
    Abort
  ${EndIf}
  MessageBox MB_ICONEXCLAMATION|MB_OK "Invalid username or password."
  Abort
FunctionEnd

; ========== Events ==========
Function .onInit
  StrCpy $AuthTries 0
  ; Earliest abort — before any file copy
  ${IfNot} ${AtLeastWin7}
    MessageBox MB_ICONSTOP|MB_OK "Elf Ranr requires Windows 7 SP1 or later (64-bit)."
    Abort
  ${EndIf}
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP|MB_OK "64-bit Windows is required."
    Abort
  ${EndIf}
  ; Silent-friendly default dir already set
FunctionEnd

Function .onInstSuccess
  ; Fired after all sections succeed (before Finish page)
  DetailPrint "Install OK — modern markers written"
FunctionEnd

Function un.onInit
  MessageBox MB_ICONQUESTION|MB_YESNO "Remove ${APP_NAME}? Models folder can remain if not deleted." IDYES +2
  Abort
FunctionEnd

; ========== Sections ==========
Section "Elf Ranr (required)" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"

  ; Launchers first (small) — user sees progress quickly
  File "..\CHAT.bat"
  File "..\RUN_GUI.bat"
  File "..\SETUP.bat"
  File /nonfatal "..\START.bat"
  File /nonfatal "..\Elf-Ranr.bat"
  File /nonfatal "..\FirstRun.bat"
  File /nonfatal "..\config.ini"
  File "..\version.json"
  File /nonfatal "..\README.md"
  File /nonfatal "..\LICENSE"
  File /nonfatal "..\PORTABLE.txt"
  File /nonfatal "..\requirements-core.txt"
  File /nonfatal "..\requirements.txt"
  File /nonfatal "..\requirements-modern.txt"
  File /nonfatal "..\requirements-optional.txt"

  ; App code
  SetOutPath "$INSTDIR\scripts"
  File /r "..\scripts\*.*"
  SetOutPath "$INSTDIR\docs"
  File /nonfatal /r "..\docs\*.*"
  SetOutPath "$INSTDIR\profiles"
  File /nonfatal /r "..\profiles\*.*"
  SetOutPath "$INSTDIR\web"
  File /nonfatal /r "..\web\*.*"
  SetOutPath "$INSTDIR\assets"
  File /nonfatal /r "..\assets\*.*"
  SetOutPath "$INSTDIR\docker"
  File /nonfatal /r "..\docker\*.*"
  SetOutPath "$INSTDIR\tools"
  File /nonfatal /r "..\tools\*.*"
  SetOutPath "$INSTDIR\bin"
  File /nonfatal /r "..\bin\*.*"

  ; Python 3.11 (Win10/11 + default)
  SetOutPath "$INSTDIR\python"
  File /r "payload\python-offline-amd64\*.*"

  ; Python 3.8 for Windows 7/8 GUI (included at compile time if present; /nonfatal if missing)
  SetOutPath "$INSTDIR\python38"
  File /nonfatal /r "payload\python-offline-win7-amd64\*.*"

  SetOutPath "$INSTDIR\installer\assets"
  File /nonfatal "assets\app.ico"

  ; Empty dirs
  CreateDirectory "$INSTDIR\models"
  CreateDirectory "$INSTDIR\logs"
  CreateDirectory "$INSTDIR\sessions"
  CreateDirectory "$INSTDIR\workspace"
  CreateDirectory "$INSTDIR\memory"
  CreateDirectory "$INSTDIR\books"
  CreateDirectory "$INSTDIR\dataset"
  CreateDirectory "$INSTDIR\profiles"

  ; OS class — Win10+ modern, else legacy (no local model)
  FileOpen $0 "$INSTDIR\profiles\os_class.txt" w
  ${If} ${AtLeastWin10}
    FileWrite $0 "GGUF_OS_CLASS=modern"
  ${Else}
    FileWrite $0 "GGUF_OS_CLASS=legacy"
  ${EndIf}
  FileClose $0
  ${If} ${AtLeastWin10}
    FileOpen $0 "$INSTDIR\profiles\preferred_python.txt" w
    FileWrite $0 "python"
    FileClose $0
    Delete "$INSTDIR\profiles\use_server.flag"
    Delete "$INSTDIR\profiles\no_local_model.flag"
  ${Else}
    FileOpen $0 "$INSTDIR\profiles\preferred_python.txt" w
    FileWrite $0 "python38"
    FileClose $0
    FileOpen $0 "$INSTDIR\profiles\no_local_model.flag" w
    FileWrite $0 "1"
    FileClose $0
  ${EndIf}

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\${APP_PUBLISHER}\${APP_NAME}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "UninstallString" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayIcon" "$INSTDIR\installer\assets\app.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "InstallLocation" "$INSTDIR"

  ; mandatory_setup (only if python present; does not block uninstall)
  IfFileExists "$INSTDIR\python\python.exe" 0 skip_mand
    DetailPrint "mandatory_setup.py ..."
    ExecWait '"$INSTDIR\python\python.exe" "$INSTDIR\scripts\python\mandatory_setup.py"' $0
    DetailPrint "mandatory_setup exit=$0"
  skip_mand:
SectionEnd

Section "Desktop icon" SecDesktop
  SectionIn RO
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\RUN_GUI.bat" "" "$INSTDIR\installer\assets\app.ico" 0 SW_SHOWNORMAL
SectionEnd

Section "Start Menu" SecStart
  SectionIn RO
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\RUN_GUI.bat" "" "$INSTDIR\installer\assets\app.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Setup Repair.lnk" "$INSTDIR\SETUP.bat" "" "$INSTDIR\installer\assets\app.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  RMDir /r "$SMPROGRAMS\${APP_NAME}"
  RMDir /r "$INSTDIR\scripts"
  RMDir /r "$INSTDIR\docs"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\web"
  RMDir /r "$INSTDIR\installer"
  RMDir /r "$INSTDIR\assets"
  RMDir /r "$INSTDIR\tools"
  RMDir /r "$INSTDIR\bin"
  RMDir /r "$INSTDIR\profiles"
  Delete "$INSTDIR\*.bat"
  Delete "$INSTDIR\config.ini"
  Delete "$INSTDIR\version.json"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$INSTDIR\requirements*.txt"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
  DeleteRegKey HKCU "Software\${APP_PUBLISHER}\${APP_NAME}"
  ; keep models/logs/sessions/workspace for user data
  RMDir "$INSTDIR"
SectionEnd
