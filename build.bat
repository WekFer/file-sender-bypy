@echo off
setlocal

cd /d "%~dp0"

echo ========================================
echo File Sender ByPy - Build Script
echo ========================================
echo.

echo [1/3] Cleaning old build...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
echo   Done
echo.

echo [2/3] Building with PyInstaller...
call uv run pyinstaller main.spec
if errorlevel 1 (
    echo   Build failed!
    pause
    exit /b 1
)
echo   Done
echo.

echo [3/3] Copying static files...
set "target=dist\file_sender_bypy\static"
if not exist "%target%" mkdir "%target%"
xcopy /y /q "src\static\*" "%target%\"
echo   Done
echo.

echo ========================================
echo Build successful!
echo Output: dist\file_sender_bypy\
echo ========================================
pause