/* Host tests for the isolated UFS read-only interface draft.
 * Synthetic provider only: no real device, no geometry claim, and the
 * earlier 16/17 adapter suites are not rerun. */
#include "yudi_ufs_readonly_interface_draft.h"

#include <stdio.h>
#include <string.h>

static int total, passed;
#define CHECK(name, cond) do { total++; \
    if (cond) { passed++; printf("PASS %s\n", name); } \
    else printf("FAIL %s\n", name); } while (0)

struct fake {
    struct yudi_ufs_capability cap;
    int reads;
    uint32_t last_disk;
    int fail_on_read;  /* 1-based, 0 = never */
    int short_on_read;
};

static uint8_t pattern(uint64_t at) { return (uint8_t)(at * 31u + 7u); }

static int fake_describe(void *ctx, struct yudi_ufs_capability *out)
{
    *out = ((struct fake *)ctx)->cap;
    return 0;
}

static int fake_read(void *ctx, uint32_t disk, uint64_t lba,
                     uint32_t blocks, uint8_t *out, uint32_t *actual)
{
    struct fake *f = ctx;
    uint64_t at = lba * f->cap.lba_bytes, i, n = (uint64_t)blocks * f->cap.lba_bytes;
    f->reads++;
    f->last_disk = disk;
    if (f->fail_on_read == f->reads)
        return 1;
    for (i = 0; i < n; i++)
        out[i] = pattern(at + i);
    *actual = (f->short_on_read == f->reads && blocks > 0) ? blocks - 1 : blocks;
    return 0;
}

static struct fake good(void)
{
    struct fake f;
    memset(&f, 0, sizeof(f));
    f.cap.read_only = true;
    f.cap.disk_number_present = true;
    f.cap.disk_number = 3; /* deliberately not 0 */
    f.cap.geometry_present = true;
    f.cap.capacity_bytes = 1u << 20;
    f.cap.lba_bytes = 512;
    f.cap.max_transfer_bytes = 4096;
    f.cap.target_context_present = true;
    return f;
}

static int open_with(struct fake *f, struct yudi_ufs_policy_range *p,
                     struct yudi_ufs_readonly_session *s)
{
    struct yudi_ufs_provider pr = { fake_describe, fake_read, f };
    return yudi_ufs_readonly_open(&pr, p, s);
}

static bool all_zero(const uint8_t *b, size_t n)
{
    size_t i;
    for (i = 0; i < n; i++)
        if (b[i] != 0)
            return false;
    return true;
}

int main(void)
{
    struct yudi_ufs_policy_range pol = { true, 8192, 65536 + 100 };
    struct yudi_ufs_readonly_session s;
    struct fake f;
    uint8_t out[20000], bounce[512];
    size_t actual;
    int i;

    f = good(); f.cap.disk_number_present = false; f.cap.disk_number = 0;
    CHECK("missing-disk-fails-zero-reads",
          open_with(&f, &pol, &s) == YUDI_UFS_MISSING && f.reads == 0 && !s.open);
    f = good(); f.cap.geometry_present = false;
    CHECK("missing-geometry-fails-zero-reads",
          open_with(&f, &pol, &s) == YUDI_UFS_MISSING && f.reads == 0);
    f = good(); f.cap.target_context_present = false;
    CHECK("missing-context-fails-zero-reads",
          open_with(&f, &pol, &s) == YUDI_UFS_MISSING && f.reads == 0);
    f = good(); f.cap.read_only = false;
    CHECK("writable-capability-refused",
          open_with(&f, &pol, &s) == YUDI_UFS_CAPABILITY && f.reads == 0);
    f = good(); f.cap.lba_bytes = 8192;
    CHECK("lba-not-dividing-policy-block-refused",
          open_with(&f, &pol, &s) == YUDI_UFS_CAPABILITY && f.reads == 0);
    f = good();
    { struct yudi_ufs_policy_range p = pol; p.authenticated = false;
      CHECK("unauthenticated-policy-refused",
            open_with(&f, &p, &s) == YUDI_UFS_POLICY && f.reads == 0); }
    { struct yudi_ufs_policy_range p = pol; p.image_bytes = 1u << 20;
      CHECK("policy-beyond-capacity-refused",
            open_with(&f, &p, &s) == YUDI_UFS_POLICY && f.reads == 0); }
    { struct yudi_ufs_policy_range p = pol; p.image_offset += 1;
      CHECK("unaligned-policy-offset-refused",
            open_with(&f, &p, &s) == YUDI_UFS_POLICY && f.reads == 0); }

    f = good();
    CHECK("valid-open-keeps-described-disk",
          open_with(&f, &pol, &s) == YUDI_UFS_OK && s.open &&
          s.capability.disk_number == 3 && f.reads == 0);

    memset(out, 0xA5, sizeof(out));
    CHECK("aligned-read-chunked-exact",
          yudi_ufs_readonly_read(&s, 0, out, 16384, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_OK &&
          actual == 16384 && f.reads == 4 && f.last_disk == 3 &&
          out[0] == pattern(8192) && out[16383] == pattern(8192 + 16383));

    i = f.reads;
    memset(bounce, 0xA5, sizeof(bounce));
    CHECK("unaligned-head-tail-via-bounce",
          yudi_ufs_readonly_read(&s, 100, out, 5000, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_OK &&
          actual == 5000 && out[0] == pattern(8292) &&
          out[4999] == pattern(8292 + 4999) && f.reads > i);
    CHECK("bounce-cleared-after-success", all_zero(bounce, sizeof(bounce)));

    CHECK("short-signed-tail-readable",
          yudi_ufs_readonly_read(&s, 65536, out, 100, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_OK && actual == 100 &&
          out[99] == pattern(8192 + 65536 + 99));

    i = f.reads;
    CHECK("beyond-policy-zero-reads",
          yudi_ufs_readonly_read(&s, 65536, out, 101, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_RANGE &&
          f.reads == i && actual == 0);

    f.short_on_read = f.reads + 2;
    memset(out, 0xA5, sizeof(out)); memset(bounce, 0xA5, sizeof(bounce));
    CHECK("short-transfer-zeroes-everything",
          yudi_ufs_readonly_read(&s, 0, out, 16384, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_TRANSPORT &&
          actual == 0 && all_zero(out, 16384) && all_zero(bounce, sizeof(bounce)));

    f.short_on_read = 0; f.fail_on_read = f.reads + 3;
    memset(out, 0xA5, sizeof(out));
    CHECK("mid-error-zeroes-everything",
          yudi_ufs_readonly_read(&s, 0, out, 16384, bounce, sizeof(bounce),
                                 &actual) == YUDI_UFS_TRANSPORT &&
          actual == 0 && all_zero(out, 16384));

    yudi_ufs_readonly_close(&s);
    CHECK("closed-session-refused",
          !s.open && yudi_ufs_readonly_read(&s, 0, out, 512, bounce,
                                            sizeof(bounce), &actual) ==
                         YUDI_UFS_ARGUMENT);

    printf("TOTAL=%d PASS=%d FAIL=%d\n", total, passed, total - passed);
    return total == passed ? 0 : 1;
}
