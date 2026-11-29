#ifndef ACCELE160_DOOM_RAM_APP1_H
#define ACCELE160_DOOM_RAM_APP1_H

/* APP1 occupies control words 128..143 of the RAM1 control page. The resident
 * RAM1 service owns words 0..39 and does not touch this app-owned range. */
#define APP1_BASE_WORD 128u
#define APP1_MAGIC 0x31505041u /* APP1 */
#define APP1_VERSION 1u
#define APP1_READY 1u
#define APP1_STOPPED 2u
#define APP1_FAULT 3u
#define APP1_PING 1u
#define APP1_STOP 2u
#define APP1_WAD_PROBE 3u
#define APP1_PING_XOR 0xa960d00du
#define APP1_RETURN_OK 0x9601a001u
#define APP1_RETURN_TIMEOUT 0x9601a002u
#define APP1_RETURN_ORDER 0x9601a003u

/* Relative words: magic, version, epoch, state, host sequence, command,
 * argument, card ACK sequence, result, card heartbeat, error, app stack SP. */
enum app1_word {
    APP1_W_MAGIC, APP1_W_VERSION, APP1_W_EPOCH, APP1_W_STATE,
    APP1_W_HOST_SEQ, APP1_W_COMMAND, APP1_W_ARGUMENT, APP1_W_ACK,
    APP1_W_RESULT, APP1_W_HEARTBEAT, APP1_W_ERROR, APP1_W_STACK_SP
};

/* WAD1 is a card-initiated request/reply at control words 160..170. The
 * 4 KiB reply lives in the former RAM1 upload page at 0xc0807000. */
#define WAD1_BASE_WORD 160u
#define WAD1_MAGIC 0x31444157u /* WAD1 */
#define WAD1_VERSION 1u
#define WAD1_PENDING 1u
#define WAD1_DONE 2u
#define WAD1_BYTES 4096u
#if defined(DOOM_CACHE_UPPER) || defined(DOOM_LOWER_APP_PAGES)
#define WAD1_DATA_ADDRESS 0xc0707000u
#else
#define WAD1_DATA_ADDRESS 0xc0807000u
#endif
enum wad1_word {
    WAD1_W_MAGIC, WAD1_W_VERSION, WAD1_W_EPOCH, WAD1_W_REQUEST_SEQ,
    WAD1_W_OFFSET, WAD1_W_LENGTH, WAD1_W_REPLY_SEQ, WAD1_W_REPLY_LENGTH,
    WAD1_W_REPLY_FNV, WAD1_W_ERROR, WAD1_W_STATE
};

/* ENG1 is a one-shot Doom 2 run record at control words 192..207. The host
 * supplies monotonic milliseconds and acknowledges the first complete frame.
 * The card never reuses that frame before the exact ACK. */
#define ENG1_BASE_WORD 192u
#define ENG1_MAGIC 0x31474e45u /* ENG1 */
#ifdef DOOM_SELECT_FRAME_FNV
#define ENG1_VERSION 2u
/* The host requests an interval before RUN. The card echoes its latched value
 * before READY. Word indices are relative to the ENG1 control block. */
#define ENG1_W_FNV_REQUEST 28u
#define ENG1_W_FNV_INTERVAL 29u
#define ENG1_FNV_PERIOD 32u
#else
#define ENG1_VERSION 1u
#endif
#define ENG1_READY 1u
#define ENG1_RUNNING 2u
#define ENG1_FRAME 3u
#define ENG1_FINISHED 4u
#define ENG1_FAULT 5u
#define ENG1_STOP 0x504f5453u
enum eng1_word {
    ENG1_W_MAGIC, ENG1_W_VERSION, ENG1_W_EPOCH, ENG1_W_STATE,
    ENG1_W_HOST_MS, ENG1_W_HOST_STOP, ENG1_W_FRAME_SEQ, ENG1_W_FRAME_ACK,
    ENG1_W_FRAME_ADDRESS, ENG1_W_FRAME_FNV, ENG1_W_ENGINE_RETURN,
    ENG1_W_READS, ENG1_W_ERROR, ENG1_W_STACK_SP, ENG1_W_ENGINE_FILE_FNV,
    ENG1_W_ENGINE_RESULT_ADDRESS
};
/* ENG1 words 208..219 hold the copied 12-word engine result after return. */
#define ENG1_RESULT_WORD 208u
#define ENG1_STAGE_ADDRESS 0xc07d1000u
#define ENG1_STAGE_STRIDE 8192u
/* Single producer/single consumer key event: seq, value, card ACK. */
#define ENG1_KEY_WORD 224u

#endif
