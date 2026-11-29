long long a(void){return 0xc000000000000001LL;}
unsigned long long b(void){return 0x123456789abcdef0ULL;}
long long c(void){return 0x100000000LL;}
long long d(void){return -1LL;}
long long e(void){return 0x7fffffffLL;}
long long f(void){return 0x80000000LL;}
long long g(long long x){return x+0x100000001LL;}
long long h(void){return -2147483649LL;}
static const long long tab[2]={0x1122334455667788LL,5};
long long i(int k){return tab[k];}
