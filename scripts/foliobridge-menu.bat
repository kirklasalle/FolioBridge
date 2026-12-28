@echo off
setlocal EnableExtensions
title FolioBridge — Local-First AI Project Manager Launcher

set "REPO_DIR=%~dp0.."
set "PYTHONPATH=%REPO_DIR%\src"
set "PORT=8765"

if "%FOLIOBRIDGE_PYTHON%"=="" (
  where python >nul 2>&1
  if errorlevel 1 (
    echo [ERROR] Python 3.11+ was not found on PATH. Set FOLIOBRIDGE_PYTHON or install Python 3.11+.
    pause
    exit /b 1
  )
  set "FOLIOBRIDGE_PYTHON=python"
)

:MENU
cls
echo ====================================================================
echo   FolioBridge — Local-First AI Project Manager ^& Control Center
echo   Zero Pip Deps  ^|  Zero-VRAM UKS  ^|  Loopback Sovereignty
echo ====================================================================
echo.
echo   [1] Initialize 5-Repo Demo Portfolio (instant, ^< 2s)
echo   [2] Check 4-Tier AI Engines (Grounded / llama.cpp / Ollama / BYOK)
echo   [3] Run Deterministic Preflight ^& Sixth-Law DLP Gate
echo   [4] Launch Control Center (http://127.0.0.1:%PORT%/) + Open Browser
echo   [5] Launch Executive Overview (http://127.0.0.1:%PORT%/overview/)
echo   [6] Generate Standalone Printable HTML Project Report
echo   [7] Probe Host Silicon ^& Local LLM Tier (--markdown)
echo   [8] Start Native MCP 2025-11-25 Stdio Server
echo   [0] Exit
echo.
set /p "CHOICE=Select an option [0-8]: "

if "%CHOICE%"=="1" goto DO_DEMO
if "%CHOICE%"=="2" goto DO_ENGINES
if "%CHOICE%"=="3" goto DO_PREFLIGHT
if "%CHOICE%"=="4" goto DO_SERVE_CONTROL
if "%CHOICE%"=="5" goto DO_SERVE_OVERVIEW
if "%CHOICE%"=="6" goto DO_REPORT
if "%CHOICE%"=="7" goto DO_PROBE
if "%CHOICE%"=="8" goto DO_MCP
if "%CHOICE%"=="0" exit /b 0
goto MENU

:DO_DEMO
echo.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge demo
pause
goto MENU

:DO_ENGINES
echo.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge engines
pause
goto MENU

:DO_PREFLIGHT
echo.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge preflight
pause
goto MENU

:DO_SERVE_CONTROL
echo.
echo Starting FolioBridge Control Center on http://127.0.0.1:%PORT%/ ...
echo Press Ctrl+C to stop the server and return to menu.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge serve --host 127.0.0.1 --port %PORT% --open
pause
goto MENU

:DO_SERVE_OVERVIEW
echo.
echo Starting FolioBridge Executive Overview on http://127.0.0.1:%PORT%/overview/ ...
echo Press Ctrl+C to stop the server and return to menu.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge serve --host 127.0.0.1 --port %PORT% --open --overview
pause
goto MENU

:DO_REPORT
echo.
set "OUT_FILE=%CD%\FolioBridge_Project_Report.html"
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge report --out "%OUT_FILE%"
if not errorlevel 1 (
  echo Opening "%OUT_FILE%"...
  start "" "%OUT_FILE%"
)
pause
goto MENU

:DO_PROBE
echo.
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge probe --markdown
pause
goto MENU

:DO_MCP
echo.
echo Running FolioBridge MCP 2025-11-25 stdio server (Ctrl+C to stop)...
"%FOLIOBRIDGE_PYTHON%" -B -m foliobridge mcp
pause
goto MENU
