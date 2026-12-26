@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Urun Studyosu - H4 (BAT v2)
pushd "%~dp0" || exit /b 1
if not exist "app.py" goto eksik
if not exist "requirements.txt" goto eksik
if not exist "secim\index.html" goto eksik
if not exist ".streamlit\config.toml" goto eksik
if not defined USERPROFILE goto konum
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
rem Store Python, AppData yolunu yonlendirebilir. Profil kokunu kullan.
set "ORTAM=%USERPROFILE%\.UrunStudyosu\H4_venv"
set "PY=%ORTAM%\Scripts\python.exe"

rem Hazir ortamda pip calistirilmaz. Yalnizca yerel kutuphaneler kontrol edilir.
if not exist "%ORTAM%\pyvenv.cfg" goto kurulum
if not exist "%PY%" goto kurulum
"%PY%" -I -B -c "import streamlit, cv2, numpy, PIL.Image, PIL.ImageFont" >nul 2>&1
if not errorlevel 1 goto calistir

:kurulum
echo Urun Studyosu - BAT v2 - Ilk kurulum veya eksik paketler
echo Bu bilgisayara ozel Python ortami: "%ORTAM%"
echo Streamlit, OpenCV, NumPy, Pillow ve bagimliliklari kurulacak.
echo Internet baglantisi ve birkac yuz MB bos disk alani gerekir.
choice /C EH /N /M "Kuruluma izin veriyor musunuz? [E]vet / [H]ayir: "
if not "%ERRORLEVEL%"=="1" goto iptal

rem Uygun bir 64 bit Python ara. Python kendiliginden indirilmez.
set "KONTROL=import sys,struct;sys.exit(0 if sys.version_info[:2]>=(3,10) and struct.calcsize('P')==8 else 1)"
if exist "%ORTAM%\pyvenv.cfg" if exist "%PY%" (
    "%PY%" -I -B -m pip --version >nul 2>&1
    if not errorlevel 1 goto paketler
)
set "KAYNAK=py -3.12"
%KAYNAK% -I -B -c "%KONTROL%" >nul 2>&1
if not errorlevel 1 goto olustur
set "KAYNAK=py -3"
%KAYNAK% -I -B -c "%KONTROL%" >nul 2>&1
if not errorlevel 1 goto olustur
set "KAYNAK=python"
%KAYNAK% -I -B -c "%KONTROL%" >nul 2>&1
if errorlevel 1 goto python_yok

:olustur
echo Yerel sanal ortam hazirlaniyor...
%KAYNAK% -I -B -m venv "%ORTAM%"
if errorlevel 1 goto hata

:paketler
if not exist "%ORTAM%\pyvenv.cfg" goto ortam_yok
if not exist "%PY%" goto ortam_yok
"%PY%" -I -B -c "import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)"
if errorlevel 1 goto ortam_yok
echo Kutuphaneler kuruluyor. Lutfen pencereyi kapatmayin.
"%PY%" -I -B -m pip --isolated --require-virtualenv --disable-pip-version-check --no-cache-dir install --only-binary=:all: -r "requirements.txt"
if errorlevel 1 goto hata
"%PY%" -I -B -m pip --disable-pip-version-check check
if errorlevel 1 goto hata
"%PY%" -I -B -c "import streamlit, cv2, numpy, PIL.Image, PIL.ImageFont"
if errorlevel 1 goto hata

:calistir
echo Urun Studyosu aciliyor. Bu pencereyi acik tutun.
echo Tarayici acilmazsa asagida gorunen yerel adresi acin.
echo Uygulamayi durdurmak icin bu pencerede Ctrl+C kullanin.
"%PY%" -B -m streamlit run "app.py" --server.address=127.0.0.1 --server.headless=false --browser.gatherUsageStats=false --server.fileWatcherType=none
if errorlevel 1 goto hata
:iptal
popd
exit /b 0

:eksik
echo Dosyalar eksik. ZIP'in tamamini ayiklayin ve baslat.bat dosyasini klasorunde tutun.
goto dur
:ortam_yok
echo Sanal ortam baslatilamadi. Beklenen Python yolu:
echo "%PY%"
echo Lutfen bu pencerenin ekran goruntusunu saklayin.
goto dur
:konum
echo Windows kullanici klasoru bulunamadi. Windows kullanici profilini kontrol edin.
goto dur
:python_yok
echo Python 3.10 veya daha yeni bir 64 bit Python bulunamadi.
echo Python 3.12 x64 onerilir. Kurulumdan sonra baslat.bat dosyasini tekrar acin.
goto dur
:hata
echo Islem tamamlanamadi. Yukaridaki hata mesajini kontrol edin.
echo Kurulumda internet baglantisini ve Python surumunu kontrol edin.
:dur
pause
popd
exit /b 1
