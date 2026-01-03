@echo off
REM Quick setup script for local development (Windows)

echo.
echo 🚀 Genuity Data Copilot - Local Setup
echo ======================================
echo.

REM Check if .env exists
if not exist .env (
    echo 📋 Creating .env file from template...
    copy .env.example .env
    echo ⚠️  Please edit .env and add your GENUITY_LICENSE_KEY!
    echo.
)

REM Create data directory
echo 📁 Creating local data directory...
mkdir data\datasets 2>nul
mkdir data\generators 2>nul
mkdir data\models 2>nul
mkdir data\visualizations 2>nul
echo ✅ Created .\data\ with subdirectories
echo.

REM Install common library
echo 📦 Installing common library...
cd libs\common
pip install -e . >nul 2>&1
cd ..\..
echo ✅ Common library installed
echo.

REM Check genuity
python -c "import genuity" >nul 2>&1
if errorlevel 1 (
    echo ⚠️  Genuity library not found!
    echo Please install: pip install genuity
    echo.
) else (
    echo ✅ Genuity library found
    echo.
)

echo 🎉 Setup complete!
echo.
echo Next steps:
echo 1. Edit .env and set GENUITY_LICENSE_KEY
echo 2. Choose a service to run:
echo    cd services\ingestion
echo    pip install -r requirements.txt
echo    uvicorn src.app.main:app --port 8001 --reload
echo.
echo 3. Open http://localhost:8001/docs to test!
echo.
pause
