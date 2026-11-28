@echo off
setlocal EnableExtensions
chcp 65001 >nul

cd /d "%~dp0"

rem Makes PDFs smaller (no translation). Example: pdf-compress.bat pdf\book.pdf -r 0.5

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    echo Run install.bat first.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pdf_translate.compress %*

set "EXITCODE=%ERRORLEVEL%"
echo.
pause
exit /b %EXITCODE%
