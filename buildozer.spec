[app]
title = Carrom Pool AI Live
package.name = carrompoolailive
package.domain = com.banuja.carrompoolailive

source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.include_patterns = board_detector.py,shot_calculator.py,live_overlay.py,sample*.png
version = 2.0
version.regex = __version__ = ['"]([^'"]*)['"]
version.filename = %(source.dir)s/main.py

[buildozer]
log_level = 2
warn_on_root = 1

# LIVE Overlay needs pyjnius + plyer
requirements = python3,kivy==2.3.0,opencv,numpy,pillow,plyer,pyjnius

# PERMISSIONS for LIVE floating overlay
# SYSTEM_ALERT_WINDOW = draw over other apps (mandatory)
# FOREGROUND_SERVICE = keep capture alive
# RECORD_AUDIO is not needed but some MediaProjection implementations ask
android.permissions = SYSTEM_ALERT_WINDOW,FOREGROUND_SERVICE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,POST_NOTIFICATIONS

android.api = 33
android.minapi = 21
android.ndk = 25b
android.sdk = 33

orientation = portrait
fullscreen = 0

# Important for overlay: we need to keep app visible behind
android.manifest.intent_filters =
android.manifest.launch_mode = singleTask

# Foreground Service (optional but helps keep live running when app in background)
services = CarromLiveService:live_service.py:sticky

# Allow drawing over other apps - add to manifest via p4a whitelist
android.features = android.hardware.touchscreen

# Archs - build both for max compatibility, or just arm64 for faster build
android.archs = arm64-v8a, armeabi-v7a

android.logcat_filters = *:S python:D
android.logcat_pid_only = False
android.allow_backup = True
android.accept_sdk_license_agreements = True

# p4a
p4a.url = https://github.com/kivy/python-for-android
p4a.branch = master

# Icon (optional)
# icon.filename = %(source.dir)s/sample1.png

[buildozer:state]
cache.applibs = .buildozer/cache
