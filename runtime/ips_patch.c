#include "ips_patch.h"

#include <string.h>

static uint32_t read_be(const uint8_t *p, size_t n) {
    uint32_t value = 0;
    for (size_t i = 0; i < n; i++) value = (value << 8) | p[i];
    return value;
}

static bool parse_records(const uint8_t *p, size_t len, size_t off_size,
                          uint8_t *image, uint64_t image_size,
                          IpsPatchStats *stats, bool apply) {
    size_t pos = 5;
    uint32_t records = 0, applied = 0, skipped = 0;
    uint64_t furthest = 0;
    const char *eof = off_size == 3 ? "EOF" : "EEOF";

    while (pos <= len && len - pos >= off_size) {
        if (!memcmp(p + pos, eof, off_size)) {
            pos += off_size;
            size_t tail = len - pos;
            // Optional IPS/IPS32 truncate-size trailers are accepted but never
            // used to resize the fixed NSO image.
            if (tail != 0 && tail != off_size) return false;
            if (stats) {
                stats->records = records;
                stats->applied = applied;
                stats->skipped = skipped;
                stats->furthest = furthest;
            }
            return true;
        }

        if (len - pos < off_size + 2) return false;
        uint32_t offset = read_be(p + pos, off_size);
        uint32_t count = read_be(p + pos + off_size, 2);
        pos += off_size + 2;

        bool rle = count == 0;
        uint8_t fill = 0;
        const uint8_t *data = NULL;
        if (rle) {
            if (len - pos < 3) return false;
            count = read_be(p + pos, 2);
            fill = p[pos + 2];
            pos += 3;
            if (!count) return false;
        } else {
            if (count > len - pos) return false;
            data = p + pos;
            pos += count;
        }

        if (offset < 0x100) {
            skipped++;
        } else {
            uint64_t image_off = (uint64_t)offset - 0x100u;
            if ((uint64_t)count > UINT64_MAX - image_off) return false;
            if (image_off > image_size || (uint64_t)count > image_size - image_off) {
                skipped++;
            } else {
                if (apply) {
                    if (rle) memset(image + (size_t)image_off, fill, count);
                    else memcpy(image + (size_t)image_off, data, count);
                }
                if (image_off + count > furthest) furthest = image_off + count;
                applied++;
            }
        }
        records++;
    }
    return false;
}

bool ips_patch_apply(const uint8_t *patch, size_t patch_size,
                     uint8_t *image, uint64_t image_size,
                     IpsPatchStats *stats) {
    if (stats) memset(stats, 0, sizeof *stats);
    if (!patch || !image || image_size > SIZE_MAX || patch_size < 8) return false;
    size_t off_size;
    if (!memcmp(patch, "PATCH", 5)) off_size = 3;
    else if (!memcmp(patch, "IPS32", 5)) off_size = 4;
    else return false;

    // First pass is read-only. A malformed/truncated patch never leaves
    // a partially modified game image.
    if (!parse_records(patch, patch_size, off_size, image, image_size, NULL, false))
        return false;
    return parse_records(patch, patch_size, off_size, image, image_size, stats, true);
}
