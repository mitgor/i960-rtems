// Testbench: flash_bridge + behavioural models of the external interlock gates, bus switch,
// SW1, SRAM and a card that issues flash-style read/write cycles.
// Series resistors are modelled as ideal wires, so any driver overlap shows up as X.
`timescale 1ns/1ps
module tb;
    parameter AW = 14;
    localparam N = 1 << AW;
    reg clk = 0; always #10 clk = ~clk;             // 50 MHz
    reg rst_n = 0;
    reg sck = 0, cs_n = 1, mosi = 0; wire miso;
    reg sw_sram = 1, jp_mon = 0, card_pg = 0;        // SW1 position, JP1, card supply good
    reg [AW-1:0] card_a = 0; reg [7:0] card_d = 0; reg card_d_en = 0;
    reg card_ce_n = 1, card_oe_n = 1, card_we_n = 1, card_rp_n = 1;

    wire [AW-1:0] ea; wire [7:0] ed;
    wire e_ce_n, e_oe_n, we_req, override, connect_req;
    wire led_ready, led_serve, led_load, led_fault;

    // --- hardware interlock gates
    wire allow     = sw_sram | jp_mon;                         // SW1 pole C + JP1
    wire sw_oe_n   = ~(card_pg & connect_req & allow);         // 74LVC1G10
    wire conn      = ~sw_oe_n;
    wire sram_we_n = ~(we_req & sw_oe_n);                      // 74LVC1G00
    wire sram_oe_n = e_oe_n | override;                        // 74LVC1G32
    // --- bus switch + SW1 poles A/B + pull-ups
    pullup (e_ce_n); pullup (e_oe_n);
    assign ea     = conn ? card_a : {AW{1'bz}};
    assign ed     = (conn & card_d_en) ? card_d : 8'bz;
    assign e_oe_n = conn ? card_oe_n : 1'bz;
    assign e_ce_n = (conn & sw_sram) ? card_ce_n : 1'bz;       // pole A
    assign (supply1, supply0) e_ce_n = sw_sram ? 1'bz : 1'b1;  // pole B clamp in STOCK
    wire mon_ce_n = conn ? card_ce_n : 1'b1;
    wire mon_we_n = conn ? card_we_n : 1'b1;
    wire mon_rp_n = conn ? card_rp_n : 1'b1;

    // --- SRAM model (10 ns)
    reg [7:0] mem [0:N-1];
    assign #10 ed = (~e_ce_n & ~sram_oe_n & sram_we_n) ? mem[ea] : 8'bz;
    always @(*) if (~e_ce_n & ~sram_we_n) mem[ea] = ed;
    integer sram_writes = 0;
    always @(negedge sram_we_n) sram_writes = sram_writes + 1;

    flash_bridge #(.AW(AW)) dut (
        .clk(clk), .rst_n(rst_n), .spi_sck(sck), .spi_cs_n(cs_n), .spi_mosi(mosi), .spi_miso(miso),
        .mode_sram(sw_sram), .allow(allow), .card_pg(card_pg), .sw_oe_n(sw_oe_n),
        .mon_ce_n(mon_ce_n), .mon_we_n(mon_we_n), .mon_rp_n(mon_rp_n),
        .ea(ea), .ed(ed), .e_ce_n(e_ce_n), .e_oe_n(e_oe_n),
        .we_req(we_req), .override(override), .connect_req(connect_req),
        .led_ready(led_ready), .led_serve(led_serve), .led_load(led_load), .led_fault(led_fault));

    // --- contention / safety monitors
    integer errors = 0;
    always @(ed) if (^ed === 1'bx && $time > 100 && (conn || ~e_ce_n)) begin
        #1 if (^ed === 1'bx && (~e_ce_n) && (~sram_oe_n | ~sram_we_n | card_d_en)) begin
            $display("%t ERROR: X on ED (contention)", $time); errors = errors + 1; end
    end
    always @(negedge sram_we_n) if (conn) begin $display("%t ERROR: SRAM write while connected", $time); errors = errors + 1; end

    // --- SPI host (mode 0, 4 MHz)
    reg [7:0] rx;
    task spi_byte(input [7:0] b); integer i; begin
        for (i = 7; i >= 0; i = i - 1) begin
            mosi = b[i]; #125 sck = 1; rx[i] = miso; #125 sck = 0;
        end end endtask
    task spi_begin; begin cs_n = 0; #200; end endtask
    task spi_end;   begin #200 cs_n = 1; #400; end endtask
    task cmd(input [7:0] c); begin spi_begin; spi_byte(8'h04); spi_byte(c); spi_end; end endtask
    reg [7:0] st [0:23];
    task status; integer i; begin
        spi_begin; spi_byte(8'h01);
        for (i = 0; i < 24; i = i + 1) begin spi_byte(8'h00); st[i] = rx; end
        spi_end; end endtask
    task expect_state(input [2:0] s, input [255:0] what); begin
        status;
        if (st[0] !== 8'hB1 || st[1][2:0] !== s) begin
            $display("ERROR %0s: id=%h state=%0d want %0d flags=%h err=%h", what, st[0], st[1][2:0], s, st[2], st[3]);
            errors = errors + 1; end
        else $display("ok    %0s (state %0d flags %h err %h)", what, s, st[2], st[3]);
    end endtask
    task check(input ok, input [255:0] what); begin
        if (ok !== 1'b1) begin $display("ERROR %0s", what); errors = errors + 1; end
        else $display("ok    %0s", what); end endtask

    // --- card bus cycles (flash-like, 120 ns class)
    reg [7:0] cd;
    task card_read(input [AW-1:0] a); begin
        card_a = a; card_ce_n = 0; #20 card_oe_n = 0; #100 cd = ed; card_oe_n = 1; card_ce_n = 1; #30;
    end endtask
    task card_write(input [AW-1:0] a, input [7:0] d); begin
        card_a = a; card_ce_n = 0; #10 card_d = d; card_d_en = 1; card_we_n = 0;
        #70 card_we_n = 1; #5 card_d_en = 0; card_ce_n = 1; #60;
    end endtask

    reg [7:0] img [0:N-1];
    reg [31:0] crc_ref;
    integer i, bad;
    reg [63:0] ent;
    initial begin
        $readmemh("img.hex", img);
        if (!$value$plusargs("crc=%h", crc_ref)) crc_ref = 0;
        for (i = 0; i < N; i = i + 1) mem[i] = 8'hEE;         // stale SRAM contents
        #100 rst_n = 1; #500;
        expect_state(3'd0, "power-on is INVALID");
        cmd(8'h03); expect_state(3'd0, "ARM refused when INVALID");
        check(st[3][7:4] == 4'd6, "command error reported");

        cmd(8'h01); expect_state(3'd1, "ENTER_LOAD");
`ifdef BIG
        for (i = 0; i < N; i = i + 1) mem[i] = img[i];        // backdoor load, then patch top via SPI
        spi_begin; spi_byte(8'h02); spi_byte(8'h0F); spi_byte(8'hFF); spi_byte(8'hFE);
        spi_byte(img[N-2]); spi_byte(img[N-1]); spi_end;
        mem[N-1] = img[N-1];
`else
        spi_begin; spi_byte(8'h02); spi_byte(0); spi_byte(0); spi_byte(0);
        for (i = 0; i < N; i = i + 1) spi_byte(img[i]);
        spi_end;
        bad = 0; for (i = 0; i < N; i = i + 1) if (mem[i] !== img[i]) bad = bad + 1;
        check(bad == 0, "SPI load wrote every byte");
        // full readback over SPI
        spi_begin; spi_byte(8'h03); spi_byte(0); spi_byte(0); spi_byte(0); spi_byte(0);
        bad = 0; for (i = 0; i < N; i = i + 1) begin spi_byte(0); if (rx !== img[i]) bad = bad + 1; end
        spi_end;
        check(bad == 0, "SPI readback matches image");
`endif
        cmd(8'h02); #1000;
        while (led_load) #1000;
        expect_state(3'd3, "CRC scan finished -> VERIFIED");
        check({st[4], st[5], st[6], st[7]} == crc_ref, "CRC-32 equals zlib reference");
        $display("      crc dut=%h ref=%h", {st[4], st[5], st[6], st[7]}, crc_ref);

        spi_begin; spi_byte(8'h05); spi_byte(~crc_ref[31:24]); spi_byte(crc_ref[23:16]);
        spi_byte(crc_ref[15:8]); spi_byte(crc_ref[7:0]); spi_end;
        cmd(8'h03); expect_state(3'd3, "ARM refused on wrong expected CRC");
        spi_begin; spi_byte(8'h05); spi_byte(crc_ref[31:24]); spi_byte(crc_ref[23:16]);
        spi_byte(crc_ref[15:8]); spi_byte(crc_ref[7:0]); spi_end;
        cmd(8'h03); expect_state(3'd4, "ARM accepted");
        check(connect_req === 1'b1 && conn === 1'b0, "armed, switch still open with card off");
        check(ea === {AW{1'bz}} && ed === 8'bz, "loader released the bus");

        // SPI write attempt while armed must not touch the SRAM
        sram_writes = 0;
        spi_begin; spi_byte(8'h02); spi_byte(0); spi_byte(0); spi_byte(0); spi_byte(8'h5A); spi_end;
        check(sram_writes == 0 && mem[0] === img[0], "SPI write ignored while ARMED");

        // card powers up and reads
        card_pg = 1; #200;
        check(conn === 1'b1, "switch closes on card power-good");
        card_rp_n = 0; #300 card_rp_n = 1; #300;
        bad = 0;
        for (i = 0; i < 400; i = i + 1) begin
            card_read((i * 2654435761) % N);
            if (cd !== img[(i * 2654435761) % N]) bad = bad + 1;
        end
        card_read(N - 1); if (cd !== img[N-1]) bad = bad + 1;
        check(bad == 0, "card reads served from SRAM");

        // card write with emulation off: logged, ignored
        card_write(16'h1555 % N, 8'h90);
        card_read(0); check(cd === img[0], "command ignored with emulation off");
        check(sram_writes == 0, "card WE# never reaches SRAM");

        // enable command emulation
        spi_begin; spi_byte(8'h07); spi_byte(8'h01); spi_end;
        card_write(0, 8'h90); card_read(0); check(cd === 8'h89, "read ID: manufacturer 89");
        card_read(1); check(cd === 8'hA6, "read ID: device A6");
        card_write(0, 8'hFF); card_read(1); check(cd === img[1], "FF returns to read-array");
        card_write(0, 8'h70); card_read(5); check(cd === 8'h80, "status = 80 ready");
        card_write(0, 8'h40); card_write(7, 8'h00); card_read(7);
        check(cd === 8'h98, "program attempt reports SR.4+SR.3 (no VPP)");
        card_write(0, 8'h50); card_read(7); check(cd === 8'h80, "clear status");
        card_write(0, 8'h20); card_write(0, 8'hD0); card_read(0);
        check(cd === 8'hA8, "erase attempt reports SR.5+SR.3");
        card_rp_n = 0; #200 card_rp_n = 1; #200;
        card_read(7); check(cd === img[7], "RP# returns to read-array");
        check(sram_writes == 0 && mem[7] === img[7], "SRAM unchanged by flash commands");

        cmd(8'h04); expect_state(3'd4, "DISARM refused while card powered");

        // trace readout
        status; $display("      trace entries=%0d reads=%0d writes=%0d",
                         {st[12], st[13]}, {st[16],st[17],st[18],st[19]}, {st[20],st[21],st[22],st[23]});
        check({st[20],st[21],st[22],st[23]} == 32'd9, "write counter = 9");
        spi_begin; spi_byte(8'h06);
        for (i = 0; i < 5; i = i + 1) begin
            repeat (8) begin spi_byte(0); ent = {ent[55:0], rx}; end
            $display("      trace type=%0d addr=%h data=%h t=%0d", ent[63:60], ent[59:40], ent[39:32], ent[31:0]);
            if (i == 0) check(ent[63:60] == 4'd4, "first trace entry is card power-good");
        end
        spi_end;

        // power cycle: stays armed, reconnects
        card_pg = 0; #300; check(conn === 1'b0, "switch opens on card power loss");
        expect_state(3'd4, "still ARMED after card power loss");
        card_pg = 1; #300; card_read(3); check(cd === img[3], "serves again after power cycle");

        // mode switch moved with card powered -> FAULT, switch opens
        sw_sram = 0; #400;
        expect_state(3'd7, "mode switch moved under power -> FAULT");
        check(conn === 1'b0 && connect_req === 1'b0, "bus switch open in FAULT");
        card_pg = 0; #200;
        cmd(8'h08); expect_state(3'd0, "CLEAR_FAULT -> INVALID");

        // STOCK position: loading refused, monitor only with JP1
        cmd(8'h01); expect_state(3'd0, "ENTER_LOAD refused in STOCK position");
        cmd(8'h06); card_pg = 1; #300;
        check(conn === 1'b0, "monitor request alone cannot close switch (JP1 open)");
        card_pg = 0; #100 jp_mon = 1; #100 card_pg = 1; #300;
        check(conn === 1'b1, "STOCK monitor connects with JP1 fitted");
        sram_writes = 0; card_write(16'h0AAA % N, 8'h70); card_read(2);
        check(ea === card_a && e_ce_n === 1'b1 && sram_writes == 0, "STOCK monitor: SRAM deselected, FPGA passive");
        status; check({st[20],st[21],st[22],st[23]} == 32'd1, "STOCK monitor logged the write");

        if (errors == 0) $display("ALL TESTS PASSED"); else $display("FAILED: %0d errors", errors);
        $finish;
    end
endmodule
