@echo off
cd /d "%~dp0"
chcp 65001 >nul
echo 正在启动校园课程智能问答系统...
echo 访问地址: http://127.0.0.1:8000
python -m tools.start_project
pause
