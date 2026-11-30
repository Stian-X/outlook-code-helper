@echo off
chcp 65001 >nul
setlocal
rem 用 pythonw 启动，不出现黑色命令行窗口
rem 如果 pythonw 不在 PATH，先在下面填自己的 pythonw.exe 完整路径
set "PYW="
if exist "%PYW%" goto run
set "PYW=pythonw"
where pythonw >nul 2>&1 || (
  echo 找不到 pythonw，请先安装 Python 并勾选 "Add python.exe to PATH"
  echo 或者编辑本文件，把上面那行 set "PYW=" 改成你的 pythonw.exe 完整路径
  pause
  exit /b 1
)
:run
start "" "%PYW%" "%~dp0main.py"
exit /b 0
