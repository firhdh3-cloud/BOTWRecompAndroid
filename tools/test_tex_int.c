// Integer texture formats in GLSL (ShaderKey.tex_uint / tex_sint): typed samplers preserve guest texel bits.
#include "../runtime/nvn/maxwell/translate.c"

static int failures;

static char *translate(uint32_t tex_uint, uint32_t tex_sint) {
    uint8_t blob[0x80 + 32] = {0};
    uint32_t omap = 15;
    memcpy(blob + 0x78, &omap, 4);
    uint64_t tlds = 0xda00000000000000ull | 2ull << 53 | 8ull << 36 | 0xFFull << 28 | 2ull << 20 | 7ull << 16 | 1ull << 8;
    uint64_t code[4] = {0, tlds, 0xe30000000007000full, 0xe2400fffff87000full};
    memcpy(blob + 0x80, code, sizeof code);
    ShaderKey key = {.glsl = 1, .tex_uint = tex_uint, .tex_sint = tex_sint};
    ShaderInfo *info = maxwell_translate(blob, sizeof blob, STAGE_FRAGMENT, &key);
    if (!info->msl) { fprintf(stderr, "translate failed: %s\n", info->error); exit(1); }
    char *glsl = strdup(info->msl);
    maxwell_free(info);
    return glsl;
}

static void expect(const char *name, const char *glsl, const char *needle, bool present) {
    bool ok = (strstr(glsl, needle) != NULL) == present;
    printf("%s %s: %s%s\n", ok ? "PASS" : "FAIL", name, present ? "" : "not ", needle);
    failures += !ok;
}

int main(void) {
    char *flt = translate(0, 0), *u = translate(1, 0), *i = translate(0, 1), *other = translate(2, 0);
    expect("float sampler", flt, "uniform sampler2D t0;", true);
    expect("float sampler", flt, "BitsToFloat(texelFetch", false);
    expect("unsigned sampler", u, "uniform usampler2D t0;", true);
    expect("unsigned sampler", u, "uintBitsToFloat(texelFetch(t0", true);
    expect("signed sampler", i, "uniform isampler2D t0;", true);
    expect("signed sampler", i, "intBitsToFloat(texelFetch(t0", true);
    failures += strcmp(flt, other) != 0;
    free(flt); free(u); free(i); free(other);
    if (failures) return 1;
    puts("test_tex_int: all passed");
    return 0;
}
