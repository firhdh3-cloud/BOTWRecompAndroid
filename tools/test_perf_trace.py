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
    "Recheck under the lock so a late producer cannot leave stale rows",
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

# Feedback copies for multiple render targets in one draw share one pass break
# and one dependency instead of serializing a full barrier per attachment.
feedback = EXEC.split("static void resolve_feedback(Prog **ppr, uint32_t draw_written)", 1)[1].split(
    "// ================================================================== resource binding", 1
)[0]
assert "struct FeedbackCopy pending[4];" in feedback
assert "pending[pending_n++] = (struct FeedbackCopy){t, src, dst};" in feedback
batch = feedback.split("if (pending_n)", 1)[1]
assert "VkImageMemoryBarrier2 barriers[8];" in batch
assert "VK_PIPELINE_STAGE_2_TRANSFER_BIT" in batch
assert "VK_ACCESS_2_TRANSFER_READ_BIT" in batch
assert "VK_ACCESS_2_TRANSFER_WRITE_BIT" in batch
assert "vkCmdPipelineBarrier2(cb, &feedback_di);" in batch
assert "vk_full_barrier(cb);" not in batch
assert "vkCmdCopyImage(cb, src->image" in batch
assert "for (int i = 0; i < pending_n; i++)" in batch

# The settings/render caller must only signal the writer; SAF I/O can block on Android providers.
toggle = ANDROID.split("void android_perf_file(bool on)", 1)[1].split(
    "JNIEXPORT void JNICALL Java_com_botwrecompandroid_BOTWRecompAndroidActivity_nativePerfLogSync", 1
)[0]
assert "pthread_mutex_lock(&g_perf_file_lock)" not in toggle
assert "perf_open_locked()" not in toggle and "perf_close_locked()" not in toggle
assert "perf_writer_loop" in ANDROID and "perf_drain_locked();" in ANDROID
assert "perf_write_system(g_perf_file);" in toggle or "perf_write_system(g_perf_file);" in ANDROID

# System rows have 13 empty frame/evidence columns before rss_mb; include the
# delimiter that starts rss_mb so the CSV header and every row stay aligned.
system_writer = ANDROID.split("static void perf_write_system(FILE *f)", 1)[1].split("static bool perf_open_locked", 1)[0]
assert "perf_blank(f, 14);" in system_writer
assert "perf_queue_clear();" in ANDROID
assert "g_perf_reopen_requested" in ANDROID
assert "if (reopen && g_perf_file) perf_reopen_locked()" in ANDROID
assert "if (on && was) g_perf_reopen_requested = true" in ANDROID

print("independent Android performance trace contract passed")
