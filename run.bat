@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist venv\Scripts\python.exe (
    echo Setting up VoiceFlow for the first time...
    %PY% -m venv venv || goto :error
)
venv\Scripts\python.exe -c "import flask" 2>nul || venv\Scripts\python.exe -m pip install -r requirements.txt || goto :error
venv\Scripts\python.exe run.py
goto :eof
:error
echo.
echo Setup failed. Install Python 3.10 or newer from python.org and tick "Add to PATH".
pause
