@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating the Python environment...
    py -3 -m venv .venv
    if errorlevel 1 (
        echo Could not create the environment. Install Python 3.10+ and try again.
        pause
        exit /b 1
    )
)

echo Checking the required packages...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo Package installation failed. Check your internet connection.
    pause
    exit /b 1
)

rem pythonw starts the fullscreen player without leaving a console window visible.
start "" "%CD%\.venv\Scripts\pythonw.exe" "%CD%\main.py"
exit /b 0
