@echo off
REM Double-click launcher for Industry-Based PPI Dashboard
REM Do NOT close the console window - it runs the server

cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)

if not exist "data\catalog.json" (
    echo Catalog not found. Building now - takes about 40 seconds...
    python build_catalog.py
    if errorlevel 1 (
        echo.
        echo Catalog build failed. Check FRED_API_KEY in .env
        pause
        exit /b 1
    )
)

if not exist "data\observations.pkl" (
    echo Bulk observations not found. Downloading from BLS - takes about 5 seconds...
    python build_observations.py
    if errorlevel 1 (
        echo.
        echo Bulk download failed. Table mode will be unavailable.
        echo You can still use Overview and Detail modes.
        echo.
    )
)

streamlit run app.py
