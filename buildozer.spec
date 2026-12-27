[app]

# Name shown under the icon on the phone
title = Winding Logger

# Together these make the app's ID: org.pradeepworkshop.windinglogger
# The ID can NOT be changed after the first Play Store upload.
package.name = windinglogger
package.domain = org.pradeepworkshop

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
source.exclude_dirs = bin, .buildozer, __pycache__

# Increase this every time you install a new version over an old one (1.0 -> 1.1 ...)
version = 1.0

# Only Kivy is needed; sqlite3 comes with Python.
requirements = python3,kivy,sqlite3

orientation = portrait
fullscreen = 0

# Optional: put a square 512x512 icon.png in this folder and remove the "#"
#icon.filename = %(source.dir)s/icon.png

# No special permissions: the database lives in the app's own private folder.
android.permissions =

# API 34 matches the pinned, well-tested toolchain below (fine for your own phones).
# Before uploading to Google Play, this must become 36 with a newer toolchain.
android.api = 34
android.ndk = 25b
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.skip_update = True
# Play Store wants an .aab bundle for release; debug builds give an .apk for your phone.
android.release_artifact = aab
android.debug_artifact = apk

# Pin python-for-android to a well-tested release (the newest one builds
# Python 3.14, which currently fails with this setup).
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
