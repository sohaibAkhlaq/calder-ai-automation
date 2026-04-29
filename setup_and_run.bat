@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"
set "APP_NAME=Calder AI Automation System"
set "PORT=8000"
set "PYTHON_CMD="
set "CALDER_DISABLE_EMBEDDINGS=false"
set "RUNTIME_DISABLE_EMBEDDINGS=false"

echo ============================================================
echo   %APP_NAME% - Windows Auto Setup
echo ============================================================
echo.

call :find_python
if errorlevel 1 exit /b 1

echo Using Python command: %PYTHON_CMD%
%PYTHON_CMD% -c "import sys; print('Python', sys.version)"
%PYTHON_CMD% -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)"
if errorlevel 1 (
  echo.
  echo ERROR: Python 3.11 is required for the pinned torch==2.1.0 dependency.
  echo Install Python 3.11 from https://www.python.org/downloads/ and rerun this script.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment in .venv ...
  %PYTHON_CMD% -m venv .venv
  if errorlevel 1 (
    echo ERROR: Could not create virtual environment.
    exit /b 1
  )
) else (
  echo Virtual environment already exists.
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 (
  echo ERROR: Could not activate virtual environment.
  exit /b 1
)

echo Upgrading pip, setuptools, and wheel ...
python -m pip install --upgrade pip setuptools wheel
if errorlevel 1 exit /b 1

echo Installing CPU PyTorch first for a smaller, reliable setup ...
call :retry "python -m pip install torch==2.1.0 --index-url https://download.pytorch.org/whl/cpu" 3
if errorlevel 1 exit /b 1

echo Installing project dependencies ...
call :retry "python -m pip install -r backend\requirements.txt" 3
if errorlevel 1 exit /b 1

echo Downloading NLTK data ...
python -c "import nltk; [nltk.download(pkg, quiet=True) for pkg in ('punkt','stopwords','vader_lexicon')]; print('NLTK data ready')"
if errorlevel 1 exit /b 1

echo Checking optional spaCy model ...
python -c "import importlib.util, subprocess, sys; spec=importlib.util.find_spec('spacy'); print('spaCy not installed; skipping optional model download') if spec is None else subprocess.call([sys.executable, '-m', 'spacy', 'download', 'en_core_web_sm'])"

echo Prewarming sentence-transformers model ...
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2'); print('Sentence transformer model ready')"
if errorlevel 1 (
  echo WARNING: Model download failed. The app will use the built-in fallback classifier for this run.
  set "RUNTIME_DISABLE_EMBEDDINGS=true"
)

echo Initializing and seeding SQLite database ...
set "CALDER_DISABLE_EMBEDDINGS=%RUNTIME_DISABLE_EMBEDDINGS%"
python -m backend.seed_data --reset
if errorlevel 1 exit /b 1

echo Running automated test suite ...
set "CALDER_DISABLE_EMBEDDINGS=true"
set "CALDER_SKIP_SCREENSHOTS=true"
python tests\test_comprehensive.py
if errorlevel 1 (
  echo ERROR: Tests failed. Run fix_everything.bat or inspect the message above.
  exit /b 1
)

set "CALDER_DISABLE_EMBEDDINGS=%RUNTIME_DISABLE_EMBEDDINGS%"
set "PORT_FOUND="
for %%P in (8000 8001 8002 8003 8004 8005 8006 8007 8008 8009) do (
  if not defined PORT_FOUND (
    netstat -ano | findstr /R /C:":%%P .*LISTENING" >nul
    if errorlevel 1 (
      set "PORT=%%P"
      set "PORT_FOUND=1"
    )
  )
)

echo.
echo Setup complete.
echo Starting server at http://127.0.0.1:%PORT%
echo A new terminal window will stay open for the FastAPI server.
echo.

start "Calder AI Server" /D "%CD%" cmd /k "call .venv\Scripts\activate.bat && set CALDER_DISABLE_EMBEDDINGS=%CALDER_DISABLE_EMBEDDINGS%&& python -m uvicorn backend.main:app --host 127.0.0.1 --port %PORT%"
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:%PORT%"

echo Browser opened. Keep the server window running while using the app.
exit /b 0

:find_python
py -3.11 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_CMD=py -3.11"
  exit /b 0
)

for /f "delims=" %%P in ('where python 2^>nul') do (
  "%%P" -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)" >nul 2>nul
  if not errorlevel 1 (
    set "PYTHON_CMD="%%P""
    exit /b 0
  )
)

if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
  set "PYTHON_CMD="%LocalAppData%\Programs\Python\Python311\python.exe""
  exit /b 0
)

if exist "%ProgramFiles%\Python311\python.exe" (
  set "PYTHON_CMD="%ProgramFiles%\Python311\python.exe""
  exit /b 0
)

echo ERROR: Python was not found.
echo.
echo Windows found no usable Python 3.11 interpreter.
echo Run this command, close and reopen VS Code, then rerun setup_and_run.bat:
echo.
echo winget install --id Python.Python.3.11 -e --source winget --accept-package-agreements --accept-source-agreements
echo.
exit /b 1

:retry
set "RETRY_CMD=%~1"
set "MAX_TRIES=%~2"
set /a TRY_COUNT=1

:retry_loop
echo Attempt !TRY_COUNT!/!MAX_TRIES!: !RETRY_CMD!
cmd /c "!RETRY_CMD!"
if not errorlevel 1 exit /b 0

if !TRY_COUNT! GEQ !MAX_TRIES! (
  echo ERROR: Command failed after !MAX_TRIES! attempts.
  exit /b 1
)

set /a TRY_COUNT+=1
echo Retrying in 5 seconds ...
timeout /t 5 /nobreak >nul
goto retry_loop
