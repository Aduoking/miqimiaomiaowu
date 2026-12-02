@echo off
rem ============================================================
rem  xiao-nao local build+test (T2): run all three checks
rem    [1] hello.cpp            Windows native compile + run
rem    [2] enable_sm_test.cpp   Windows native compile + run + unit tests
rem    [3] can_frame_cross.cpp  cross compile x86_64-linux-musl (compile only)
rem  Compiler = zig c++ (extracted from pypi wheel 'ziglang')
rem ============================================================
setlocal
cd /d "%~dp0"

set ZIG=%~dp0..\toolchain\py\ziglang\zig.exe
set ZIG_GLOBAL_CACHE_DIR=%~dp0..\toolchain\zig-cache
set ZIG_LOCAL_CACHE_DIR=%~dp0..\toolchain\zig-cache
if not exist out mkdir out

echo [1/3] hello  (x86_64-windows-gnu)
"%ZIG%" c++ -target x86_64-windows-gnu -std=c++20 -O1 -o out\hello.exe hello.cpp
if errorlevel 1 goto :fail
out\hello.exe
if errorlevel 1 goto :fail

echo [2/3] enable_sm_test  (x86_64-windows-gnu)
"%ZIG%" c++ -target x86_64-windows-gnu -std=c++20 -O1 -o out\enable_sm_test.exe enable_sm_test.cpp
if errorlevel 1 goto :fail
out\enable_sm_test.exe
if errorlevel 1 goto :fail

echo [3/3] can_frame_cross  (x86_64-linux-musl, compile only)
"%ZIG%" c++ -target x86_64-linux-musl -std=c++20 -O1 -o out\can_frame can_frame_cross.cpp
if errorlevel 1 goto :fail

echo.
echo ALL PASS
exit /b 0

:fail
echo.
echo BUILD OR TEST FAILED
exit /b 1
