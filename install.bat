@echo off
setlocal EnableDelayedExpansion

:: Pine Lake Tennis Booker - Installer for Windows
:: Sets up Python environment, installs dependencies, and configures scheduled tasks

set "SCRIPT_DIR=%~dp0"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "VENV_DIR=%SCRIPT_DIR%\.venv"
set "PYTHON_SCRIPT=%SCRIPT_DIR%\book_tennis.py"
set "ENV_FILE=%SCRIPT_DIR%\.env"

echo ===================================
echo Pine Lake Tennis Booker - Installer
echo ===================================
echo.

:: --- Check Python ---
set "PYTHON="

:: Try python first, then python3
for %%c in (python python3) do (
    if not defined PYTHON (
        where %%c >nul 2>&1
        if not errorlevel 1 (
            %%c -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
            if not errorlevel 1 (
                set "PYTHON=%%c"
            )
        )
    )
)

if not defined PYTHON (
    echo Error: Python 3.8+ is required but not found.
    echo.
    echo Install from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    echo.
    echo If you already have Python installed, open a new terminal and try again.
    pause
    exit /b 1
)

for /f "tokens=*" %%v in ('%PYTHON% --version 2^>^&1') do echo Found %%v

:: --- Create virtual environment ---
echo.
echo Creating virtual environment...
%PYTHON% -m venv "%VENV_DIR%"
call "%VENV_DIR%\Scripts\activate.bat"
echo Virtual environment created at %VENV_DIR%

:: --- Install dependencies ---
echo.
echo Installing dependencies...
pip install --upgrade pip -q
pip install -r "%SCRIPT_DIR%\requirements.txt" -q
echo Installing Playwright browser...
playwright install chromium
echo Dependencies installed.

:: --- Configure credentials ---
echo.
if exist "%ENV_FILE%" (
    echo Existing .env file found. Skipping credential setup.
    echo Edit %ENV_FILE% to change credentials.
) else (
    echo Setting up credentials...
    set /p "email=Pine Lake login email: "
    set /p "password=Pine Lake login password: "

    (
        echo TENNIS_EMAIL=!email!
        echo TENNIS_PASSWORD=!password!
        echo # TENNIS_COURTS=Indoor1,Indoor2,Indoor3,Indoor4
        echo # TENNIS_TARGET_TIMES=9:15 PM,8:00 PM
        echo # TENNIS_MAX_ADVANCED=2
        echo # TENNIS_MAX_24HOUR=2
    ) > "%ENV_FILE%"
    echo Credentials saved to .env
)

:: --- Set up scheduled tasks ---
echo.
echo Setting up scheduled tasks...
echo.
echo The booker runs at the exact time each slot opens (24 hours before).
echo Enter the time slots you want to book, one per line.
echo Examples: 8:00 PM, 9:15 PM, 6:45 AM
echo.
echo Press Enter on an empty line when done.
echo.

:: Remove any existing pine-lake tasks
for /f "tokens=*" %%t in ('schtasks /query /fo csv /nh 2^>nul ^| findstr /i "PineLakeTennis"') do (
    for /f "tokens=1 delims=," %%n in ("%%t") do (
        set "TASKNAME=%%~n"
        schtasks /delete /tn "!TASKNAME!" /f >nul 2>&1
    )
)

set "SLOT_COUNT=0"

:slot_loop
set "SLOT="
set /p "SLOT=Time slot (or Enter to finish): "
if "!SLOT!"=="" goto :slot_done

set /a SLOT_COUNT+=1

:: Parse time - extract hour, minute, AM/PM
:: Expected format: "H:MM AM" or "H:MM PM"
for /f "tokens=1,2 delims=: " %%a in ("!SLOT!") do (
    set "HOUR=%%a"
    set "MINPART=%%b"
)
:: Extract minute (first 2 chars) and AM/PM
set "MINUTE=!MINPART:~0,2!"
set "AMPM=!SLOT:~-2!"

:: Convert to 24-hour
if /i "!AMPM!"=="PM" (
    if not "!HOUR!"=="12" set /a HOUR=HOUR+12
)
if /i "!AMPM!"=="AM" (
    if "!HOUR!"=="12" set "HOUR=0"
)

:: Pad hour
if !HOUR! lss 10 set "HOUR=0!HOUR!"

set "TASK_TIME=!HOUR!:!MINUTE!"
set "SAFE_NAME=!SLOT: =!"
set "SAFE_NAME=!SAFE_NAME::=!"
set "TASK_NAME=PineLakeTennis-!SAFE_NAME!"

:: Create wrapper script
(
    echo @echo off
    echo cd /d "%SCRIPT_DIR%"
    echo "%VENV_DIR%\Scripts\python.exe" "%PYTHON_SCRIPT%" --waitlist --time "!SLOT!" ^>^> "%SCRIPT_DIR%\booking.log" 2^>^&1
) > "%SCRIPT_DIR%\run-!SAFE_NAME!.bat"

:: Create scheduled task
schtasks /create /tn "!TASK_NAME!" /tr "\"%SCRIPT_DIR%\run-!SAFE_NAME!.bat\"" /sc daily /st !TASK_TIME! /f >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Warning: Could not create task for !SLOT!. Try running as Administrator.
) else (
    echo Created task: !TASK_NAME! ^(daily at !TASK_TIME!^)
)

goto :slot_loop

:slot_done

if !SLOT_COUNT!==0 (
    echo No time slots entered. Skipping task setup.
    echo You can run the script manually:
    echo   %VENV_DIR%\Scripts\python %PYTHON_SCRIPT% --time "9:15 PM"
    echo.
    echo Or re-run this installer to add scheduled tasks.
) else (
    echo.
    echo View tasks:   schtasks /query /fo list /v ^| findstr /i "PineLakeTennis"
    echo Remove all:   for /f "tokens=1 delims=," %%t in ^('schtasks /query /fo csv /nh ^| findstr /i "PineLakeTennis"'^) do schtasks /delete /tn "%%~t" /f
)

echo.
echo ===================================
echo Installation complete!
echo ===================================
echo.
echo Quick start:
echo   # Dry run ^(test without booking^)
echo   %VENV_DIR%\Scripts\python %PYTHON_SCRIPT% --dry-run
echo.
echo   # Book now
echo   %VENV_DIR%\Scripts\python %PYTHON_SCRIPT%
echo.
echo Logs: %SCRIPT_DIR%\booking.log

pause
