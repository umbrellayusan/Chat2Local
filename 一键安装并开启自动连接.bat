@echo off
chcp 65001 >nul
title Chat2Local v1.1.0 一键安装并开启自动连接
echo ================================================================
echo   Chat2Local v1.1.0 - 一键安装并开启无黑框自动连接
echo   (crypto-winter.xyz)
echo ================================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
  where py >nul 2>nul
  if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python 3.10+，请先安装 Python 并勾选 "Add Python to PATH":
    echo        https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
  )
  py -3 "%~dp0server\install_host.py" %*
) else (
  python "%~dp0server\install_host.py" %*
)

echo.
pause
