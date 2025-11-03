@echo off
echo ========== DNA Sequence Prediction Server Setup ==========

set SCRIPT_DIR=%~dp0
set VENV_PATH=%SCRIPT_DIR%dnabert_env

if exist "%VENV_PATH%" (
    echo Environment already exists. Using existing environment...
    set CREATE_ENV=false
) else (
    set CREATE_ENV=true
)

if "%CREATE_ENV%"=="true" (
    echo Creating new virtual environment with Python 3.12...
    python -m venv "%VENV_PATH%"

    echo Activating virtual environment...
    call "%VENV_PATH%\Scripts\activate.bat"

    echo Installing CPU-only dependencies...
    python -m pip install --upgrade pip
    pip install torch==2.7.0
    pip install transformers==4.51.3 protobuf==6.30.2 einops==0.8.1 accelerate==1.6.0 fastapi==0.115.12 uvicorn==0.34.2 numpy==2.2.5

    echo Creating requirements.txt...
    (
        echo torch==2.6.0+cpu
        echo transformers==4.51.3
        echo protobuf==6.30.2
        echo einops==0.8.1
        echo accelerate==1.6.0
        echo fastapi==0.115.12
        echo uvicorn==0.34.2
        echo numpy==2.2.5
    ) > "%SCRIPT_DIR%\requirements.txt"
) else (
    echo Activating existing virtual environment...
    call "%VENV_PATH%\Scripts\activate.bat"

    echo Ensuring server dependencies are installed...
    python -m pip install --upgrade pip
    pip install -r "%SCRIPT_DIR%\requirements.txt"
)

echo.
echo ========== Starting DNA Sequence Prediction Server ==========
echo API will be available at http://localhost:4000
echo Example usage:
echo curl -X POST http://localhost:4000/predict -H "Content-Type: application/json" -d "{\"sequence\": \"ACGTAGCATCGGATCTATCT\"}"
echo.
echo Press Ctrl+C to stop the server
echo ===========================================================
echo.

cd /d "%SCRIPT_DIR%"
python app.py 