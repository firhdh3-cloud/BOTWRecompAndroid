#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t records;
    uint32_t applied;
    uint32_t skipped;
    uint64_t furthest;
} IpsPatchStats;

// Validate the entire IPS/IPS32 stream before changing the target image.
// Patch offsets include the 0x100-byte NSO header used by Atmosphere patches.
bool ips_patch_apply(const uint8_t *patch, size_t patch_size,
                     uint8_t *image, uint64_t image_size,
                     IpsPatchStats *stats);
