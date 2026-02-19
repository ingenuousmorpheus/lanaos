@echo off
:: ================================================================
:: lana_lm_start.bat  —  Lana OS Local Model Launcher
:: ================================================================
:: 
:: SETUP: Edit the MODEL_PATH below to point to your GGUF file
:: Then double-click this file to start the local model server
::
:: OpenClaw will automatically connect to it at:
::   http://127.0.0.1:1234/v1
:: ================================================================

title Lana OS - Local Model Server

:: ── EDIT THIS PATH TO YOUR MODEL FILE ──────────────────────────
set MODEL_PATH=C:\models\lana-model.gguf

:: ── OPTIONAL SETTINGS (change if needed) ───────────────────────

:: Port (must match openclaw_lana_config.json base_url)
set PORT=1234

:: GPU layers: 0 = CPU only, -1 = all on GPU, 35 = 35 layers on GPU
set GPU_LAYERS=0

:: Context window size
set CTX_SIZE=4096

:: CPU threads
set THREADS=8

:: ── LAUNCH ─────────────────────────────────────────────────────

echo.
echo   ==========================================
echo   Lana OS - Local Model Server
echo   ==========================================
echo.

:: Check if model file exists
if not exist "%MODEL_PATH%" (
    echo   ERROR: Model file not found!
    echo   %MODEL_PATH%
    echo.
    echo   Edit lana_lm_start.bat and update MODEL_PATH
    echo   to point to your actual .gguf model file.
    echo.
    pause
    exit /b 1
)

:: Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo   ERROR: Python not found in PATH
    echo   Install Python from https://python.org
    echo.
    pause
    exit /b 1
)

:: Check if llama-cpp-python is installed
python -c "import llama_cpp" >nul 2>&1
if errorlevel 1 (
    echo   llama-cpp-python not found. Installing...
    echo.
    pip install llama-cpp-python
    echo.
)

:: Check if lana_lm_server.py is in same folder
if not exist "%~dp0lana_lm_server.py" (
    echo   ERROR: lana_lm_server.py not found
    echo   Make sure lana_lm_server.py is in the same folder as this .bat file
    echo.
    pause
    exit /b 1
)

echo   Model:  %MODEL_PATH%
echo   Port:   %PORT%
echo   GPU:    %GPU_LAYERS% layers
echo.
echo   Starting server... OpenClaw can connect after "Model loaded!" appears
echo.

python "%~dp0lana_lm_server.py" ^
    --model "%MODEL_PATH%" ^
    --port %PORT% ^
    --gpu-layers %GPU_LAYERS% ^
    --ctx-size %CTX_SIZE% ^
    --threads %THREADS%

echo.
echo   Server stopped.
pause
