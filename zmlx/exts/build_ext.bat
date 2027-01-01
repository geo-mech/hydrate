@echo off
setlocal enabledelayedexpansion
REM ============================================================
REM  Build an extension kernel library: build_ext.bat [name]
REM
REM  Compiles <name>.cpp next to this script into <name>.dll with the same
REM  pinned v142 (MSVC 14.29) toolset and flags as build.bat (zml.dll).
REM  The name is required: build_ext.bat <name>.
REM
REM  An extension source is self-contained (it includes the zml export
REM  headers it needs) and keeps its own ZML_APP_STATES, so Python loads it
REM  through a separate DllCore. Exports that belong to the core data model go
REM  into zml.dll (zml/dll_exports/zml.h) instead; use this script only for an
REM  extension that is loaded optionally.
REM ============================================================

if "%~1"=="" (
    echo [ERROR] Usage: build_ext.bat ^<name^>  (compiles ^<name^>.cpp into ^<name^>.dll)
    exit /b 2
)
set "NAME=%~1"
cd /d "%~dp0"

set "TMPDIR=%TEMP%\zml_build\%NAME%"
if not exist "%TMPDIR%" mkdir "%TMPDIR%"

REM ---------- Toolset: v142 / 14.29 ----------
if not "%VCToolsVersion:~0,5%"=="14.29" (
    echo [1/4] Locating Visual Studio with the v142 toolset ...
    set "VCVARS_FOUND="

    if exist "%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" (
        for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -property installationPath`) do (
            set "VS_PATH=%%i"
        )
        if defined VS_PATH (
            if exist "!VS_PATH!\VC\Auxiliary\Build\vcvars64.bat" (
                set "VCVARS_FOUND=!VS_PATH!\VC\Auxiliary\Build\vcvars64.bat"
                echo   VS: !VS_PATH!
            )
        )
    )

    if not defined VCVARS_FOUND (
        for %%d in (
            "2026" "18"
            "2022" "17"
            "2019" "16"
        ) do (
            if not defined VCVARS_FOUND (
                for %%e in (Enterprise Professional Community BuildTools) do (
                    set "VS_PATH=C:\Program Files\Microsoft Visual Studio\%%~d\%%~e"
                    if exist "!VS_PATH!\VC\Auxiliary\Build\vcvars64.bat" (
                        set "VCVARS_FOUND=!VS_PATH!\VC\Auxiliary\Build\vcvars64.bat"
                        echo   VS: !VS_PATH!
                    )
                )
            )
        )
    )

    if defined VCVARS_FOUND (
        echo   Setting up v142 environment ...
        call "!VCVARS_FOUND!" -vcvars_ver=14.29 >nul 2>&1
        if errorlevel 1 (
            echo   [ERROR] Failed to initialize the v142 environment
            exit /b 1
        )
    ) else (
        echo   [ERROR] Visual Studio 2019/2022/2026 not found
        exit /b 1
    )
) else (
    echo [1/4] v142 toolset already active ^(!VCToolsVersion!^)
)

if not "%VCToolsVersion:~0,5%"=="14.29" (
    echo   [ERROR] v142 toolset not available ^(VCToolsVersion=!VCToolsVersion!^)
    exit /b 1
)

echo [2/4] Checking paths ...

set "BOOST_DIR=D:\boost_1_83_0"
set "EIGEN_DIR=D:\eigen-5.0.0"
if not exist "%BOOST_DIR%" set "BOOST_DIR=C:\Users\zhaob\Documents\boost_1_83_0"
if not exist "%BOOST_DIR%" (
    echo   [ERROR] Boost not found
    exit /b 1
)
if not exist "%EIGEN_DIR%" (
    echo   [ERROR] Eigen not found: %EIGEN_DIR%
    exit /b 1
)
set "BOOST_LIB=%BOOST_DIR%\stage\lib"

set CXXFLAGS=/std:c++17 /O2 /GL /fp:fast /Oi /Ot /Oy /nologo /EHsc /MD /arch:AVX2 ^
 /D NDEBUG /D BOOST_ALL_NO_LIB /D ZML_PARALLEL_IMPL=2
set INCLUDES=/I "..\..\..\..\cpp\include" /I "..\..\..\.." /I "%BOOST_DIR%" /I "%EIGEN_DIR%"
set LDFLAGS=/LD /link /LTCG /LIBPATH:"%BOOST_LIB%"
set TMPFLAGS=/Fo"%TMPDIR%\\"

set BOOST_LIBS=^
 libboost_serialization-vc142-mt-x64-1_83.lib ^
 libboost_filesystem-vc142-mt-x64-1_83.lib ^
 libboost_nowide-vc142-mt-x64-1_83.lib ^
 libboost_thread-vc142-mt-x64-1_83.lib ^
 libboost_timer-vc142-mt-x64-1_83.lib ^
 libboost_system-vc142-mt-x64-1_83.lib ^
 libboost_chrono-vc142-mt-x64-1_83.lib

if not exist "%NAME%.cpp" (
    echo   [ERROR] Source not found: %NAME%.cpp
    exit /b 1
)

echo [3/4] Building %NAME%.dll ...
cl %CXXFLAGS% %TMPFLAGS% %INCLUDES% "%NAME%.cpp" %LDFLAGS% %BOOST_LIBS% /out:%NAME%.dll

if %ERRORLEVEL% EQU 0 (
    echo [4/4] Done
    echo   %NAME%.dll [OK]
) else (
    echo [4/4] Failed
    echo   Error code: %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)

endlocal
