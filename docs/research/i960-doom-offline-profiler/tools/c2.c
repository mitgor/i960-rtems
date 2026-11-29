#include "calib2.h"
unsigned char buf[C2_BYTES+64];
unsigned entry(unsigned kind){ return c2_run(kind, buf); }
