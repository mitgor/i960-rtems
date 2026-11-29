#include "../updater_service.h"

static unsigned char flash[ACCELE160_UPDATE_IMAGE_BYTES];
static unsigned char image[ACCELE160_UPDATE_IMAGE_BYTES];
static unsigned char data[ACCELE160_UPDATE_CHUNK_BYTES];
static unsigned int control[1024];
static accele160_update_service service;
static unsigned int writes;

static int copy_block(unsigned int offset, const unsigned char *bytes,
                      unsigned int length, void *context)
{
    unsigned int i;
    (void)context;
    if (offset != 0x40000u || length != 0x10000u) return 1;
    for (i = 0; i < length; ++i) flash[offset + i] = bytes[i];
    ++writes;
    return 0;
}

static int fail_block(unsigned int offset, const unsigned char *bytes,
                      unsigned int length, void *context)
{
    (void)offset;
    (void)bytes;
    (void)length;
    (void)context;
    return 1;
}

static int alias_block(unsigned int offset, const unsigned char *bytes,
                       unsigned int length, void *context)
{
    unsigned int i;
    (void)context;
    if (offset != 0x50000u || length != 0x10000u) return 1;
    for (i = 0; i < length; ++i) flash[offset + i] = bytes[i];
    flash[0x10000] ^= 1u; /* model an unintended hardware address alias */
    return 0;
}

int main(void)
{
    unsigned int i;
    accele160_update_service_init(&service, control);
    for (i = 0; i < ACCELE160_UPDATE_IMAGE_BYTES; ++i)
        flash[i] = image[i] = 0xffu;
    image[0x40123] = 0x42u;
    service.updater.buffer = image;
    service.updater.flash = flash;
    service.updater.state = 2u;
    accele160_sha256(flash, ACCELE160_UPDATE_IMAGE_BYTES,
                     service.updater.base_sha256);
    accele160_sha256(image, ACCELE160_UPDATE_IMAGE_BYTES,
                     service.updater.target_sha256);

    control[1] = 1u;
    control[3] = ACCELE160_UPDATE_CMD_APPLY;
    accele160_update_service_poll(&service, control, data, image, flash, 0, 0);
    if (control[2] != 1u || control[7] != ACCELE160_UPDATE_NO_WRITER ||
        control[8] != 2u || writes != 0u || flash[0x40123] != 0xffu) return 1;

    control[1] = 2u;
    accele160_update_service_poll(&service, control, data, image, flash,
                                  copy_block, 0);
    if (control[2] != 2u || control[7] != ACCELE160_UPDATE_OK ||
        control[8] != 3u || writes != 1u || flash[0x40123] != 0x42u) return 2;

    control[1] = 3u;
    accele160_update_service_poll(&service, control, data, image, flash,
                                  copy_block, 0);
    if (control[2] != 3u || control[7] != ACCELE160_UPDATE_STATE ||
        writes != 1u) return 3;

    image[0x50001] = 0x21u;
    service.updater.state = 2u;
    accele160_sha256(flash, ACCELE160_UPDATE_IMAGE_BYTES,
                     service.updater.base_sha256);
    accele160_sha256(image, ACCELE160_UPDATE_IMAGE_BYTES,
                     service.updater.target_sha256);
    control[1] = 4u;
    accele160_update_service_poll(&service, control, data, image, flash,
                                  fail_block, 0);
    if (control[2] != 4u || control[7] != ACCELE160_UPDATE_WRITE_FAILED ||
        control[8] != 4u || flash[0x50001] != 0xffu) return 4;
    control[1] = 5u;
    control[3] = ACCELE160_UPDATE_CMD_ABORT;
    accele160_update_service_poll(&service, control, data, image, flash, 0, 0);
    if (control[2] != 5u || control[7] != ACCELE160_UPDATE_STATE ||
        control[8] != 4u) return 5;
    service.updater.state = 2u;
    control[1] = 6u;
    control[3] = ACCELE160_UPDATE_CMD_APPLY;
    accele160_update_service_poll(&service, control, data, image, flash,
                                  alias_block, 0);
    if (control[2] != 6u || control[7] != ACCELE160_UPDATE_VERIFY_FAILED ||
        control[8] != 4u || flash[0x10000] != 0xfeu) return 6;
    return 0;
}
