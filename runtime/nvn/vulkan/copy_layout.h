// Texture -> buffer readbacks: Vulkan writes tightly packed rows into staging; guest memory keeps its own
// row/image strides. Copy only the requested bytes so padding and adjacent guest data remain untouched.
#pragma once
#include <stdint.h>
#include <string.h>

typedef struct { uint64_t row, slice, size; } ReadbackLayout;

static inline ReadbackLayout readback_layout(uint64_t row_bytes, uint32_t rows, uint32_t slices) {
    if (rows && row_bytes > UINT64_MAX / rows) return (ReadbackLayout){0};
    uint64_t slice = row_bytes * rows;
    if (slices && slice > UINT64_MAX / slices) return (ReadbackLayout){0};
    return (ReadbackLayout){row_bytes, slice, slice * slices};
}

// Validate the last byte touched by a strided guest copy before any pointer arithmetic.
static inline int readback_guest_span(uint64_t row_bytes, uint32_t rows, uint32_t slices,
                                      uint64_t guest_row, uint64_t guest_slice, uint64_t *span) {
    if (!span || !row_bytes || !rows || !slices || guest_row < row_bytes) return 0;
    uint64_t row_offset = 0;
    if (rows > 1) {
        if (guest_row > (UINT64_MAX - row_bytes) / (rows - 1)) return 0;
        row_offset = (uint64_t)(rows - 1) * guest_row;
    }
    uint64_t row_span = row_offset + row_bytes;
    if (slices > 1 && guest_slice < row_span) return 0;
    if (slices > 1 && guest_slice > (UINT64_MAX - row_span) / (slices - 1)) return 0;
    *span = (uint64_t)(slices - 1) * guest_slice + row_span;
    return 1;
}

static inline int readback_to_guest(uint8_t *dst, const uint8_t *staging, ReadbackLayout l,
                                    uint64_t row_bytes, uint32_t rows, uint32_t slices,
                                    uint64_t guest_row, uint64_t guest_slice) {
    uint64_t span;
    if (!dst || !staging || !readback_guest_span(row_bytes, rows, slices, guest_row, guest_slice, &span)) return 0;
    if (l.row < row_bytes || (rows && l.row > UINT64_MAX / rows)) return 0;
    uint64_t staging_slice = l.row * rows;
    if (l.slice < staging_slice || (slices && l.slice > UINT64_MAX / slices) ||
        l.size < l.slice * slices) return 0;
    for (uint32_t z = 0; z < slices; z++)
        for (uint32_t y = 0; y < rows; y++)
            memcpy(dst + (uint64_t)z * guest_slice + (uint64_t)y * guest_row,
                   staging + (uint64_t)z * l.slice + (uint64_t)y * l.row, row_bytes);
    return 1;
}

// Texture-to-texture copies: NVN z/depth addresses 3D slices or array layers.
// A zero depth means one slice; negative depths and out-of-range starts are invalid.
typedef struct { uint32_t layer; int32_t z; } CopySlice;

static inline uint32_t copy_slice_count(int32_t z0, int32_t depth, uint32_t avail) {
    if (depth < 0 || z0 < 0 || (uint32_t)z0 >= avail) return 0;
    uint32_t n = depth > 0 ? (uint32_t)depth : 1;
    uint32_t remaining = avail - (uint32_t)z0;
    return n < remaining ? n : remaining;
}

static inline CopySlice copy_slice(int is3d, uint32_t base_layer, int32_t z0, uint32_t i) {
    return is3d ? (CopySlice){base_layer, z0 + (int32_t)i}
                : (CopySlice){base_layer + (uint32_t)z0 + i, 0};
}
