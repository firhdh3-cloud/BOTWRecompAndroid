#!/usr/bin/env python3
"""Static contract checks for the independent Android performance trace."""
from pathlib import Path

ANDROID = Path("runtime/platform/android.c").read_text()
PLATFORM = Path("runtime/platform.h").read_text()
EXEC = Path("runtime/nvn/vulkan/exec.c").read_text()
JAVA = Path("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java").read_text()
LAUNCHER = Path("runtime/ui/launcher.mm").read_text()
SETTINGS = Path("runtime/settings.c").read_text()
I18N = Path("runtime/ui/i18n_ar_extra.inc").read_text()

for token in (
    "void android_perf_file(bool on)",
    'log_java("openPerfLog", "(Z)I", first)',
    "PERF_QUEUE_CAP 1024",
    "pthread_mutex_trylock(&g_perf_q_lock)",
    "perf_write_frame",
    "perf_write_system",
    "perf_event_line(line)",
    "nativePerfLogSync",
    "blocked_or_scheduler_gap",
    "gpu_time_high",
    "game_thread_work_high",
    "render_thread_work_high",
    "unresolved_frame_drop",
    "dropped_records",
):
    assert token in ANDROID, f"Android performance trace missing: {token}"

assert "plat_perf_frame(" in PLATFORM
assert EXEC.count("plat_perf_frame(") >= 2, "normal frames and long hitches must be traced"
assert "nativePerfLogSync();" in JAVA and "openPerfLog(boolean first)" in JAVA
assert "closePerfLog()" in JAVA and "PERF_PREVIOUS" in JAVA
assert 'opt_toggle("Save full performance diagnostics", &g_settings.perf_file' in LAUNCHER
assert 'else if (!strcmp(key, "perf_file"))' in SETTINGS
assert "perf_file = %d" in SETTINGS
assert "حفظ تشخيص الأداء الكامل" in I18N
assert "botwrecomp-performance.csv" in LAUNCHER
assert "g_settings.perf_file && !folder.empty()" in LAUNCHER
assert "g_settings.perf_file && has_folder" in LAUNCHER
assert "اختر مجلداً لبدء حفظ تشخيص الأداء." in I18N
assert "strong_component_signal" in ANDROID
assert "correlation_only" in ANDROID
assert "long_hitch_unresolved" in ANDROID

print("independent Android performance trace contract passed")
