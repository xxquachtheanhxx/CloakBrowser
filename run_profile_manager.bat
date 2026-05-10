@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
set "CLOAKBROWSER_UA_CHROME_MAJOR=148"

if not exist "%PYTHON%" (
    echo Virtual environment not found at:
    echo   %PYTHON%
    echo.
    echo Create it with:
    echo   python -m venv .venv
    echo   .\.venv\Scripts\python.exe -m pip install -e ".[gui]"
    echo.
    pause
    exit /b 1
)

"%PYTHON%" -c "import playwright; import PyQt6" >nul 2>&1
if errorlevel 1 (
    echo Required dependencies are not installed in .venv.
    echo Install them with:
    echo   .\.venv\Scripts\python.exe -m pip install -e ".[gui]"
    echo.
    pause
    exit /b 1
)

"%PYTHON%" -m cloakbrowser profile gui
if errorlevel 1 pause
