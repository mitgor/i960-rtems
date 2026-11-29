#!/usr/bin/env python3
"""Exercise the real admission worker's shutdown races with a fake controller.

No hardware, module load or firmware command is used. Kernel build remains a
separate check; these tests cover command lifetime and submission ordering.
"""
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(__file__).with_name('admit_command.c').read_text()
WORKER = SOURCE[SOURCE.index('static void worker('):SOURCE.index('static ssize_t status_read(')]
PREAMBLE = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef uint8_t u8;
struct work_struct { int unused; };
struct completion { bool completed; };
#define DECLARE_COMPLETION_ONSTACK(n) struct completion n = {false}
#define MYRS_DCMD_TAG 1
#define MYRS_CMD_OP_IOCTL 0x20
#define NOTIFY_DONE 0
struct notifier_block { int (*notifier_call)(struct notifier_block *, unsigned long, void *); };
struct mutex { bool held; };
static struct mutex lock;
static void mutex_lock(struct mutex *m) { assert(!m->held); m->held = true; }
static void mutex_unlock(struct mutex *m) { assert(m->held); m->held = false; }
union myrs_cmd_mbox {
 struct { unsigned id, opcode; struct { bool no_autosense; } control; } common;
 unsigned words[16];
};
struct myrs_cmdblk {
 union myrs_cmd_mbox mbox;
 int status, residual, sense_len;
 struct completion *complete;
};
struct myrs_hba {
 struct myrs_cmdblk dcmd_blk;
 struct mutex dcmd_mutex;
 int monitor_work, queue_lock;
 union myrs_cmd_mbox *next_cmd_mbox, *prev_cmd_mbox1, *prev_cmd_mbox2;
 union myrs_cmd_mbox *last_cmd_mbox, *first_cmd_mbox;
 void (*write_cmd_mbox)(union myrs_cmd_mbox *, union myrs_cmd_mbox *);
 void (*get_cmd_mbox)(void *);
 void *io_base, *work_q;
};
static struct myrs_hba controller, *cs = &controller;
static union myrs_cmd_mbox ring[4];
static bool shutting_down, monitor_paused, submitted, done;
static int status = -1, residual = -1;
static u8 request[64];
static int phase, drains, submissions, resumes, waits;
static int admission_reboot(struct notifier_block *, unsigned long, void *);
#define spin_lock_irqsave(l, f) do { (void)(l); (f) = 0; } while (0)
#define spin_unlock_irqrestore(l, f) do { (void)(l); (void)(f); } while (0)
static void cancel_delayed_work_sync(int *work) {
 (void)work;
 assert(!lock.held && !cs->dcmd_mutex.held && !submitted);
 drains++;
 if (phase == 1) admission_reboot(NULL, 0, NULL);
}
static void put_mailbox(union myrs_cmd_mbox *dst, union myrs_cmd_mbox *src) {
 assert(drains == 1 && monitor_paused && lock.held && !shutting_down);
 *dst = *src;
 submissions++;
}
static void ring_doorbell(void *unused) { (void)unused; }
static void queue_delayed_work(void *q, int *work, int delay) {
 (void)q; (void)work; (void)delay;
 assert(lock.held && !shutting_down && !cs->dcmd_mutex.held);
 resumes++;
}
static void wait_for_completion(struct completion *c) {
 assert(!lock.held && cs->dcmd_mutex.held && submitted);
 waits++;
 if (phase == 2) {
  admission_reboot(NULL, 0, NULL);
  assert(!done && cs->dcmd_blk.complete == c && !c->completed);
 }
 /* Only this simulated firmware response completes the submitted command. */
 c->completed = true;
 cs->dcmd_blk.status = 0;
 cs->dcmd_blk.residual = 0;
 cs->dcmd_blk.complete = NULL;
}
'''
TEST = r'''
static void reset(int mode) {
 memset(&controller, 0, sizeof(controller));
 memset(ring, 0, sizeof(ring));
 memset(&lock, 0, sizeof(lock));
 phase = mode;
 drains = submissions = resumes = waits = 0;
 shutting_down = monitor_paused = submitted = done = false;
 status = residual = -1;
 cs->first_cmd_mbox = cs->next_cmd_mbox = &ring[0];
 cs->last_cmd_mbox = &ring[3];
 cs->prev_cmd_mbox1 = &ring[2]; cs->prev_cmd_mbox2 = &ring[3];
 cs->write_cmd_mbox = put_mailbox;
 cs->get_cmd_mbox = ring_doorbell;
}
int main(void) {
 (void)admission_reboot_notifier;
 /* Real finite return: pause before submit, wait, then restore stock monitor. */
 reset(0); worker(NULL);
 assert(done && submitted && !monitor_paused && status == 0);
 assert(drains == 1 && submissions == 1 && waits == 1 && resumes == 1);
 /* Shutdown during monitor drain: no mailbox submission or completion wait. */
 reset(1); worker(NULL);
 assert(done && !submitted && monitor_paused && status == -ESHUTDOWN);
 assert(submissions == 0 && waits == 0 && resumes == 0);
 /* Shutdown before worker runs: same no-submission guarantee. */
 reset(0); admission_reboot(NULL, 0, NULL); worker(NULL);
 assert(done && !submitted && status == -ESHUTDOWN && resumes == 0);
 /* Shutdown with pending firmware: notifier cannot complete/free the command;
  * after an actual response it must not restart stock monitoring. */
 reset(2); worker(NULL);
 assert(done && submitted && monitor_paused && shutting_down && status == 0);
 assert(submissions == 1 && waits == 1 && resumes == 0);
 assert(!lock.held && !cs->dcmd_mutex.held);
 puts("PASS: finite return, shutdown before worker, drain/submission race, pending-command lifetime");
}
'''
with tempfile.TemporaryDirectory(prefix='i960-shutdown-test-') as tmp:
    c = Path(tmp)/'test.c'
    binary = Path(tmp)/'test'
    c.write_text(PREAMBLE + WORKER + TEST)
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-Werror', str(c), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
