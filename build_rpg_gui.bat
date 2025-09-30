@echo off
echo ========================================
echo   Text-Based RPG GUI - Build Script
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python from https://python.org
    pause
    exit /b 1
)

echo Python found!
echo.

REM Install PyInstaller if not already installed
echo Installing/updating PyInstaller...
pip install --upgrade pyinstaller

echo.
echo Building executable...
echo This may take a few minutes...
echo.

REM Create the executable with GUI mode enabled
python -m PyInstaller --onefile --windowed --name "TextRPG_GUI" "TextBase RPG.py"

REM Check if build was successful
if exist "dist\TextRPG_GUI.exe" (
    echo.
    echo ========================================
    echo          BUILD SUCCESSFUL!
    echo ========================================
    echo.
    echo Your RPG game executable has been created!
    echo Location: dist\TextRPG_GUI.exe
    echo.
    echo The executable automatically starts in GUI mode.
    echo You can now:
    echo 1. Run the game by double-clicking TextRPG_GUI.exe
    echo 2. Share the exe file with friends
    echo 3. Move it to any Windows computer
    echo.
    echo The executable is completely standalone!
    echo.
    
    REM Copy the exe to desktop for easy access
    if exist "dist\TextRPG_GUI.exe" (
        copy "dist\TextRPG_GUI.exe" "%USERPROFILE%\Desktop\" >nul 2>&1
        if errorlevel 0 (
            echo A copy has been placed on your Desktop for convenience!
            echo.
        )
    )
    
) else (
    echo.
    echo ========================================
    echo          BUILD FAILED
    echo ========================================
    echo.
    echo Something went wrong during the build process.
    echo Please check the error messages above.
    echo.
    echo Common issues:
    echo - Make sure "TextBase RPG.py" is in the same folder
    echo - Check that you have write permissions
    echo - Try running as administrator
    echo.
)

echo Press any key to exit...
pause >nul