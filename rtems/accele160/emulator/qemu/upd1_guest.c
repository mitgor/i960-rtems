/* Linux guest exercise of the real sysfs BAR0 and PCI config interfaces.
 * Test-only: accepts an image and SHA values from its initramfs; no flash
 * command exists in UPD1. Build as a static x86_64 Linux executable. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define CONFIG "/sys/bus/pci/devices/0000:00:05.1/config"
#define RESOURCE "/sys/bus/pci/devices/0000:00:05.1/resource0"
#define PAGE 0x1000u
#define IMAGE 0x100000u

static int cfg;
static volatile uint32_t *bar;
static uint32_t sequence;

static void die(const char *why)
{
    fprintf(stderr, "UPD1 guest: %s errno=%d\n", why, errno);
    exit(2);
}

static void map_page(uint32_t value)
{
    uint32_t seen;
    if (pwrite(cfg,&value,4,0x44)!=4 || pread(cfg,&seen,4,0x44)!=4 || seen!=value)
        die("PIATVR remap failed");
}

static uint32_t word(unsigned index) { return bar[PAGE/4u+index]; }
static void put(unsigned index,uint32_t value) { bar[PAGE/4u+index]=value; }

static uint32_t fnv(const unsigned char *data)
{
    uint32_t h=2166136261u;
    for (unsigned i=0;i<PAGE;++i) h=(h^data[i])*16777619u;
    return h;
}

static void digest_words(unsigned offset,const char *hex)
{
    if (strlen(hex)!=64) die("digest is not 64 hex characters");
    for (unsigned i=0;i<32;i+=4) {
        uint32_t value=0;
        for (unsigned j=0;j<4;++j) {
            unsigned byte;
            if (sscanf(hex+2*(i+j),"%2x",&byte)!=1) die("invalid digest");
            value|=(uint32_t)byte<<(8*j);
        }
        bar[(PAGE+offset+i)/4]=value;
    }
}

static void submit(uint32_t command,uint32_t index,uint32_t length,uint32_t checksum,
                   uint32_t expected_state,uint32_t expected_next)
{
    map_page(0xc0800000u);
    if (word(1)!=sequence || word(2)!=sequence || sequence==0xffffffffu)
        die("pending or exhausted sequence");
    put(3,command);put(4,index);put(5,length);put(6,checksum);
    put(1,++sequence);
    /* The test-only QEMU device steps the i960 at the sequence write. */
    if (word(2)!=sequence || word(7)!=0 || word(8)!=expected_state ||
        word(9)!=expected_next) {
        fprintf(stderr,"UPD1 command %u seq=%u ack=%u result=%u state=%u next=%u\n",
            command,sequence,word(2),word(7),word(8),word(9));
        exit(3);
    }
}

int main(int argc,char **argv)
{
    int resource;
    uint32_t original;
    int rc=0;
    if (argc<2) die("usage: upd1_guest abort | stage COUNT TARGET BASE_SHA TARGET_SHA");
    cfg=open(CONFIG,O_RDWR);
    if (cfg<0 || pread(cfg,&original,4,0x44)!=4 ||
        (strcmp(argv[1],"abort") ? original!=0xc0000000u :
         (original!=0xc0000000u && original!=0xc0800000u && original!=0xc0802000u)))
        die("unexpected PCI config baseline");
    resource=open(RESOURCE,O_RDWR|O_SYNC);
    if (resource<0) die("open resource0");
    bar=mmap(NULL,8192,PROT_READ|PROT_WRITE,MAP_SHARED,resource,0);
    if (bar==MAP_FAILED) die("mmap resource0");
    map_page(0xc0800000u);
    if (word(0)!=0x31445055u || word(10)!=2u || word(1)!=word(2))
        die("UPD1 v2 absent or command pending");
    sequence=word(2);
    if (!strcmp(argv[1],"abort")) {
        if (argc!=2 || word(8)==4u) die("abort refused");
        submit(4,0,0,0,0,0);
        printf("__UPD1_ABORT__ seq=%u state=%u next=%u\n",sequence,word(8),word(9));
    } else if (!strcmp(argv[1],"stage") || !strcmp(argv[1],"stage-crash")) {
        unsigned count;
        unsigned char *target;
        int input;
        if (argc!=6 || sscanf(argv[2],"%u",&count)!=1 || count>256u ||
            (word(8)!=0 || word(9)!=0)) die("invalid stage arguments/state");
        target=malloc(IMAGE);
        if (!target) die("allocate target");
        input=open(argv[3],O_RDONLY);
        if (input<0) die("open target");
        for (unsigned at=0;at<IMAGE;) {
            ssize_t got=read(input,target+at,IMAGE-at);
            if (got<=0) die("read target");
            at+=(unsigned)got;
        }
        close(input);
        digest_words(128,argv[4]);digest_words(160,argv[5]);
        submit(1,0,0,0,1,0);
        for (unsigned i=0;i<count;++i) {
            const unsigned char *chunk=target+i*PAGE;
            map_page(0xc0802000u);
            for (unsigned at=0;at<PAGE;at+=4) {
                uint32_t value;
                memcpy(&value,chunk+at,4);
                bar[PAGE/4+at/4]=value;
            }
            submit(2,i,PAGE,fnv(chunk),1,i+1);
        }
        if (!strcmp(argv[1],"stage-crash")) {
            map_page(0xc0802000u);
            printf("__UPD1_INTERRUPTED__ chunks=%u seq=%u\n",count,sequence);
            fflush(stdout);
            _exit(0); /* leave PCI mapping and RAM session as a killed host would */
        }
        if (count==256u) submit(3,0,0,0,2,256);
        printf("__UPD1_STAGE__ chunks=%u seq=%u state=%u next=%u\n",
            count,sequence,word(8),word(9));
        free(target);
    } else die("unknown command");
    map_page(0xc0000000u);
    if (pread(cfg,&original,4,0x44)!=4 || original!=0xc0000000u)
        die("PIATVR restoration failed");
    munmap((void *)bar,8192);
    close(resource);close(cfg);
    return rc;
}
