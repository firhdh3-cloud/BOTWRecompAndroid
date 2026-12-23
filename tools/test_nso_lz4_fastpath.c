#include <stdio.h>
#include <string.h>
#include "nso_load.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)

int main(void) {
    // Four literals followed by a non-overlapping match (offset == match length).
    const uint8_t non_overlap[] = {0x40, 'A', 'B', 'C', 'D', 0x04, 0x00};
    uint8_t out[32] = {0};
    const uint8_t want1[] = "ABCDABCD";
    CHECK(nso_lz4_decompress(non_overlap, sizeof non_overlap, out, sizeof out) == sizeof want1 - 1);
    CHECK(memcmp(out, want1, sizeof want1 - 1) == 0);

    // One literal followed by an overlapping match (offset 1, match length 4).
    // This must retain the byte-wise repeat semantics and produce five 'A' bytes.
    const uint8_t overlap[] = {0x10, 'A', 0x01, 0x00};
    memset(out, 0, sizeof out);
    CHECK(nso_lz4_decompress(overlap, sizeof overlap, out, sizeof out) == 5);
    CHECK(memcmp(out, "AAAAA", 5) == 0);

    // Offset greater than match length is also safe for memcpy.
    const uint8_t separated[] = {0x50, 'w', 'x', 'y', 'z', 'v', 0x05, 0x00};
    memset(out, 0, sizeof out);
    CHECK(nso_lz4_decompress(separated, sizeof separated, out, sizeof out) == 9);
    CHECK(memcmp(out, "wxyzvwxyz", 9) == 0);

    puts("NSO LZ4 fast-path: non-overlap and overlap cases passed");
    return 0;
}
