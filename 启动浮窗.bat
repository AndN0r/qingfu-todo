@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo.
    echo [提示] 未检测到 Python 环境。
    echo 请前往 https://www.python.org/downloads/ 下载安装 Python 3，
    echo 安装时务必勾选底部的 "Add Python to PATH"！
    echo.
    pause
    exit /b 1
)

python -c "import webview, pystray, PIL" >nul 2>nul
if %errorlevel% neq 0 (
    echo.
    echo [首次运行] 正在安装运行依赖（仅需一次）...
    echo 如果下载较慢，可按 Ctrl+C 取消后手动运行：
    echo   pip install -r requirements.txt
    echo.
    python -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [安装失败] 请尝试使用国内镜像手动安装：
        echo   pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        echo.
        pause
        exit /b 1
    )
)

where pythonw >nul 2>nul
if %errorlevel% equ 0 (
    start "" pythonw "app.py"
) else (
    start "" python "app.py"
)
exit /b 0