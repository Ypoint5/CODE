@echo off
setlocal

cd /d "%~dp0"

echo === STU launcher ===

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.11 or newer and retry.
    goto fail_pause
)

python -c "import app, pypdf" >nul 2>nul
if errorlevel 1 (
    echo Installing STU in editable mode...
    python -m pip install -e .
    if errorlevel 1 (
        echo Installation failed.
        goto fail_pause
    )
)

echo Starting STU dashboard...
set "STU_WEB_ARGS="
if "%STU_NO_BROWSER%"=="1" set "STU_WEB_ARGS=%STU_WEB_ARGS% --no-browser"
if "%STU_ONCE%"=="1" set "STU_WEB_ARGS=%STU_WEB_ARGS% --once"
python -m app.web %STU_WEB_ARGS%
set "STU_EXIT_CODE=%ERRORLEVEL%"
echo.

if not "%STU_EXIT_CODE%"=="0" (
    echo STU exited with code %STU_EXIT_CODE%.
    goto exit_pause
)

echo STU finished successfully.
goto exit_pause

:fail_pause
set "STU_EXIT_CODE=1"

:exit_pause
echo.
if not "%STU_NO_PAUSE%"=="1" (
    echo Press any key to exit.
    pause >nul
)

exit /b %STU_EXIT_CODE%
