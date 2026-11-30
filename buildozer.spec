[app]
title = Carrom Pool AI Live
package.name = carrompoolailive
package.domain = com.banuja.carrompoolailive
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.include_patterns = board_detector.py,shot_calculator.py,live_overlay.py,sample*.png
version = 2.0

[buildozer]
log_level = 2
requirements = hostpython3==3.11.6,python3==3.11.6,kivy==2.3.0,numpy,pillow,plyer,pyjnius,opencv
android.permissions = SYSTEM_ALERT_WINDOW,FOREGROUND_SERVICE,INTERNET,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.sdk = 33
android.build_tools_version = 33.0.2
orientation = portrait
services = CarromLiveService:live_service.py:sticky
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license_agreements = True
p4a.url = https://github.com/kivy/python-for-android
p4a.branch = master
[buildozer:state]
cache.applibs = .buildozer/cache
