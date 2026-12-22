#include <stdio.h>
#include <string.h>
#include "../runtime/nvn/vulkan/copy_layout.h"

int main(void) {
    uint8_t guest[48], staging[12];
    memset(guest, 0xA5, sizeof guest);
    for (unsigned i = 0; i < sizeof staging; i++) staging[i] = (uint8_t)(i + 1);
    ReadbackLayout l = readback_layout(4, 2, 2);
    if (l.row != 4 || l.slice != 8 || l.size != 16) return 1;
    readback_to_guest(guest, staging, l, 4, 2, 2, 8, 24);
    for (unsigned z = 0; z < 2; z++)
        for (unsigned y = 0; y < 2; y++)
            for (unsigned x = 0; x < 4; x++)
                if (guest[z * 24 + y * 8 + x] != staging[z * 8 + y * 4 + x]) return 2;
    for (unsigned i = 0; i < sizeof guest; i++) {
        unsigned in = (i < 4) || (i >= 8 && i < 12) || (i >= 24 && i < 28) || (i >= 32 && i < 36);
        if (!in && guest[i] != 0xA5) return 3;
    }
    if (readback_layout(UINT64_MAX, 2, 1).size != 0) return 4;
    if (readback_layout(UINT64_MAX / 2 + 1, 1, 2).size != 0) return 5;
    if (readback_layout(4, 2, 2).size != 16) return 6;
    uint64_t guest_span = 0;
    if (!readback_guest_span(4, 2, 2, 8, 24, &guest_span) || guest_span != 36) return 7;
    if (readback_guest_span(4, 2, 2, 3, 24, &guest_span)) return 8;
    if (readback_guest_span(4, 2, 2, 8, 11, &guest_span)) return 9;
    if (readback_guest_span(UINT64_MAX, 2, 1, UINT64_MAX, 0, &guest_span)) return 10;
    if (readback_guest_span(4, 1, 2, 4, UINT64_MAX, &guest_span)) return 11;
    uint8_t invalid_dst[16], invalid_src[16] = {0};
    ReadbackLayout bad_row = {3, 6, 12};
    ReadbackLayout bad_slice = {4, 7, 14};
    ReadbackLayout bad_size = {4, 8, 15};
    if (readback_to_guest(invalid_dst, invalid_src, bad_row, 4, 2, 2, 8, 16)) return 12;
    if (readback_to_guest(invalid_dst, invalid_src, bad_slice, 4, 2, 2, 8, 16)) return 13;
    if (readback_to_guest(invalid_dst, invalid_src, bad_size, 4, 2, 2, 8, 16)) return 14;
    if (copy_slice_count(2, 3, 8) != 3) return 15;
    if (copy_slice_count(7, 3, 8) != 1) return 13;
    if (copy_slice_count(8, 1, 8) != 0) return 14;
    if (copy_slice_count(-1, 1, 8) != 0) return 15;
    if (copy_slice_count(0, -1, 8) != 0) return 16;
    if (copy_slice_count(3, 0, 8) != 1) return 17;
    CopySlice volume = copy_slice(1, 4, 2, 1);
    if (volume.layer != 4 || volume.z != 3) return 18;
    CopySlice array = copy_slice(0, 4, 2, 1);
    if (array.layer != 7 || array.z != 0) return 19;
    puts("test_copy_layout: guest strides, padding, overflow, and copy slices passed");
    return 0;
}
