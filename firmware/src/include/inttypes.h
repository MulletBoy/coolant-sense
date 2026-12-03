// Freestanding stand-in for <inttypes.h> (for toolchains without newlib).
#ifndef SENSE_INTTYPES_H
#define SENSE_INTTYPES_H
#include <stdint.h>
#define PRId32 "ld"
#define PRIu32 "lu"
#define PRIx32 "lx"
#define PRIX32 "lX"
#define PRIu16 "u"
#define PRIx16 "x"
#define PRIu8  "u"
#define PRIx8  "x"
#endif
