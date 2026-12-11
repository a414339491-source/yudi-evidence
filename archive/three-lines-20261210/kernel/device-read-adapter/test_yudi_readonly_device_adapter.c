/* Host tests for the isolated adapter draft only. The in-memory
 * source and manually assembled read-sublayer view live in this test
 * file and are not production inputs. No key is generated: full
 * envelope authentication is tested only as a real vr_open()
 * rejection, while reads use the real vr_verify_block() over public
 * synthetic bytes. */
#include "yudi_readonly_device_adapter_draft.h"
#include <openssl/evp.h>
#include <stdio.h>
#include <string.h>

static int ran, passed;
#define CHECK(name, expr) do { \
    ++ran; \
    if (expr) { ++passed; printf("PASS %s\n", name); } \
    else printf("FAIL %s\n", name); \
} while (0)

static int test_sha256(const void *data, size_t bytes, uint8_t out[32])
{
    unsigned int n = 0;
    return EVP_Digest(data, bytes, out, &n, EVP_sha256(), NULL) == 1 && n == 32;
}
static int test_rsa_reject(const uint8_t key[VR_KEY_BYTES],
                           const uint8_t digest[32],
                           const uint8_t sig[VR_SIGNATURE_BYTES])
{
    (void)key; (void)digest; (void)sig;
    return 0;
}

struct memory_source {
    uint8_t *bytes;
    size_t length;
    size_t shorten;
};
static int memory_read(void *ctx, uint64_t offset, void *out, size_t bytes,
                       size_t *actual)
{
    struct memory_source *m = ctx;
    if (offset > m->length || bytes > m->length - offset)
        return -1;
    *actual = bytes > m->shorten ? bytes - m->shorten : 0;
    memcpy(out, m->bytes + offset, *actual);
    return 0;
}

static bool all_zero(const uint8_t *p, size_t n)
{
    for (size_t i = 0; i < n; ++i)
        if (p[i]) return false;
    return true;
}

int main(void)
{
    const struct vr_crypto crypto = {test_sha256, test_rsa_reject};
    struct vr_view a = {0}, b = {0};
    a.image_bytes = 8192; a.block_count = 2; a.generation = 1;
    b.image_bytes = 4096; b.block_count = 1; b.generation = 1;
    const struct vr_view *headers[2] = {&a, &b};
    struct yudi_device_limits limits = {1u << 20, 4096};
    struct yudi_window_placement p[2] = {
        {"OS", 4096, 16384, 544 + 64},
        {"SystemOS", 20480, 28672, 544 + 32},
    };
    CHECK("placements_valid",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_OK);
    p[1].name = "OS";
    CHECK("duplicate_name_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_PLACEMENT);
    p[1].name = "SystemOS"; p[1].image_offset = 16384;
    CHECK("cross_overlap_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_PLACEMENT);
    p[1].image_offset = 20480; p[0].envelope_bytes++;
    CHECK("envelope_size_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_PLACEMENT);
    p[0].envelope_bytes--; p[0].image_offset += 512;
    CHECK("unaligned_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_PLACEMENT);
    p[0].image_offset -= 512; p[1].envelope_offset = (1u << 20) - 4096;
    p[1].envelope_bytes = 544 + 32;
    limits.device_bytes = (1u << 20) - 4096;
    CHECK("beyond_device_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_PLACEMENT);
    limits.device_bytes = 1u << 20; limits.transport_lba_bytes = 8192;
    CHECK("bad_lba_rejected",
          yudi_validate_window_placements(&limits, p, headers, 2) == YUDI_READ_ARGUMENT);

    static uint8_t device[65536];
    for (size_t i = 0; i < sizeof(device); ++i)
        device[i] = (uint8_t)(i * 37u + 11u);
    struct memory_source memory = {device, sizeof(device), 0};
    struct yudi_read_source source = {memory_read, &memory};
    struct yudi_window_placement one = {"OS", 8192, 32768, 544 + 64};
    uint8_t envelope[544 + 64];
    CHECK("envelope_fetch_exact",
          yudi_window_fetch_envelope(&source, &one, envelope, sizeof(envelope)) == YUDI_READ_OK &&
          memcmp(envelope, device + 32768, sizeof(envelope)) == 0);
    memory.shorten = 1; memset(envelope, 0xa5, sizeof(envelope));
    CHECK("envelope_short_zeroed",
          yudi_window_fetch_envelope(&source, &one, envelope, sizeof(envelope)) == YUDI_READ_TRANSPORT &&
          all_zero(envelope, sizeof(envelope)));
    memory.shorten = 0;

    memset(envelope, 0, sizeof(envelope));
    uint8_t key[VR_KEY_BYTES] = {0};
    struct yudi_prepared_window prepared;
    memset(&prepared, 0xa5, sizeof(prepared));
    int vr_status = -99;
    CHECK("unsigned_envelope_rejected",
          yudi_window_authenticate_envelope(&one, &a, envelope, sizeof(envelope),
                                            key, 1, &crypto, &prepared,
                                            &vr_status) == YUDI_READ_UNAUTHENTICATED &&
          vr_status == VR_FORMAT && !prepared.authenticated);

    /* Read sublayer only: 8704 signed-shape bytes, three policy
     * blocks, hashes of public synthetic bytes. */
    static uint8_t hashes[96];
    const uint64_t image_bytes = 8704;
    for (uint64_t i = 0; i < 3; ++i) {
        uint64_t off = i * 4096;
        size_t n = image_bytes - off < 4096 ? (size_t)(image_bytes - off) : 4096;
        test_sha256(device + 8192 + off, n, hashes + i * 32);
    }
    memset(&prepared, 0, sizeof(prepared));
    prepared.authenticated = true;
    prepared.placement = one;
    prepared.view.hashes = hashes;
    prepared.view.image_bytes = image_bytes;
    prepared.view.block_count = 3;
    prepared.view.generation = 1;
    uint8_t bounce[4096], out[1024];

    CHECK("read_crossing_policy_blocks",
          yudi_verified_read_512(&prepared, &source, &crypto, 7, 2,
                                 out, sizeof(out), bounce, sizeof(bounce)) == YUDI_READ_OK &&
          memcmp(out, device + 8192 + 3584, sizeof(out)) == 0);
    CHECK("read_short_final_block",
          yudi_verified_read_512(&prepared, &source, &crypto, 16, 1,
                                 out, 512, bounce, sizeof(bounce)) == YUDI_READ_OK &&
          memcmp(out, device + 8192 + 8192, 512) == 0);
    device[8192 + 4096] ^= 1; memset(out, 0xa5, sizeof(out));
    CHECK("bad_later_block_zeroes_all",
          yudi_verified_read_512(&prepared, &source, &crypto, 7, 2,
                                 out, sizeof(out), bounce, sizeof(bounce)) == YUDI_READ_BLOCK &&
          all_zero(out, sizeof(out)));
    device[8192 + 4096] ^= 1; memory.shorten = 1; memset(out, 0xa5, sizeof(out));
    CHECK("short_read_zeroes_all",
          yudi_verified_read_512(&prepared, &source, &crypto, 0, 1,
                                 out, 512, bounce, sizeof(bounce)) == YUDI_READ_TRANSPORT &&
          all_zero(out, 512));
    memory.shorten = 0;
    CHECK("range_beyond_image_rejected",
          yudi_verified_read_512(&prepared, &source, &crypto, 17, 1,
                                 out, 512, bounce, sizeof(bounce)) == YUDI_READ_RANGE);
    prepared.authenticated = false;
    CHECK("unauthenticated_window_rejected",
          yudi_verified_read_512(&prepared, &source, &crypto, 0, 1,
                                 out, 512, bounce, sizeof(bounce)) == YUDI_READ_ARGUMENT);
    prepared.authenticated = true;
    CHECK("output_size_mismatch_rejected",
          yudi_verified_read_512(&prepared, &source, &crypto, 0, 1,
                                 out, 511, bounce, sizeof(bounce)) == YUDI_READ_ARGUMENT);

    printf("TOTAL=%d PASS=%d FAIL=%d\n", ran, passed, ran - passed);
    return ran == passed ? 0 : 1;
}
