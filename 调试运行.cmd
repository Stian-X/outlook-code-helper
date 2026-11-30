@echo off
chcp 65001 >nul
setlocal
rem 带命令行窗口运行，方便看报错。可加参数：--check / --demo
rem 如果 python 不在 PATH，先在下面填自己的 python.exe 完整路径
set "PY="
if exist "%PY%" goto run
set "PY=python"
where python >nul 2>&1 || (
  echo 找不到 python，请先安装 Python 并勾选 "Add python.exe to PATH"
  echo 或者编辑本文件，把上面那行 set "PY=" 改成你的 python.exe 完整路径
  pause
  exit /b 1
)
:run
"%PY%" "%~dp0main.py" %*
echo.
echo ---------- 程序已结束 ----------
pause
