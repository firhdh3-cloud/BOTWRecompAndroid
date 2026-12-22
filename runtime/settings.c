#include "settings.h"

#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hle.h"
#include "input_bind.h"
#ifdef __ANDROID__
#include <SDL3/SDL.h>
#include <sys/system_properties.h>
#endif

#define SETTINGS_FILE settings_file()

// LARECOMP_SETTINGS=<path>: another settings file (test runs never touch the player's larecomp.ini)
const char *settings_file(void) {
    const char *e = getenv("LARECOMP_SETTINGS");
    if (e && *e) return e;
    static int moved;  // (the project's former name: the player's settings carry over, once)
    if (!moved) {
        moved = 1;
        FILE *f = fopen("botwrecompandroid.ini", "rb");
        if (f) fclose(f);
        else rename("botwrecomp.ini", "botwrecompandroid.ini");
    }
    return "botwrecompandroid.ini";
}

Settings g_settings = {
    .aspect = ASPECT_UNLOCKED,
    .center_world_map = false,
    .fullscreen = false,
    .color_saturation = 1.0f, .color_contrast = 1.0f, .color_brightness = 1.0f,
    .volume = 1.0f,
    .music_volume = 100,
    .effects_volume = 100,
    .reverb = true,
    .movie_audio = true,
    .motion = true,
    .pad_gyro_axes_rev = PAD_GYRO_AXES_REV,
    .shadows = true,
    .bloom = true,
    .depth_of_field = true,
    .ambient_occlusion = true,
    .local_lights = true,
    .light_shafts = true,
    .grass = true,
    .dyn_min = 85, // (Adreno 710 target: keep Dynamic at >=918 lines on a 1080-line output)
    .coop_port = 47000,
    .coop_enemyhp = 50,
#ifdef __ANDROID__
    .show_fps = true,  // (the performance overlay, ui/perf_overlay.mm: on until turned off in the menu)
    .touch_controls = true,
    .overlay_pos = {-1, -1},
    .overlay_scale = 75,
    .vibration = 100,
    .overlay_opacity = 100,
    .overlay_bg = 100,
    .overlay_items = OVERLAY_ALL,
    .touch_pos = {{-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1},
                  {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}},
    .touch_scheme = 1,
    .touch_pos2 = {{-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1},
                   {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1},
                   {-1, -1}, {-1, -1}, {-1, -1}, {-1, -1}},
    .touch_scale = 1.0f,
    .touch_opacity = 1.0f,
    .touch_drag_sens = 1.0f,
    .touch_cam_direct = true,
    .touch_cam_sens = 1.0f,
    .touch_cam_sens_y = 0.75f,
    .touch_cam_aim = 0.7f,
    .touch_aim_sens = 1.0f,
    .touch_talk = true,
    .touch_minimap_top = true,
    .lsfg_mult = 2,
    .lsfg_flow = 75,
    .gpu_heap = -1,
    .low_ram = -1,
    .inplace_reads = -1,
    .turnip_lrz = -1,
    .present_fifo = -1,
    .dyn_render = -1,
    .depth16 = -1,
    .event_fps_unlock = false,  // (some events count frames: hle/framepace.c in_event)
    .fps_mode = 1,  // (30: the game's own choice dropped the overworld to 20, where the GPU's clocks settled low)
    .gpu_floor = 0,  // (off by default: Auto can raise heat when misses are CPU-bound; opt in after device A/B)
    .thermal_cap = true,  // (hle/framepace.c: 60 / 45 fps drop to 30 while the phone is too hot)
    .res_mode = RES_DYNAMIC,  // (start at the Switch's 900p scene; lower it only when GPU time shows the frame is GPU-bound)
                    // 2560x1440 on the POCO F7 Ultra: 22 fps)
#else
    .show_fps = false,
#endif
#ifdef __ANDROID__
    .upscaler = UPSCALE_SGSR1,  // (one pass: ~1 ms on the Adreno 830 to 2560x1440, FSR 1's two ~2.7 ms; 40 fps against 38)
    .native_code = false,       // (an experiment: runtime/native.c)
    .pipe_prewarm = true,       // (Android: warm recorded Vulkan pipelines during loading screens to reduce first-use shader stutter)
    .core_turns = false,        // (an experiment for #401: kernel.c core0_init)
    .sync_lag = false,          // (low-latency default: avoid reading GPU write-backs a frame late; Sync lag remains opt-in)
    .out_lines = 1080,          // (Adreno 710 target: retain the 900p scene even at the 85% Dynamic floor)
    .scale_filter = SCALE_FILTER_BILINEAR,  // (the present's bilinear sampling, as it always was)
#else
    .upscaler = UPSCALE_SHARP,  // (MetalFX on macOS, AMD FSR 1 on Windows)
#endif
};

// The game's own text languages: its RomFS carries these per region (regionUS/USen|USes|USfr, regionEU/EUen|EUes|...,
// regionJP/JPja, regionKR/KRko, regionTW/TWzh, regionCN/CNzh), and the game picks one from the system language it
// reads back (runtime/services/am.c), exactly as it does on the console. Codes as the Switch reports them.
// Brazilian Portuguese (regionUS/USpt, Pack/Bootup_USpt.pack) came with the game's v1.8.2 (runtime/language.c in
// SavageWindRecomp); the older versions are told English instead.
// Chinese is zh-Hans / zh-Hant, as GetDesiredLanguage answers since system 4.0 (and Eden): the older zh-CN / zh-TW
// gave Japanese text (issue #15).
// "es" / "fr" give Spain's and France's text (regionEU); Latin America's Spanish and Canada's French are the region US
// ones (Pack/Bootup_USes.pack, Bootup_USfr.pack, in every version), told as es-419 / fr-CA (issue #128).
const char *const g_language_codes[N_LANGUAGES] = {"auto", "ja", "en-US", "es", "fr", "de", "it", "nl", "ru", "ko",
                                                   "zh-Hans", "zh-Hant", "pt-BR", "es-419", "fr-CA"};
const char *const g_language_names[N_LANGUAGES] = {"Auto", "Japanese", "English", "Spanish", "French", "German",
                                                   "Italian", "Dutch", "Russian", "Korean", "Chinese (Simplified)",
                                                   "Chinese (Traditional)", "Portuguese (Brazil)",
                                                   "Spanish (Latin America)", "French (Canada)"};

// The app's own menus (ui/i18n.mm): Arabic Android app/system locale is an app-only override; otherwise the game's
// Language when one is chosen - one setting for both, read once (the menus change when the app starts again) - else the
// phone's first preferred language, which is the app's own when Android 13+ has one set for it (res/xml/locales_config.xml).
const char *settings_menu_language(void) {