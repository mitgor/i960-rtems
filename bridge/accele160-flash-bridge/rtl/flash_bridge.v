// AcceleRAID 160 flash bridge - bridge controller logic (rev A)
// Target: Lattice iCE40HX4K-TQ144 (see flash_bridge_top_ice40.v). Plain Verilog-2001.
//
// Role: loader (SPI -> SRAM), CRC-32 verifier, arm/connect state machine,
// card-side flash-command monitor / optional Intel command emulation, trace FIFO.
// The FPGA is NOT in the array-read path: SRAM address/data/CE# connect to the
// card through the bus switch; OE# passes one external OR gate.
//
// External hardware interlocks this logic relies on (see DESIGN.md section 4):
//   sw_oe_n  = NAND3(card_pg, connect_req, allow)      bus switch enable, active low
//   SRAM_WE# = NAND2(we_req, sw_oe_n)                  no SRAM write while connected
//   SRAM_OE# = OR2(e_oe_n, override)                   override can only disable SRAM
//   all ea/ed/e_ce_n/e_oe_n FPGA pins go through 330 ohm series resistors
`default_nettype none
module flash_bridge #(
    parameter AW = 20                 // SRAM address width (20 = 1 MiB). Smaller only for simulation.
)(
    input  wire          clk,         // 50 MHz (period must stay < 50 ns, see DESIGN.md 6.3)
    input  wire          rst_n,       // power-on reset, async assert
    // management SPI, mode 0, MSB first, <= 4 MHz
    input  wire          spi_sck,
    input  wire          spi_cs_n,
    input  wire          spi_mosi,
    output wire          spi_miso,
    // hardware sense inputs
    input  wire          mode_sram,   // SW1 pole D: 1 = SRAM position, 0 = STOCK
    input  wire          allow,       // SW1 pole C / JP1: hardware permits closing the bus switch
    input  wire          card_pg,     // card VCC in range (supervisor)
    input  wire          sw_oe_n,     // actual bus switch enable net (0 = card connected)
    // card-side monitor inputs (only meaningful while connected; pulled up otherwise)
    input  wire          mon_ce_n,    // card CE# (tapped before SW1)
    input  wire          mon_we_n,
    input  wire          mon_rp_n,
    // bridge-side SRAM bus
    inout  wire [AW-1:0] ea,
    inout  wire [7:0]    ed,
    output wire          e_ce_n,      // tri-state; only driven while loader owns the bus
    inout  wire          e_oe_n,      // loader drives it in LOAD; card drives it when connected
    output wire          we_req,      // active high write request (hardware gated)
    output wire          override,    // 1 = hold SRAM outputs off (FPGA answers the read)
    output wire          connect_req, // request to close the bus switch (hardware ANDed)
    // indicators
    output wire          led_ready,   // image verified and armed
    output wire          led_serve,   // card connected and being served / monitored
    output wire          led_load,
    output wire          led_fault
);
    // ---------------------------------------------------------------- constants
    localparam [2:0] S_INVALID = 3'd0, S_LOAD = 3'd1, S_CRC = 3'd2,
                     S_VERIFIED = 3'd3, S_ARMED = 3'd4, S_FAULT = 3'd7;
    localparam [2:0] C_ARRAY = 3'd0, C_ID = 3'd1, C_STATUS = 3'd2,
                     C_PGM = 3'd3, C_ERASE = 3'd4, C_LOCK = 3'd5;
    localparam [7:0] OP_STATUS = 8'h01, OP_WRITE = 8'h02, OP_READ = 8'h03, OP_CMD = 8'h04,
                     OP_EXPECT = 8'h05, OP_TRACE = 8'h06, OP_CONFIG = 8'h07, OP_TAG = 8'h08;
    localparam [7:0] PROTO_ID = 8'hB1;

    function [31:0] crc32_byte(input [31:0] c, input [7:0] d);
        integer i; reg [31:0] x;
        begin
            x = c ^ {24'b0, d};
            for (i = 0; i < 8; i = i + 1) x = x[0] ? ((x >> 1) ^ 32'hEDB88320) : (x >> 1);
            crc32_byte = x;
        end
    endfunction

    // ---------------------------------------------------------------- synchronisers
    reg [2:0] sck_s, cs_s; reg [1:0] mosi_s;
    reg [1:0] mode_s, allow_s, pg_s, swo_s;
    reg [3:0] m0, m1;                       // {we_n, ce_n, oe_n, rp_n}
    reg [AW-1:0] a0, a1; reg [7:0] d0, d1;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            sck_s <= 0; cs_s <= 3'b111; mosi_s <= 0;
            mode_s <= 0; allow_s <= 0; pg_s <= 0; swo_s <= 2'b11;
            m0 <= 4'hF; m1 <= 4'hF; a0 <= 0; a1 <= 0; d0 <= 0; d1 <= 0;
        end else begin
            sck_s <= {sck_s[1:0], spi_sck}; cs_s <= {cs_s[1:0], spi_cs_n};
            mosi_s <= {mosi_s[0], spi_mosi};
            mode_s <= {mode_s[0], mode_sram}; allow_s <= {allow_s[0], allow};
            pg_s <= {pg_s[0], card_pg};       swo_s <= {swo_s[0], sw_oe_n};
            m0 <= {mon_we_n, mon_ce_n, e_oe_n, mon_rp_n}; m1 <= m0;
            a0 <= ea; a1 <= a0; d0 <= ed; d1 <= d0;
        end
    wire mode_q = mode_s[1], pg_q = pg_s[1];
    wire connected = ~swo_s[1];
    wire sck_rise = (sck_s[2:1] == 2'b01), sck_fall = (sck_s[2:1] == 2'b10);
    wire cs_n = cs_s[1], mosi = mosi_s[1];

    // ---------------------------------------------------------------- state
    reg [2:0]  bstate, cstate;
    reg [3:0]  fault, cmd_err;
    reg        mon_en, emu_en, wr_ok, crc_valid, expect_set;
    reg [31:0] crc, crc_final, crc_expect;
    reg [7:0]  sr;
    reg [31:0] rd_count, wr_count;
    reg [7:0]  tag [0:31];
    reg [37:0] tick;

    wire serving  = (bstate == S_ARMED) & mode_q & connected;
    wire ldr_own  = (bstate == S_LOAD || bstate == S_CRC || bstate == S_VERIFIED)
                    & mode_q & ~connected;
    assign connect_req = (bstate == S_ARMED & mode_q) | (mon_en & ~mode_q & bstate != S_FAULT);
    assign override    = serving & emu_en & (cstate != C_ARRAY);

    // ---------------------------------------------------------------- SRAM access engine
    reg        m_busy, m_wr;
    reg [2:0]  m_cnt;
    reg [AW-1:0] maddr;
    reg [7:0]  m_wdata, rd_data;
    reg        m_done;                         // 1-clk pulse
    reg        req_wr, req_rd;                 // 1-clk pulses from SPI / CRC logic
    wire       m_ce   = m_busy;
    wire       m_oe   = m_busy & ~m_wr;
    wire       m_dout = m_busy & m_wr;         // drive write data for the whole write cycle
    assign we_req = m_busy & m_wr & (m_cnt == 3'd2 || m_cnt == 3'd3) & ldr_own;

    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin m_busy <= 0; m_wr <= 0; m_cnt <= 0; m_done <= 0; rd_data <= 0; end
        else begin
            m_done <= 0;
            if (!ldr_own) begin m_busy <= 0; m_cnt <= 0; end
            else if (!m_busy) begin
                if (req_wr | req_rd) begin m_busy <= 1; m_wr <= req_wr; m_cnt <= 0; end
            end else begin
                m_cnt <= m_cnt + 3'd1;
                if (m_cnt == 3'd5) begin
                    m_busy <= 0; m_done <= 1;
                    if (!m_wr) rd_data <= ed;  // SRAM has driven for 5 clk (~94 ns)
                end
            end
        end

    // ---------------------------------------------------------------- pin drivers
    wire ovr_drive = override & ~mon_ce_n & ~e_oe_n;        // combinational, pin to pin
    wire [7:0] id_byte = (ea[1:0] == 2'd0) ? 8'h89 : (ea[1:0] == 2'd1) ? 8'hA6 : 8'h00;
    wire [7:0] ovr_data = (cstate == C_ID) ? id_byte : sr;
    assign ea     = ldr_own ? maddr : {AW{1'bz}};
    assign ed     = (ldr_own & m_dout) ? m_wdata : ovr_drive ? ovr_data : 8'bz;
    assign e_ce_n = ldr_own ? ~m_ce : 1'bz;
    assign e_oe_n = ldr_own ? ~m_oe : 1'bz;
    assign led_ready = (bstate == S_ARMED);
    assign led_serve = connected & (serving | (mon_en & ~mode_q));
    assign led_load  = (bstate == S_LOAD) | (bstate == S_CRC);
    assign led_fault = (bstate == S_FAULT);

    // ---------------------------------------------------------------- trace FIFO (512 x 64)
    reg [63:0] tr_mem [0:511];
    reg [9:0]  tr_wp, tr_rp;
    reg        tr_ovf;
    reg [63:0] tr_head, tr_cur;
    reg        tr_ne, tr_had;
    wire [9:0] tr_cnt  = tr_wp - tr_rp;
    wire       tr_full = tr_cnt[9];
    reg        tr_push; reg [63:0] tr_din;
    reg        tr_pop, tr_clear;
    always @(posedge clk) begin
        if (tr_push & ~tr_full) tr_mem[tr_wp[8:0]] <= tr_din;
        tr_head <= tr_mem[tr_rp[8:0]];
        tr_ne   <= (tr_cnt != 0);
    end
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin tr_wp <= 0; tr_rp <= 0; tr_ovf <= 0; end
        else if (tr_clear) begin tr_wp <= 0; tr_rp <= 0; tr_ovf <= 0; end
        else begin
            if (tr_push) begin if (tr_full) tr_ovf <= 1; else tr_wp <= tr_wp + 10'd1; end
            if (tr_pop && tr_cnt != 0) tr_rp <= tr_rp + 10'd1;
        end

    // ---------------------------------------------------------------- card-side monitor / command emulation
    wire c_we_n = m1[3], c_ce_n = m1[2], c_oe_n = m1[1], c_rp_n = m1[0];
    wire wr_act = connected & ~c_we_n & ~c_ce_n;
    wire rd_act = connected & c_we_n & ~c_ce_n & ~c_oe_n;
    reg  wr_act_d, rd_act_d, rp_d, pg_d, first_rd;
    reg [AW-1:0] wa; reg [7:0] wdat;
    wire wr_done = wr_act_d & ~wr_act;
    wire [19:0] wa20 = wa, a120 = a1;

    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            wr_act_d <= 0; rd_act_d <= 0; rp_d <= 1; pg_d <= 0; first_rd <= 0;
            wa <= 0; wdat <= 0; cstate <= C_ARRAY; sr <= 8'h80;
            rd_count <= 0; wr_count <= 0; tick <= 0; tr_push <= 0; tr_din <= 0;
        end else begin
            tick <= tick + 38'd1;
            wr_act_d <= wr_act; rd_act_d <= rd_act; rp_d <= c_rp_n; pg_d <= pg_q;
            if (wr_act) begin wa <= a1; wdat <= d1; end
            tr_push <= 0;
            // event log, one entry per clock, priority: write > reset edges > power edges > first read
            if (wr_done) begin
                tr_push <= 1; tr_din <= {4'd1, wa20, wdat, tick[37:6]}; wr_count <= wr_count + 1;
            end else if (connected & (rp_d != c_rp_n)) begin
                tr_push <= 1; tr_din <= {c_rp_n ? 4'd3 : 4'd2, 20'd0, 8'd0, tick[37:6]};
            end else if (pg_d != pg_q) begin
                tr_push <= 1; tr_din <= {pg_q ? 4'd4 : 4'd5, 20'd0, 8'd0, tick[37:6]};
            end else if (rd_act & ~rd_act_d & first_rd) begin
                tr_push <= 1; tr_din <= {4'd6, a120, 8'd0, tick[37:6]}; first_rd <= 0;
            end
            if (rd_act & ~rd_act_d) rd_count <= rd_count + 1;
            if (connected & c_rp_n & ~rp_d) first_rd <= 1;
            if (pg_q & ~pg_d) begin first_rd <= 1; rd_count <= 0; wr_count <= 0; end
            // Intel 28F008S3 command user interface (subset, no real program/erase)
            if (!serving || !emu_en || !c_rp_n) begin cstate <= C_ARRAY; sr <= 8'h80; end
            else if (wr_done) case (cstate)
                C_PGM:   begin cstate <= C_STATUS; if (!wr_ok) sr <= sr | 8'h18; end
                C_ERASE: begin cstate <= C_STATUS;
                               if (wdat != 8'hD0) sr <= sr | 8'h30; else if (!wr_ok) sr <= sr | 8'h28; end
                C_LOCK:  begin cstate <= C_STATUS;
                               if (wdat == 8'h01 || wdat == 8'hF1) begin if (!wr_ok) sr <= sr | 8'h18; end
                               else if (wdat == 8'hD0) begin if (!wr_ok) sr <= sr | 8'h28; end
                               else sr <= sr | 8'h30; end
                default: case (wdat)
                    8'hFF: cstate <= C_ARRAY;
                    8'h90: cstate <= C_ID;
                    8'h70: cstate <= C_STATUS;
                    8'h50: sr <= 8'h80;
                    8'h40, 8'h10: cstate <= C_PGM;
                    8'h20: cstate <= C_ERASE;
                    8'h60: cstate <= C_LOCK;
                    8'hB0: cstate <= C_STATUS;
                    default: ;                       // unassigned command: logged, state unchanged
                endcase
            endcase
        end

    // ---------------------------------------------------------------- SPI slave + management
    reg [2:0]  bitcnt; reg [7:0] rx_sh, tx_sh, op;
    reg [6:0]  nbytes;                         // bytes received in this frame, saturating
    reg        rx_valid; reg [7:0] rx_byte; reg [6:0] rx_idx;
    reg        tx_loaded;
    reg [2:0]  tr_b;
    reg [1:0]  mode_chg;
    reg [7:0]  swf;
    reg [2:0]  boot;
    assign spi_miso = tx_sh[7];

    wire [5:0] sidx = nbytes[5:0] - 6'd1;
    reg [7:0] status_byte;
    always @(*) case (sidx)
        6'd0:  status_byte = PROTO_ID;
        6'd1:  status_byte = {1'b0, cstate, 1'b0, bstate};
        6'd2:  status_byte = {mon_en, tr_ovf, (crc_valid & expect_set & crc_final == crc_expect),
                              crc_valid, connected, pg_q, allow_s[1], mode_q};
        6'd3:  status_byte = {cmd_err, fault};
        6'd4:  status_byte = crc_final[31:24];
        6'd5:  status_byte = crc_final[23:16];
        6'd6:  status_byte = crc_final[15:8];
        6'd7:  status_byte = crc_final[7:0];
        6'd8:  status_byte = crc_expect[31:24];
        6'd9:  status_byte = crc_expect[23:16];
        6'd10: status_byte = crc_expect[15:8];
        6'd11: status_byte = crc_expect[7:0];
        6'd12: status_byte = {6'd0, tr_cnt[9:8]};
        6'd13: status_byte = tr_cnt[7:0];
        6'd14: status_byte = {6'd0, wr_ok, emu_en};
        6'd15: status_byte = sr;
        6'd16: status_byte = rd_count[31:24];
        6'd17: status_byte = rd_count[23:16];
        6'd18: status_byte = rd_count[15:8];
        6'd19: status_byte = rd_count[7:0];
        6'd20: status_byte = wr_count[31:24];
        6'd21: status_byte = wr_count[23:16];
        6'd22: status_byte = wr_count[15:8];
        6'd23: status_byte = wr_count[7:0];
        default: status_byte = (sidx >= 6'd24 && sidx < 6'd56) ? tag_byte : 8'h00;
    endcase
    // one trace entry is latched at the start of each 8-byte group (all zero = FIFO empty)
    wire [63:0] tr_sel  = (tr_b == 3'd0) ? (tr_ne ? tr_head : 64'd0) : tr_cur;
    wire [7:0]  tr_byte = tr_sel[63 - 8*tr_b -: 8];
    wire [7:0]  tag_byte = tag[sidx[4:0] - 5'd24];

    integer k;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            bitcnt <= 0; rx_sh <= 0; tx_sh <= PROTO_ID; op <= 0; nbytes <= 0;
            rx_valid <= 0; rx_byte <= 0; rx_idx <= 0; tx_loaded <= 0; tr_b <= 0;
            bstate <= S_INVALID; fault <= 0; cmd_err <= 0;
            mon_en <= 0; emu_en <= 0; wr_ok <= 0; crc_valid <= 0; expect_set <= 0;
            crc <= 32'hFFFFFFFF; crc_final <= 0; crc_expect <= 0;
            maddr <= 0; m_wdata <= 0; req_wr <= 0; req_rd <= 0;
            tr_pop <= 0; tr_clear <= 0; mode_chg <= 0; swf <= 0; boot <= 0;
            tr_cur <= 0; tr_had <= 0;
            for (k = 0; k < 32; k = k + 1) tag[k] <= 8'h00;
        end else begin
            rx_valid <= 0; tx_loaded <= 0; req_wr <= 0; req_rd <= 0; tr_pop <= 0; tr_clear <= 0;

            // ---- SPI bit/byte engine
            if (cs_n) begin bitcnt <= 0; nbytes <= 0; tx_sh <= PROTO_ID; tr_b <= 0; end
            else begin
                if (sck_rise) begin
                    rx_sh <= {rx_sh[6:0], mosi}; bitcnt <= bitcnt + 3'd1;
                    if (bitcnt == 3'd7) begin
                        rx_valid <= 1; rx_byte <= {rx_sh[6:0], mosi}; rx_idx <= nbytes;
                        if (nbytes == 0) op <= {rx_sh[6:0], mosi};
                        if (nbytes != 7'd127) nbytes <= nbytes + 7'd1;
                    end
                end
                if (sck_fall) begin
                    if (bitcnt == 0 && nbytes != 0) begin
                        tx_loaded <= 1;
                        case (op)
                            OP_STATUS: tx_sh <= status_byte;
                            OP_READ:   tx_sh <= (nbytes >= 7'd5) ? rd_data : 8'h00;
                            OP_TRACE:  begin
                                tx_sh <= tr_byte; tr_b <= tr_b + 3'd1;
                                if (tr_b == 3'd0) begin tr_cur <= tr_sel; tr_had <= tr_ne; end
                                if (tr_b == 3'd7 && tr_had) tr_pop <= 1;
                            end
                            default:   tx_sh <= 8'h00;
                        endcase
                    end else tx_sh <= {tx_sh[6:0], 1'b0};
                end
            end

            // ---- streaming memory read: prefetch next byte after each one is handed to the shifter
            if (tx_loaded && op == OP_READ && nbytes >= 7'd5 &&
                (bstate == S_LOAD || bstate == S_VERIFIED)) begin
                maddr <= maddr + 1'b1; req_rd <= 1;      // maddr settles a clock before the engine starts
            end

            // ---- received byte handling
            if (rx_valid && rx_idx != 0) case (op)
                OP_WRITE: begin
                    if (rx_idx <= 7'd3) maddr <= {maddr[AW-9:0], rx_byte};
                    else if (bstate == S_LOAD && ldr_own) begin m_wdata <= rx_byte; req_wr <= 1; end
                    else cmd_err <= 4'd2;
                end
                OP_READ: begin
                    if (rx_idx <= 7'd3) maddr <= {maddr[AW-9:0], rx_byte};
                    if (rx_idx == 7'd3) begin
                        if ((bstate == S_LOAD || bstate == S_VERIFIED) && ldr_own) req_rd <= 1;
                        else cmd_err <= 4'd3;
                    end
                end
                OP_EXPECT: if (rx_idx <= 7'd4) begin
                    crc_expect <= {crc_expect[23:0], rx_byte};
                    if (rx_idx == 7'd4) expect_set <= 1;
                end
                OP_TAG:    if (rx_idx <= 7'd32) tag[rx_idx[5:0] - 6'd1] <= rx_byte;
                OP_CONFIG: if (rx_idx == 7'd1) begin emu_en <= rx_byte[0]; wr_ok <= rx_byte[1]; end
                OP_CMD:    if (rx_idx == 7'd1) case (rx_byte)
                    8'h01: if ((bstate == S_INVALID || bstate == S_LOAD || bstate == S_VERIFIED)
                               && mode_q && !connected) begin
                               bstate <= S_LOAD; crc_valid <= 0; end
                           else cmd_err <= 4'd4;
                    8'h02: if ((bstate == S_LOAD || bstate == S_VERIFIED) && ldr_own && !m_busy) begin
                               bstate <= S_CRC; crc_valid <= 0; crc <= 32'hFFFFFFFF;
                               maddr <= 0; req_rd <= 1; end
                           else cmd_err <= 4'd5;
                    8'h03: if (bstate == S_VERIFIED && crc_valid && expect_set && crc_final == crc_expect)
                               bstate <= S_ARMED;
                           else cmd_err <= 4'd6;
                    8'h04: if (bstate == S_ARMED && !pg_q) bstate <= S_VERIFIED;
                           else cmd_err <= 4'd7;
                    8'h05: tr_clear <= 1;
                    8'h06: mon_en <= 1;
                    8'h07: mon_en <= 0;
                    8'h08: if (bstate == S_FAULT) begin bstate <= S_INVALID; fault <= 0; crc_valid <= 0; end
                    8'h09: cmd_err <= 0;
                    default: cmd_err <= 4'd1;
                endcase
                default: ;
            endcase

            // ---- write completion: auto-increment
            if (m_done && m_wr) maddr <= maddr + 1'b1;

            // ---- CRC scan
            if (bstate == S_CRC && m_done && !m_wr) begin
                crc <= crc32_byte(crc, rd_data);
                if (&maddr) begin
                    crc_final <= ~crc32_byte(crc, rd_data); crc_valid <= 1; bstate <= S_VERIFIED;
                end else begin maddr <= maddr + 1'b1; req_rd <= 1; end
            end

            // ---- supervision
            mode_chg <= {mode_chg[0], mode_q};
            if (boot != 3'd7) boot <= boot + 3'd1;
            else if (mode_chg[1] != mode_chg[0]) begin
                if (pg_q) begin bstate <= S_FAULT; fault <= 4'd1; end        // switch moved with card powered
                else if (bstate == S_LOAD || bstate == S_CRC) begin bstate <= S_INVALID; crc_valid <= 0; end
            end
            swf <= {swf[6:0], connected & ~connect_req};
            if (&swf) begin bstate <= S_FAULT; fault <= 4'd2; end            // switch closed without request
        end
endmodule
`default_nettype wire
