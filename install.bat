@echo off
rem Creates the virtual environment and installs the dependencies (Windows).
rem Usage: install.bat          (CPU, or whatever PyTorch pip picks)
rem        install.bat gpu      (PyTorch with NVIDIA CUDA; see https://pytorch.org/get-started/locally/ if the tag is outdated)
setlocal
cd /d "%~dp0"
set "GPU=0"
if /i "%~1"=="gpu" set "GPU=1"

set "PY="
for %%V in (3.12 3.11 3.10 3.13) do call :try %%V
if not defined PY call :trydefault
if not defined PY (
  echo Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/ and run this again.
  exit /b 1
)
echo Using %PY%

if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if "%GPU%"=="1" pip install torch --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt

if not exist pdf mkdir pdf
if not exist output mkdir output
if not exist .env copy .env.example .env >nul
echo.
echo Done. Put your PDFs in the "pdf" folder and run start.bat
exit /b 0

:try
if defined PY goto :eof
py -%1 -c "import sys" >nul 2>&1 && set "PY=py -%1"
goto :eof

:trydefault
python -c "import sys; sys.exit(sys.version_info<(3,10))" >nul 2>&1 && set "PY=python"
goto :eof
