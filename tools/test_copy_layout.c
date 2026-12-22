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
    puts("test_copy_layout: guest strides, padding, and overflow guards passed");
    return 0;
}
