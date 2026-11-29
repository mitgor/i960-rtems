/* Compile from the repository root: -I. */
#include "game/doom/runtime/cache_bench/bench.h"
unsigned src[CB_WORDS+8] , dst[CB_WORDS+8];
unsigned entry(unsigned kind){ return cb_run(kind, src+4, dst+4); }
