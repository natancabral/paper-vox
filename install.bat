@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul

cd /d "%~dp0"

echo ========================================
echo          PAPER-VOX INSTALL
echo ========================================
echo.

rem Usage: install.bat [--gpu ^| --cpu] [--download-model [pt es fr]] [--no-pause]
rem   (no flag)         NVIDIA GPU is detected automatically, otherwise CPU
rem   --gpu             force PyTorch with CUDA
rem   --cpu             force the CPU-only PyTorch
rem   --download-model  also download the translation model(s) now (default: pt)
rem   --no-pause        do not wait for a key at the end (for scripts)
rem PowerShell: .\install.bat --download-model pt es
rem The CUDA build can be changed with the PAPERVOX_TORCH_INDEX variable
rem (e.g. https://download.pytorch.org/whl/cu126 for older NVIDIA drivers).

set "MODE=auto"
set "DL=0"
set "DLLIST="
set "NOPAUSE=0"

rem ---------- options ----------
rem cmd splits "--download-model=pt,es" at "=" and ",", so the languages arrive as separate arguments
:args
if "%~1"=="" goto args_done
set "A=%~1"
if /i "%A%"=="--gpu" set "MODE=gpu" & shift & goto args
if /i "%A%"=="gpu" set "MODE=gpu" & shift & goto args
if /i "%A%"=="--cpu" set "MODE=cpu" & shift & goto args
if /i "%A%"=="cpu" set "MODE=cpu" & shift & goto args
if /i "%A%"=="--download-model" set "DL=1" & shift & goto args
if /i "%A%"=="--no-pause" set "NOPAUSE=1" & shift & goto args
if /i "%A%"=="-h" goto usage
if /i "%A%"=="--help" goto usage
if /i "%A%"=="/?" goto usage
for %%L in (pt pt-br pt-pt es fr) do if /i "%A%"=="%%L" goto add_lang
echo ERROR: unknown option "%A%"
goto usage

:add_lang
if "%DL%"=="0" (
    echo ERROR: "%A%" must come after --download-model
    goto usage
)
if defined DLLIST (set "DLLIST=%DLLIST%,%A%") else set "DLLIST=%A%"
shift
goto args

:usage
echo Usage: install.bat [--gpu ^| --cpu] [--download-model [pt es fr]] [--no-pause]
echo   PowerShell: .\install.bat --download-model pt es
goto fail

:args_done

rem ---------- Python 3.10+ ----------
rem The "py" launcher comes with the python.org installer; plain "python" may be the
rem Microsoft Store alias, which fails the check below and is skipped.
set "PYEXE="
set "PYARGS="
for %%V in (3.12 3.11 3.10 3.13 3.14) do if not defined PYEXE call :try_py %%V
if not defined PYEXE call :try_cmd python
if not defined PYEXE call :try_cmd python3
if not defined PYEXE (
    echo ERROR: Python 3.10 or newer was not found.
    echo Install Python 3.12 from https://www.python.org/downloads/
    echo   and tick "Add python.exe to PATH" during the installation,
    echo   or run:  winget install Python.Python.3.12
    echo Then open a NEW terminal and run install.bat again.
    goto fail
)
echo Python:
"%PYEXE%" %PYARGS% --version
echo.

rem ---------- virtual environment ----------
rem A .venv created on Linux/macOS (shared folder, copied project) has bin\ instead of Scripts\
if exist ".venv\" if not exist ".venv\Scripts\python.exe" (
    echo The .venv folder was not created on Windows ^(Linux/macOS or broken^).
    echo Deleting it breaks that other installation, if you still use it.
    choice /c YN /m "Delete .venv and create a new one"
    if errorlevel 2 (
        echo Cancelled. Delete or rename the .venv folder and run install.bat again.
        goto fail
    )
    rmdir /s /q ".venv"
    if exist ".venv\" (
        echo ERROR: could not delete .venv ^(is a program using it?^)
        goto fail
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating the virtual environment...
    "%PYEXE%" %PYARGS% -m venv .venv
    if errorlevel 1 (
        echo ERROR: could not create .venv
        goto fail
    )
)
set "PYTHON=%CD%\.venv\Scripts\python.exe"

echo Updating pip...
"%PYTHON%" -m pip install --upgrade pip
if errorlevel 1 (
    echo ERROR: pip could not be updated. Check your internet connection or proxy.
    goto fail
)
echo.

rem ---------- PyTorch ----------
rem On Windows the PyTorch wheel from PyPI is CPU-only: CUDA builds come from download.pytorch.org
if "%MODE%"=="auto" (
    set "MODE=cpu"
    where nvidia-smi >nul 2>&1 && nvidia-smi -L >nul 2>&1 && set "MODE=gpu"
)
if not defined PAPERVOX_TORCH_INDEX set "PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu128"

if "%MODE%"=="gpu" (
    echo NVIDIA GPU: installing PyTorch with CUDA from %PAPERVOX_TORCH_INDEX%
    call :torch_cuda
rem Already a CUDA build: nothing to do
"%PYTHON%" -c "import sys, torch; sys.exit(0 if torch.version.cuda else 1)" >nul 2>&1 && goto :eof
rem pip keeps an installed CPU build ("torch" is already satisfied): remove it first.
rem If the CUDA install fails, requirements.txt installs the CPU build again.
"%PYTHON%" -m pip uninstall -y torch >nul 2>&1
"%PYTHON%" -m pip install torch --index-url %PAPERVOX_TORCH_INDEX%
if errorlevel 1 (
    echo WARNING: PyTorch with CUDA could not be installed: falling back to the CPU version.
    echo   For an older NVIDIA driver, try: set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126
)
goto :eof

:download_models
    if errorlevel 1 (
        echo WARNING: the model download failed. It will be retried on the first run.
    )
)

rem ---------- check ----------
echo.
"%PYTHON%" -c "import pdf_translate, torch; print('PyTorch', torch.__version__, '- device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
if errorlevel 1 (
    echo ERROR: the installation finished, but pdf_translate could not be loaded.
    goto fail
)

echo.
echo ========================================
echo Done. Put your PDFs in the "pdf" folder and run:
echo   start.bat        ^(Command Prompt^)
echo   .\start.bat      ^(PowerShell^)
echo ========================================
if "%NOPAUSE%"=="0" pause
exit /b 0

:fail
echo.
if "%NOPAUSE%"=="0" pause
exit /b 1

rem ---------- subroutines ----------

:try_py
py -%1 -c "import sys, venv, ensurepip" >nul 2>&1 && set "PYEXE=py" && set "PYARGS=-%1"
goto :eof

:try_cmd
%1 -c "import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PYEXE=%1"
goto :eof

:torch_cuda
rem Already a CUDA build: nothing to do
"%PYTHON%" -c "import sys, torch; sys.exit(0 if torch.version.cuda else 1)" >nul 2>&1 && goto :eof
rem A CPU build is installed: replace it (pip would otherwise keep it, since "torch" is already satisfied)
"%PYTHON%" -c "import torch" >nul 2>&1
if errorlevel 1 (
    "%PYTHON%" -m pip install torch --index-url %PAPERVOX_TORCH_INDEX%
) else (
    "%PYTHON%" -m pip install --force-reinstall --no-deps torch --index-url %PAPERVOX_TORCH_INDEX%
)
if errorlevel 1 (
    echo WARNING: PyTorch with CUDA could not be installed: falling back to the CPU version.
    echo   For an older NVIDIA driver, try: set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126
)
goto :eof

:download_models
"%PYTHON%" -c "import os; from transformers import MarianMTModel, MarianTokenizer; names = {'pt': 'Helsinki-NLP/opus-mt-tc-big-en-pt', 'es': 'Helsinki-NLP/opus-mt-tc-big-en-es', 'fr': 'Helsinki-NLP/opus-mt-tc-big-en-fr'}; keys = dict.fromkeys(k.strip().lower().split('-')[0] for k in os.environ['DLLIST'].split(',') if k.strip()); [(MarianTokenizer.from_pretrained(names[k]), MarianMTModel.from_pretrained(names[k]), print('Downloaded', names[k])) for k in keys]"
goto :eof
