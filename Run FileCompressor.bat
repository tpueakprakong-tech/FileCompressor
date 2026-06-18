@echo off
title FileCompressor
cd /d "%~dp0"

REM Find Python
where python >nul 2>nul
if %errorlevel%==0 (
    set PY=python
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        set PY=py
    ) else (
        echo Python is not installed.
        echo Install it from https://www.python.org/downloads/  ^(tick "Add to PATH"^)
        pause
        exit /b 1
    )
)

REM Make sure Pillow is available (needed for image compression)
%PY% -c "import PIL" 2>nul
if %errorlevel% neq 0 (
    echo Installing Pillow (one-time setup)...
    %PY% -m pip install --quiet pillow
)

%PY% compressor.py
if %errorlevel% neq 0 pause
