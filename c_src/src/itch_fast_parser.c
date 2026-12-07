#include "fairlead_simd.h"
#include <string.h>

/* ITCH 5.0 integers are big-endian (network byte order) on the wire. Read
 * them byte by byte so the result is correct on any host endianness. */
static uint16_t read_be16(const uint8_t *p) {
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static uint32_t read_be32(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}

static uint64_t read_be64(const uint8_t *p) {
    return ((uint64_t)read_be32(p) << 32) | read_be32(p + 4);
}

bool fairlead_parse_itch_add_order(const uint8_t *buffer, size_t length, fairlead_itch_add_order_t *out) {
    if (!buffer || length < sizeof(fairlead_itch_add_order_t) || !out) {
        return false;
    }

    if (buffer[0] != 'A') {
        return false;
    }

    /* Wire layout (36 bytes): type, locate, tracking, 48-bit timestamp,
     * order reference, side, shares, stock[8], price. */
    out->message_type = (char)buffer[0];
    out->stock_locate = read_be16(buffer + 1);
    out->tracking_number = read_be16(buffer + 3);
    memcpy(out->timestamp_bytes, buffer + 5, sizeof(out->timestamp_bytes));
    out->order_reference_number = read_be64(buffer + 11);
    out->buy_sell_indicator = (char)buffer[19];
    out->shares = read_be32(buffer + 20);
    memcpy(out->stock, buffer + 24, sizeof(out->stock));
    out->price = read_be32(buffer + 32);
    return true;
}
