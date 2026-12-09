@echo off
REM Windows 下没有 make 时用这个，等价于 Makefile 的目标
setlocal

if "%1"=="" goto help
if "%1"=="test" goto test
if "%1"=="check" goto check
if "%1"=="version" goto version
if "%1"=="clean" goto clean
goto help

:test
python -m unittest discover -s tests -v
goto end

:check
python -m boarddoctor doctor
goto end

:version
python -m boarddoctor --version
goto end

:clean
python -c "import shutil,pathlib;[shutil.rmtree(p,ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
goto end

:help
echo 用法: make.bat [test^|check^|version^|clean]
goto end

:end
endlocal
