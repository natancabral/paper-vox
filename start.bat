
@echo off
setlocal EnableExtensions
chcp 65001 >nul

cd /d "%~dp0"

echo ========================================
echo          PAPER-VOX START
echo ========================================
echo.

rem Check virtual environment
if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    echo Run install.bat first.
    pause
    exit /b 1
)

rem Use Python directly from virtual environment
set "PYTHON=%CD%\.venv\Scripts\python.exe"

rem Display Python version
echo Python:
"%PYTHON%" --version
echo.

rem Check module
"%PYTHON%" -c "import pdf_translate"
if errorlevel 1 (
    echo ERROR: pdf_translate module could not be loaded.
    echo Check your installation and requirements.
    pause
    exit /b 1
)

echo Starting PDF Translate...
echo.

rem Run application with all arguments
"%PYTHON%" -m pdf_translate %*

set "EXITCODE=%ERRORLEVEL%"

echo.
if not "%EXITCODE%"=="0" (
    echo Application finished with error code %EXITCODE%.
)

pause
exit /b %EXITCODE%

