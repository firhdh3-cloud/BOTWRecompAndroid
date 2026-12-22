// Code mods: runtime/codemods.h.
#include "codemods.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hle.h"
#include "mods.h"
#include "paths.h"
#include "settings.h"

#ifdef __ANDROID__
#include <dirent.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

bool g_codemods_active;

// (codemods_init_begin: runtime/codemods.h)
static char g_turned_off[96];
static CodeMods g_loaded;

static void pending_path(char *out, size_t cap) { snprintf(out, cap, "%s/codemods-starting.txt", rt_data_root()); }

void codemods_note_loaded(const CodeMods *cm) { g_loaded = *cm; }

void codemods_init_begin(void) {
    if (!g_loaded.nmod) return;
    char p[1100];
    pending_path(p, sizeof p);
    FILE *f = fopen(p, "w");
    if (!f) return;
    for (int i = 0; i < g_loaded.nmod; i++) fprintf(f, "%s\n", g_loaded.mod_owner[i]);
    fflush(f);
    fclose(f);
}

void codemods_init_end(void) {
    if (!g_loaded.nmod) return;
    char p[1100];
    pending_path(p, sizeof p);
    remove(p);
}

const char *codemods_turned_off(void) { return g_turned_off; }

// Once per run (the start screen, or the first look at the mods): a start left unfinished turns those mods' code off
void codemods_recover(void) {
    static bool done;
    if (done) return;
    done = true;
    char p[1100], line[128];
    pending_path(p, sizeof p);
    FILE *f = fopen(p, "r");
    if (!f) return;
    bool any = false;
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!*line) continue;
        mods_set_code(line, false);
        if (!*g_turned_off) snprintf(g_turned_off, sizeof g_turned_off, "%s", line);
        LOG("[codemods] %s: its own code didn't finish starting last time (the app hung or closed there): turned off\n", line);
        any = true;
    }
    fclose(f);
    remove(p);
    if (any) settings_save();
}

static uint8_t *read_all(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *b = n > 0 ? malloc((size_t)n) : NULL;
    if (b && fread(b, 1, (size_t)n, f) != (size_t)n) free(b), b = NULL;
    fclose(f);
    if (b) *len = (size_t)n;
    return b;
}

// An NSO header's image end: the data segment's end plus bss, at the Switch's 4 KB pages
static uint64_t nso_end(const uint8_t h[0x40]) {
    uint32_t data_off, data_size, bss;
    memcpy(&data_off, h + 0x34, 4), memcpy(&data_size, h + 0x38, 4), memcpy(&bss, h + 0x3C, 4);
    return ((uint64_t)data_off + data_size + bss + 0xFFF) & ~0xFFFull;
}

static bool read_header(const char *path, uint8_t h[0x60]) {
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    bool ok = fread(h, 1, 0x60, f) == 0x60 && !memcmp(h, "NSO0", 4);
    fclose(f);
    return ok;
}

uint64_t codemods_main_end(const char *main_path) {
    uint8_t h[0x60];
    return read_header(main_path, h) ? nso_end(h) : 0;
}

uint64_t codemods_module_size(const char *path) {
    uint8_t h[0x60];
    return read_header(path, h) ? nso_end(h) : 0;
}

uint64_t codemods_apply_ips(const char *path, uint8_t *image, uint64_t size) {
    size_t len = 0;
    uint8_t *d = read_all(path, &len);
    if (!d) return 0;
    bool wide = len >= 5 && !memcmp(d, "IPS32", 5);
    if (!wide && (len < 5 || memcmp(d, "PATCH", 5))) {
        LOG("[codemods] %s: not an IPS patch\n", path);
        free(d);
        return 0;
    }
    size_t p = 5, osz = wide ? 4 : 3;
    uint64_t far = 0;
    unsigned nrec = 0, skipped = 0;
    while (p + osz <= len) {
        if (!memcmp(d + p, wide ? "EEOF" : "EOF", osz)) break;
        uint64_t off = 0;
        for (size_t i = 0; i < osz; i++) off = off << 8 | d[p + i];
        if (p + osz + 2 > len) break;
        size_t n = (size_t)d[p + osz] << 8 | d[p + osz + 1];
        p += osz + 2;
        const uint8_t *src = d + p;
        uint8_t fill = 0;
        bool rle = n == 0;
        if (rle) {
            if (p + 3 > len) break;
            n = (size_t)d[p] << 8 | d[p + 1], fill = d[p + 2], p += 3;
        } else {
            if (p + n > len) break;
            p += n;
        }
        if (off < 0x100 || off - 0x100 + n > size) { skipped++; continue; }  // (the NSO header itself, or past the image)
        uint8_t *dst = image + (off - 0x100);
        if (rle) memset(dst, fill, n);
        else memcpy(dst, src, n);
        if (off - 0x100 + n > far) far = off - 0x100 + n;
        nrec++;
    }
    free(d);
    LOG("[codemods] %s: %u changes%s\n", path, nrec, skipped ? " (some outside the module: left out)" : "");
    return far;
}

void codemods_id_suffix(const CodeMods *cm, char *out, size_t cap) {
    if (!cm || !cm->hash) { if (cap) out[0] = 0; return; }
    snprintf(out, cap, "+%016llx", (unsigned long long)cm->hash);
}

#ifdef __ANDROID__
static uint64_t fnv(uint64_t h, const void *p, size_t n) {
    for (size_t i = 0; i < n; i++) h = (h ^ ((const uint8_t *)p)[i]) * 0x100000001b3ull;
    return h;
}

static uint64_t hash_file(uint64_t h, const char *name, const char *path) {
    size_t len = 0;
    uint8_t *b = read_all(path, &len);
    h = fnv(h, name, strlen(name) + 1);
    if (b) h = fnv(h, b, len), free(b);
    return h;
}

static int pchtxt_hex(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    c = (char)tolower((unsigned char)c);
    return c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}

static bool pchtxt_suffix(const char *name) {
    size_t n = strlen(name);
    return n >= 7 && !strcasecmp(name + n - 7, ".pchtxt");
}

static bool pchtxt_build_id(const char *got, const char *want) {
    char a[65] = {0}, b[65] = {0};
    size_t na = 0, nb = strlen(want);
    while (*got && isspace((unsigned char)*got)) got++;
    while (nb && isspace((unsigned char)want[nb - 1])) nb--;
    while (*got && na < 64 && isxdigit((unsigned char)*got)) a[na++] = (char)tolower((unsigned char)*got++);
    if (*got && !isspace((unsigned char)*got) && *got != '/' && *got != '#') return false;
    if (na < 16 || na > 64 || nb != 64) return false;
    for (size_t i = 0; i < nb; i++) {
        if (!isxdigit((unsigned char)want[i])) return false;
        b[i] = (char)tolower((unsigned char)want[i]);
    }
    // Some patch generators omit trailing zero bytes from the NSO build ID.
    for (size_t i = na; i < 64; i++) a[i] = '0';
    return !strcmp(a, b);
}

static bool pchtxt_emit(FILE *out, uint32_t offset, const uint8_t *bytes, size_t n) {
    if (!n || n > 65535) return false;
    uint8_t h[6] = {(uint8_t)(offset >> 24), (uint8_t)(offset >> 16), (uint8_t)(offset >> 8), (uint8_t)offset,
                    (uint8_t)(n >> 8), (uint8_t)n};
    return fwrite(h, 1, sizeof h, out) == sizeof h && fwrite(bytes, 1, n, out) == n;
}

static bool pchtxt_value(const char *p, uint8_t *bytes, size_t *n) {
    *n = 0;
    while (*p == ' ' || *p == '\t') p++;
    if (*p == '"') {
        p++;
        while (*p && *p != '"') {
            unsigned value = (unsigned char)*p++;
            if (value == '\\') {
                if (!*p) return false;
                char e = *p++;
                switch (e) {
                    case '\\': value = '\\'; break;
                    case '"': value = '"'; break;
                    case 'n': value = '\n'; break;
                    case 'r': value = '\r'; break;
                    case 't': value = '\t'; break;
                    case '0': value = 0; break;
                    case 'x': {
                        if (!p[0] || !p[1]) return false;
                        int a = pchtxt_hex(p[0]), b = pchtxt_hex(p[1]);
                        if (a < 0 || b < 0) return false;
                        value = (unsigned)(a * 16 + b);
                        p += 2;
                        break;
                    }
                    default: return false;
                }
            }
            if (*n >= 65535) return false;
            bytes[(*n)++] = (uint8_t)value;
        }
        if (*p++ != '"' || !*n) return false;
        while (*p == ' ' || *p == '\t') p++;
        return !*p || *p == '#' || (p[0] == '/' && p[1] == '/');
    }
    const char *start = p;
    while (isxdigit((unsigned char)*p)) p++;
    size_t digits = (size_t)(p - start);
    if (!digits || (digits & 1) || digits / 2 > 65535) return false;
    for (size_t i = 0; i < digits; i += 2) {
        int a = pchtxt_hex(start[i]), b = pchtxt_hex(start[i + 1]);
        if (a < 0 || b < 0) return false;
        bytes[(*n)++] = (uint8_t)(a * 16 + b);
    }
    while (*p == ' ' || *p == '\t') p++;
    return !*p || *p == '#' || (p[0] == '/' && p[1] == '/');
}

// IPSwitch PCHTXT (NSO code patches only): validate its build ID and convert enabled offset/value records to IPS32.
// Unsupported directives/values fail closed; the original file is never modified.
static bool pchtxt_convert(FILE *in, FILE *out, const char *build_id, char *why, size_t cap) {
    char line[4098], found_id[80] = "";
    bool enabled = false, saw_header = false;
    int64_t shift = 0;
    size_t patches = 0, line_no = 0;
    if (fwrite("IPS32", 1, 5, out) != 5) goto io_error;
    while (fgets(line, sizeof line, in)) {
        line_no++;
        size_t len = strlen(line);
        if (len && line[len - 1] != '\n' && !feof(in)) {
            snprintf(why, cap, "PCHTXT line %zu exceeds 4096 bytes", line_no);
            return false;
        }
        while (len && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = 0;
        char *p = line;
        if (line_no == 1 && len >= 3 && (uint8_t)p[0] == 0xEF && (uint8_t)p[1] == 0xBB && (uint8_t)p[2] == 0xBF) p += 3;
        while (*p == ' ' || *p == '\t') p++;
        if (!*p || *p == '#' || *p == '/') continue;
        if (!strncmp(p, "@nsobid-", 8)) {
            snprintf(found_id, sizeof found_id, "%s", p + 8);
            found_id[strcspn(found_id, " \t/#")] = 0;
            saw_header = true;
            continue;
        }
        if (!strncmp(p, "@nsobid ", 8)) {
            snprintf(found_id, sizeof found_id, "%s", p + 8);
            found_id[strcspn(found_id, " \t/#")] = 0;
            saw_header = true;
            continue;
        }
        if (!strncmp(p, "@flag ", 6)) {
            char *arg = p + 6;
            while (*arg == ' ' || *arg == '\t') arg++;
            if (!strncmp(arg, "nsobid", 6) && (arg[6] == ' ' || arg[6] == '\t')) {
                arg += 6;
                while (*arg == ' ' || *arg == '\t') arg++;
                snprintf(found_id, sizeof found_id, "%s", arg);
                found_id[strcspn(found_id, " \t/#")] = 0;
                saw_header = true;
            } else if (!strncmp(arg, "offset_shift", 12) && (arg[12] == ' ' || arg[12] == '\t')) {
                char *end = NULL;
                arg += 12;
                while (*arg == ' ' || *arg == '\t') arg++;
                long long v = strtoll(arg, &end, 0);
                if (end == arg || (*end && !isspace((unsigned char)*end) && *end != '/')) {
                    snprintf(why, cap, "PCHTXT line %zu has an invalid offset_shift", line_no);
                    return false;
                }
                shift = (int64_t)v;
            }
            continue;  // print_values and future non-address flags do not change patch bytes
        }
        if (!strcmp(p, "@enabled")) { enabled = true; continue; }
        if (!strcmp(p, "@disabled")) { enabled = false; continue; }
        if (!strcmp(p, "@stop")) break;
        if (*p == '@') continue;  // metadata such as @title
        if (!enabled) continue;

        const char *q = p;
        char off_text[9];
        if (!strncmp(q, "0x", 2) || !strncmp(q, "0X", 2)) q += 2;
        for (int i = 0; i < 8; i++) {
            if (!isxdigit((unsigned char)q[i])) {
                snprintf(why, cap, "PCHTXT line %zu has an invalid 8-digit offset", line_no);
                return false;
            }
            off_text[i] = q[i];
        }
        off_text[8] = 0;
        q += 8;
        if (*q != ' ' && *q != '\t') {
            snprintf(why, cap, "PCHTXT line %zu is missing its offset/value separator", line_no);
            return false;
        }
        uint64_t base = strtoull(off_text, NULL, 16);
        int64_t adjusted = (int64_t)base + shift;
        if (adjusted < 0 || (uint64_t)adjusted > UINT32_MAX) {
            snprintf(why, cap, "PCHTXT line %zu offset is outside the IPS32 range", line_no);
            return false;
        }
        uint8_t bytes[65535];
        size_t n = 0;
        if (!pchtxt_value(q, bytes, &n) || !pchtxt_emit(out, (uint32_t)adjusted, bytes, n)) {
            snprintf(why, cap, "PCHTXT line %zu has an invalid or oversized patch value", line_no);
            return false;
        }
        patches++;
    }
    if (ferror(in)) goto io_error;
    if (!saw_header || !pchtxt_build_id(found_id, build_id)) {
        snprintf(why, cap, "PCHTXT NSO build ID does not match this game's main module");
        return false;
    }
    if (!patches) {
        snprintf(why, cap, "PCHTXT contains no enabled patches");
        return false;
    }
    if (fwrite("EEOF", 1, 4, out) != 4 || fflush(out) != 0) goto io_error;
    return true;
io_error:
    snprintf(why, cap, "Could not write the converted PCHTXT patch");
    return false;
}

static bool pchtxt_make_ips(const char *source, const char *build_id, char *out_path, size_t cap) {
    struct stat st;
    if (stat(source, &st) != 0 || st.st_size <= 0 || st.st_size > (4 << 20)) {
        LOG("[codemods] %s: PCHTXT file is missing, empty or larger than 4 MB\n", source);
        return false;
    }
    uint64_t sig = hash_file(fnv(0xcbf29ce484222325ull, build_id, strlen(build_id) + 1), source, source);
    char cache[1100], tmp[1200], why[180] = "";
    snprintf(cache, sizeof cache, "%s/cache", rt_data_root());
    mkdir(cache, 0755);
    if (snprintf(out_path, cap, "%s/pchtxt-v1-%016llx.ips", cache, (unsigned long long)sig) >= (int)cap)
        return false;
    struct stat cached;
    if (stat(out_path, &cached) == 0 && cached.st_size >= 9) return true;
    snprintf(tmp, sizeof tmp, "%s.tmp.%ld", out_path, (long)getpid());
    FILE *in = fopen(source, "rb"), *out = fopen(tmp, "wb");
    if (!in || !out) {
        if (in) fclose(in);
        if (out) fclose(out);
        remove(tmp);
        LOG("[codemods] %s: could not open PCHTXT conversion files\n", source);
        return false;
    }
    bool ok = pchtxt_convert(in, out, build_id, why, sizeof why);
    fclose(in);
    if (fclose(out) != 0) ok = false;
    if (ok) ok = rename(tmp, out_path) == 0;
    if (!ok) {
        remove(tmp);
        LOG("[codemods] %s: PCHTXT skipped (%s)\n", source, why[0] ? why : "conversion failed");
    }
    return ok;
}

// "CD57B23FA4BBAD65803D9788C01821EE.ips" for build id cd57b23f...: the hex digits the same, case aside, once the zeros
// at the end are off (emulators name them with 32 or 64 digits)
static bool ips_for(const char *file, const char *bid) {
    size_t l = strlen(file);
    if (l < 5 || strcasecmp(file + l - 4, ".ips")) return false;
    char a[80] = "", b[80] = "";
    snprintf(a, sizeof a, "%.*s", (int)(l - 4), file);
    snprintf(b, sizeof b, "%s", bid);
    for (char *s = a; *s; s++) *s = (char)tolower((unsigned char)*s);
    for (size_t n = strlen(a); n && a[n - 1] == '0';) a[--n] = 0;
    for (size_t n = strlen(b); n && b[n - 1] == '0';) b[--n] = 0;
    return *a && !strcmp(a, b);
}

static int by_str(const void *x, const void *y) { return strcmp((const char *)x, (const char *)y); }

void codemods_find(const char *main_path, CodeMods *out) {
    codemods_recover();
    memset(out, 0, sizeof *out);
    uint8_t h[0x60];
    if (!read_header(main_path, h)) {
        LOG("[codemods] %s: no main there - no code mods looked for\n", main_path);
        return;
    }
    char bid[65];
    for (int i = 0; i < 32; i++) snprintf(bid + 2 * i, 3, "%02x", h[0x40 + i]);
    uint64_t hash = 0xcbf29ce484222325ull;
    // what was left out, logged with the rest (once per change: the start screen asks every frame)
    char skipped[8][1200];
    int nskip = 0;
    uint64_t skip_sig = 0xcbf29ce484222325ull;
    ModInfo m[MODS_MAX];
    int n = mods_list(m, MODS_MAX);
    for (int i = 0; i < n; i++) {
        if (!m[i].on) continue;
        char base[1024], dir[1100];
        if (!mods_base(m[i].name, base, sizeof base)) continue;
        snprintf(dir, sizeof dir, "%s/exefs", base);
        DIR *d = opendir(dir);
        if (!d) continue;
        char names[64][256];
        int nn = 0;
        struct dirent *e;
        while ((e = readdir(d)) && nn < 64)
            if (e->d_name[0] != '.') snprintf(names[nn++], sizeof names[0], "%s", e->d_name);
        closedir(d);
        qsort(names, nn, sizeof names[0], by_str);  // (the same order every time: the fingerprint too)
        // A mod with modules of its own (subsdkN) only when the player turned its code on (Mods page; #602): most are
        // made for the Switch's game code - BOTW Optimizer's subsdk3 stopped the game after Play, at "init subsdk3".
        // Its patches for main are left out with them: they are what jumps into those modules (exlaunch hooks).
        if (m[i].modules && !m[i].code) {
            for (int k = 0; k < nn; k++) {
                const char *f = names[k];
                bool is_mod = mods_module_file(f), is_patch = ips_for(f, bid) || pchtxt_suffix(f);
                if (!is_mod && !is_patch) continue;
                skip_sig = fnv(skip_sig, f, strlen(f) + 1);
                if (nskip < 8)
                    snprintf(skipped[nskip++], sizeof skipped[0], "%s %s/%s skipped (the mod's own code is off: Mods > %s)",
                             is_mod ? "module" : "patch", dir, f, m[i].name);
            }
            skip_sig = fnv(skip_sig, m[i].name, strlen(m[i].name) + 1);
            continue;
        }
        for (int k = 0; k < nn; k++) {
            const char *f = names[k];
            char path[1400];
            snprintf(path, sizeof path, "%s/%s", dir, f);
            if (ips_for(f, bid)) {
                if (out->nips == CODEMODS_IPS_MAX) { LOG("[codemods] %s: too many patches, left out\n", path); continue; }
                snprintf(out->ips[out->nips++], sizeof out->ips[0], "%s", path);
                hash = hash_file(hash, f, path);
            } else if (pchtxt_suffix(f)) {
                char converted[1024];
                if (out->nips == CODEMODS_IPS_MAX) { LOG("[codemods] %s: too many patches, left out\n", path); continue; }
                if (pchtxt_make_ips(path, bid, converted, sizeof converted)) {
                    snprintf(out->ips[out->nips++], sizeof out->ips[0], "%s", converted);
                    hash = hash_file(hash, f, path);
                    LOG("[codemods] %s: PCHTXT converted to IPS32 for this NSO build ID\n", path);
                }
            } else if (mods_module_file(f)) {
                bool dup = false;
                for (int j = 0; j < out->nmod; j++) dup |= !strcmp(out->mod_name[j], f);
                if (dup || out->nmod == CODEMODS_MOD_MAX || !codemods_module_size(path)) {
                    LOG("[codemods] %s: left out (%s)\n", path, dup ? "another mod has it" : "too many modules, or not an NSO");
                    continue;
                }
                snprintf(out->mod_name[out->nmod], sizeof out->mod_name[0], "%s", f);
                snprintf(out->mod_owner[out->nmod], sizeof out->mod_owner[0], "%s", m[i].name);
                snprintf(out->mod_path[out->nmod++], sizeof out->mod_path[0], "%s", path);
                hash = hash_file(hash, f, path);
            } else if (strcasecmp(f + (strlen(f) > 4 ? strlen(f) - 4 : 0), ".ips") == 0 || !strcmp(f, "main") ||
                       !strcmp(f, "sdk") || !strcmp(f, "rtld") || !strcmp(f, "subsdk0") || pchtxt_suffix(f)) {
                LOG("[codemods] %s: not used (another game version's patch, or a replaced game module)\n", path);
            }
        }
    }
    // mods_list gives the player's order, the top mod first. A module the top mod has wins (above: the first one taken);
    // patches are applied one after the other, a later one over an earlier one, so the top mod's go last
    for (int a = 0, b = out->nips - 1; a < b; a++, b--) {
        char t[sizeof out->ips[0]];
        memcpy(t, out->ips[a], sizeof t);
        memcpy(out->ips[a], out->ips[b], sizeof t);
        memcpy(out->ips[b], t, sizeof t);
    }
    if (out->nips || out->nmod) out->hash = hash ? hash : 1;
    static uint64_t logged = 1;  // (once per change: the start screen asks every frame)
    uint64_t now = out->hash ^ (nskip ? skip_sig : 0);
    if (logged != now) {
        logged = now;
        LOG("[codemods] %d mods in mods/: %d patches for main, %d modules\n", n, out->nips, out->nmod);
        for (int i = 0; i < out->nips; i++) LOG("[codemods]   patch %s\n", out->ips[i]);
        for (int i = 0; i < out->nmod; i++) LOG("[codemods]   module %s\n", out->mod_path[i]);
        for (int i = 0; i < nskip; i++) LOG("[codemods] %s\n", skipped[i]);
    }
}
#else
void codemods_find(const char *main_path, CodeMods *out) {
    (void)main_path;
    codemods_recover();
    memset(out, 0, sizeof *out);
}
#endif
