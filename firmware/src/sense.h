#ifndef SENSE_H
#define SENSE_H

#define FW_VERSION        4

#define REPORT_ID_STATUS  1     // status report, input, D5 Next byte layout (big-endian)
#define STATUS_LEN        127   // payload bytes after the ID
#define REPORT_ID_CMD     2     // feature, 4 bytes: "DFU!" = erase page 0 and reset into the ROM bootloader
#define CMD_LEN           4
#define REPORT_ID_DIAG    4     // feature, 32 bytes: raw readings (see main.c tud_hid_get_report_cb)
#define DIAG_LEN          32

#endif
