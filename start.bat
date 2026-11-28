@echo off
rem Translates the PDFs in the "pdf" folder into "output" (Windows). Accepts the same options as start.sh.
rem Examples:  start.bat      start.bat --pages 1-3      start.bat -y -t pt-br --audio piper
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Run install.bat first.
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pdf_translate %*
