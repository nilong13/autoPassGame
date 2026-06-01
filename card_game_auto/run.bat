@echo off
cd /d "%~dp0"
powershell -Command "Start-Process python -ArgumentList 'main.py' -Verb RunAs -WorkingDirectory (Get-Location)"
if %errorlevel% equ 0 (
    echo [OK] 已请求管理员权限启动 main.py
) else (
    echo [提示] 直接启动...
    python main.py
)
pause
