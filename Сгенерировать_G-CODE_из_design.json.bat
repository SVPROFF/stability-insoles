@echo off
chcp 65001 >nul
title Стабильность — Автоматическая нарезка G-code (OrcaSlicer Headless)
cd /d "%~dp0"

echo =====================================================================
echo    ГЕНЕРАТОР G-CODE ДЛЯ ПЕЧАТИ ОРТОПЕДИЧЕСКИХ СТЕЛЕК (TPU)
echo =====================================================================
echo.

set DESIGN_FILE=%1

if "%DESIGN_FILE%"=="" (
    if exist "design.json" (
        set DESIGN_FILE=design.json
    ) else (
        echo [!] Файл design.json не найден в текущей папке.
        echo Пожалуйста, перетащите файл .json на этот bat-файл или
        echo сохраните design.json из веб-конфигуратора в эту папку.
        echo.
        pause
        exit /b 1
    )
)

echo [1/3] Проверка входного файла: %DESIGN_FILE%
if not exist "%DESIGN_FILE%" (
    echo ОШИБКА: Файл %DESIGN_FILE% не существует!
    pause
    exit /b 1
)

echo [2/3] Валидация геометрической модели и ортопедических параметров...
InsoleForge.Cli.exe validate "%DESIGN_FILE%"
if errorlevel 1 (
    echo.
    echo [!] Обнаружены нарушения печатопригодности. Экспорт отменен.
    pause
    exit /b 1
)

echo.
echo [3/3] Экспорт STL и прямая нарезка G-code через OrcaSlicer...
if not exist "GCODE_OUTPUT" mkdir "GCODE_OUTPUT"

InsoleForge.Cli.exe export-stl "%DESIGN_FILE%" "GCODE_OUTPUT\insole_model.stl"
InsoleForge.Cli.exe slice "%DESIGN_FILE%" "GCODE_OUTPUT"

if errorlevel 1 (
    echo.
    echo [!] Ошибка нарезки: проверьте установку OrcaSlicer на компьютере.
) else (
    echo.
    echo =====================================================================
    echo   [УСПЕХ] ФАЙЛЫ ДЛЯ ПЕЧАТИ ГОТОВЫ:
    echo   - STL модель: GCODE_OUTPUT\insole_model.stl
    echo   - G-code для 3D-принтера: GCODE_OUTPUT\plate_1.gcode
    echo =====================================================================
)

echo.
pause
