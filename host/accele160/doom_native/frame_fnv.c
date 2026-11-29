/* Host-side FNV-1a for the exact 64 KiB card frame. No PCI or card access. */
#include <stddef.h>
#include <stdint.h>

uint32_t accele160_frame_fnv32(const uint8_t *data, size_t length)
{
    uint32_t value = UINT32_C(2166136261);
    size_t i;
    if (data == NULL && length != 0) return 0;
    for (i = 0; i < length; ++i)
        value = (value ^ data[i]) * UINT32_C(16777619);
    return value;
}
