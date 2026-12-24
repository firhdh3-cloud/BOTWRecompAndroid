#include "../runtime/ips_patch.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static void test_ips_record(void) {
    const uint8_t p[] = {'P','A','T','C','H', 0,1,0, 0,2, 0xaa,0xbb, 'E','O','F'};
    uint8_t image[16] = {0};
    IpsPatchStats s;
    assert(ips_patch_apply(p, sizeof p, image, sizeof image, &s));
    assert(image[0] == 0xaa && image[1] == 0xbb);
    assert(s.records == 1 && s.applied == 1 && s.skipped == 0 && s.furthest == 2);
}

static void test_rle_and_ips32(void) {
    const uint8_t p[] = {'I','P','S','3','2', 0,0,1,0, 0,0, 0,3, 0x5a, 'E','E','O','F'};
    uint8_t image[8] = {0};
    IpsPatchStats s;
    assert(ips_patch_apply(p, sizeof p, image, sizeof image, &s));
    assert(image[0] == 0x5a && image[1] == 0x5a && image[2] == 0x5a);
    assert(s.records == 1 && s.applied == 1);
}

static void test_truncated_is_atomic(void) {
    const uint8_t p[] = {'P','A','T','C','H', 0,1,0, 0,2, 0xaa,0xbb,
                         0,2,0, 0,4, 0xcc};
    uint8_t image[16];
    memset(image, 0x11, sizeof image);
    assert(!ips_patch_apply(p, sizeof p, image, sizeof image, NULL));
    for (size_t i = 0; i < sizeof image; i++) assert(image[i] == 0x11);
}

static void test_bounds_and_bad_rle(void) {
    const uint8_t out_of_range[] = {'P','A','T','C','H', 0,1,3, 0,2, 1,2, 'E','O','F'};
    const uint8_t zero_rle[] = {'P','A','T','C','H', 0,1,0, 0,0, 0,0, 0x7f, 'E','O','F'};
    uint8_t image[2] = {0};
    IpsPatchStats s;
    assert(ips_patch_apply(out_of_range, sizeof out_of_range, image, sizeof image, &s));
    assert(s.records == 1 && s.applied == 0 && s.skipped == 1);
    assert(!ips_patch_apply(zero_rle, sizeof zero_rle, image, sizeof image, NULL));
}

int main(void) {
    test_ips_record();
    test_rle_and_ips32();
    test_truncated_is_atomic();
    test_bounds_and_bad_rle();
    puts("IPS patch parser tests passed");
    return 0;
}
