@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo       SMART AMBULANCE - BAN THU NGHIEM
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Khong tim thay Python Launcher. Hay cai Python 3.10+ va chon Add Python to PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Dang tao moi truong Python...
  py -m venv .venv
  if errorlevel 1 goto error
)
call ".venv\Scripts\activate.bat"
echo Dang kiem tra thu vien...
python -m pip install --upgrade pip
if errorlevel 1 goto error
pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Mo trinh duyet tai: http://127.0.0.1:8000
echo Dieu phoi demo: demo-admin-123
echo Tai xe demo:    demo-driver-123
echo Nhan Ctrl+C de dung may chu.
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
goto end
:error
echo.
echo Khong the cai dat hoac khoi dong. Hay kiem tra Python va ket noi Internet.
pause
exit /b 1
:end
pause
endlocal
