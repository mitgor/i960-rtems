#include "calib2.h"
unsigned char buf[C2_BYTES+64] __attribute__((aligned(16)));
unsigned entry(unsigned kind){ unsigned i; for(i=0;i<C2_BYTES/4;i++)((unsigned*)buf)[i]=i; return c2_run(kind, buf, C2_STEPS); }
