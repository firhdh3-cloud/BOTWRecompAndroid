from pathlib import Path

root = Path(__file__).resolve().parents[1]
audio = (root / "runtime/services/audio.c").read_text()
device = (root / "runtime/nvn/vulkan/device.c").read_text()
header = (root / "runtime/services/audio_recovery.h").read_text()

checks = {
    "Android-only recovery integration": "#ifdef __ANDROID__\nstatic AudioRecoverySignals g_audio_sig;" in audio,
    "background and foreground signal wiring": "audio_on_background(true)" in device and "audio_on_background(false)" in device,
    "device removal event wiring": "SDL_EVENT_AUDIO_DEVICE_REMOVED" in device and "audio_on_device_removed()" in device,
    "both SDL output paths recover": audio.count("audio_recovery_step(&rec") == 2,
    "SDL reopen is serialized": "pthread_mutex_lock(&g_audio_sdl_lock)" in audio and "pthread_mutex_unlock(&g_audio_sdl_lock)" in audio,
    "recovery has a runtime kill switch": '"LARECOMP_AUDIO_RECOVERY"' in audio and "audio_recovery_env_disabled" in header,
    "healthy playback fast path avoids clock reads": "&& *pst && !d->stalled" in audio and "return;" in audio[audio.index("&& *pst && !d->stalled"):audio.index("&& *pst && !d->stalled") + 180],
    "reopen backoff and resume grace are bounded": "AUDIO_RECOVERY_RETRY_COOLDOWN_NS" in header and "AUDIO_RECOVERY_RESUME_GRACE_NS" in header,
}

failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(f"{'PASS' if ok else 'FAIL'}: {name}")
if failed:
    raise SystemExit(f"{len(failed)} audio recovery integration check(s) failed")
print(f"All {len(checks)} audio recovery integration checks passed.")
