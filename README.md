# VoiceFlow

VoiceFlow is a Windows desktop application for handling bilingual voice and text IVR interactions.

## Thesis-aligned features

- Premium call-center desktop interface
- English and Bahasa Melayu voice and text support
- Offline Windows microphone capture and transcription
- Billing, technical support, appointment, and human operator routing
- Persistent human operator action at every call stage
- Interactive simulated human operator workspace
- Automatic human routing after two failed recognition attempts
- Callback request with phone number capture
- Department service portals and call feedback
- SQLite call transcripts and administrator analytics

## Install on Windows

1. Open the [VoiceFlow GitHub repository](https://github.com/nasrulharith408/VOICEFLOW).
2. Download `VoiceFlow.exe` from the latest GitHub Release.
3. Place the downloaded file in a convenient folder, such as `Documents\VoiceFlow`.
4. Double-click `VoiceFlow.exe`.
5. Use the VoiceFlow window that opens.

Windows Defender or SmartScreen may show a warning for an unsigned executable. Select **More info**, then **Run anyway** if you trust this project.

No Python installation, web-server command, MySQL database, or browser setup is required.

### Application data

VoiceFlow stores its SQLite database in:

```text
%LOCALAPPDATA%\VoiceFlow\voiceflow.db
```

Do not move or rename this database while the application is running.

### Administrator login

The default administrator account is created automatically:

- Username: `admin`
- Password: `admin123`

Change the default password before using this application for real or shared use.

## Build the executable from source

Requirements:

- Windows 10 or Windows 11
- Python 3.12
- Internet access for package installation

From Command Prompt or PowerShell in the project folder:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
pyinstaller --clean --noconfirm VOICEFLOW.spec
```

PowerShell may block script activation. If activation is blocked, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

The built executable is created at:

```text
dist\VoiceFlow.exe
```

For the most direct run method, activate the environment and run:

```powershell
python voiceflow_desktop.py
```
