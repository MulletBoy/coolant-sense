// USB descriptors. The USB vendor/product ID comes from the Makefile (USB_VID / USB_PID).
// The default 1209:0001 is the pid.codes test ID: fine on your own bench, but not unique.
#include "tusb.h"
#include "sense.h"

#ifndef USB_VID
#define USB_VID 0x1209
#endif
#ifndef USB_PID
#define USB_PID 0x0001
#endif

static tusb_desc_device_t const desc_device = {
    .bLength = sizeof(tusb_desc_device_t),
    .bDescriptorType = TUSB_DESC_DEVICE,
    .bcdUSB = 0x0200,
    .bDeviceClass = 0x00,
    .bDeviceSubClass = 0x00,
    .bDeviceProtocol = 0x00,
    .bMaxPacketSize0 = CFG_TUD_ENDPOINT0_SIZE,
    .idVendor = USB_VID,
    .idProduct = USB_PID,
    .bcdDevice = 0x0100 | FW_VERSION,
    .iManufacturer = 1,
    .iProduct = 2,
    .iSerialNumber = 3,
    .bNumConfigurations = 1,
};

uint8_t const *tud_descriptor_device_cb(void) { return (uint8_t const *)&desc_device; }

// Vendor-page HID: ID 1 = 127-byte status (input), ID 2 = 4-byte command (feature),
// ID 4 = 32-byte diagnostics (feature). See README "USB protocol".
static uint8_t const desc_hid_report[] = {
    0x06, 0x00, 0xFF,       // Usage Page (Vendor 0xFF00)
    0x09, 0x01,             // Usage (1)
    0xA1, 0x01,             // Collection (Application)
    0x15, 0x00,             //   Logical Minimum (0)
    0x26, 0xFF, 0x00,       //   Logical Maximum (255)
    0x75, 0x08,             //   Report Size (8)
    0x85, REPORT_ID_STATUS, //   Report ID (1)
    0x95, STATUS_LEN,       //   Report Count (127)
    0x09, 0x02,             //   Usage (2)
    0x81, 0x02,             //   Input (Data,Var,Abs)
    0x85, REPORT_ID_CMD,    //   Report ID (2)
    0x95, CMD_LEN,          //   Report Count (4)
    0x09, 0x03,             //   Usage (3)
    0xB1, 0x02,             //   Feature (Data,Var,Abs)
    0x85, REPORT_ID_DIAG,   //   Report ID (4)
    0x95, DIAG_LEN,         //   Report Count (32)
    0x09, 0x04,             //   Usage (4)
    0xB1, 0x02,             //   Feature (Data,Var,Abs)
    0xC0                    // End Collection
};

uint8_t const *tud_hid_descriptor_report_cb(uint8_t instance)
{
    (void)instance;
    return desc_hid_report;
}

#define CONFIG_TOTAL_LEN (TUD_CONFIG_DESC_LEN + TUD_HID_DESC_LEN)

static uint8_t const desc_configuration[] = {
    TUD_CONFIG_DESCRIPTOR(1, 1, 0, CONFIG_TOTAL_LEN, 0x00, 100),
    TUD_HID_DESCRIPTOR(0, 0, HID_ITF_PROTOCOL_NONE, sizeof(desc_hid_report), 0x81, 64, 10),
};

uint8_t const *tud_descriptor_configuration_cb(uint8_t index)
{
    (void)index;
    return desc_configuration;
}

static uint16_t desc_str[33];

uint16_t const *tud_descriptor_string_cb(uint8_t index, uint16_t langid)
{
    (void)langid;
    static const char *const strs[] = {"", "Coolant Sense", "Coolant Sense v1"};
    uint8_t n = 0;
    if (index == 0) {
        desc_str[1] = 0x0409;
        n = 1;
    } else if (index == 3) {
        // serial = the chip's 96-bit unique ID as 24 hex digits
        const uint8_t *uid = (const uint8_t *)0x1FFFF7AC;
        static const char hex[] = "0123456789ABCDEF";
        for (int i = 0; i < 12; i++) {
            desc_str[1 + n++] = hex[uid[i] >> 4];
            desc_str[1 + n++] = hex[uid[i] & 0xF];
        }
    } else if (index < sizeof(strs) / sizeof(strs[0])) {
        const char *s = strs[index];
        while (s[n] && n < 32) {
            desc_str[1 + n] = (uint8_t)s[n];
            n++;
        }
    } else {
        return NULL;
    }
    desc_str[0] = (uint16_t)((TUSB_DESC_STRING << 8) | (2 * n + 2));
    return desc_str;
}
