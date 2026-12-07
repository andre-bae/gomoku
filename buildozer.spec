[app]
title = Крестики-нолики (Gomoku)
package.name = gomoku
package.domain = org.andrebae
source.dir = .
source.include_exts = py
source.exclude_dirs = .git, .github, .buildozer, bin, __pycache__, positions
source.exclude_patterns = gomoku_ui.py, gomoku_tests.py, gomoku_analysis_tests.py, arena.py, bench*.py, probe_*.py, check_*.py, dump_log.py, review_game.py, triage_games.py, run_tests_to_file.py, where_we_are.py, make_icon.py
version = 0.1
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/icon.png
requirements = python3, kivy==2.3.2, charset_normalizer==3.3.2
orientation = portrait
fullscreen = 0
android.permissions =
android.archs = arm64-v8a
android.api = 34
android.minapi = 24
android.build_tools_version = 35.0.0
android.ndk = 28c
android.ndk_api = 24
android.accept_sdk_license = True
android.allow_backup = True
p4a.branch = master

[buildozer]
log_level = 2
warn_on_root = 0