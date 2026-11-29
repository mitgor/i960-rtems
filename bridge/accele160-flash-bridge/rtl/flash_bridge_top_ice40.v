// iCE40HX4K-TQ144 top level: 50 MHz oscillator + reset stretcher around flash_bridge.
// Build: see fpga/build.sh (yosys + nextpnr-ice40 + icepack). Pins: fpga/bridge.pcf.
module flash_bridge_top_ice40 (
    input  wire clk50,
    input  wire brd_rst_n,                      // 3V3_B supervisor (U9)
    input  wire spi_sck, spi_cs_n, spi_mosi, output wire spi_miso,
    input  wire mode_sram, allow, card_pg, sw_oe_n, mon_ce_n, mon_we_n, mon_rp_n,
    inout  wire [19:0] ea, inout wire [7:0] ed,
    output wire e_ce_n, inout wire e_oe_n,
    output wire we_req, override, connect_req,
    output wire led_ready, led_serve, led_load, led_fault
);
    reg [7:0] por = 8'd0;                       // ~2.5 us of reset after configuration
    always @(posedge clk50 or negedge brd_rst_n)
        if (!brd_rst_n) por <= 8'd0; else if (!por[7]) por <= por + 8'd1;
    flash_bridge #(.AW(20)) core (
        .clk(clk50), .rst_n(por[7]),
        .spi_sck(spi_sck), .spi_cs_n(spi_cs_n), .spi_mosi(spi_mosi), .spi_miso(spi_miso),
        .mode_sram(mode_sram), .allow(allow), .card_pg(card_pg), .sw_oe_n(sw_oe_n),
        .mon_ce_n(mon_ce_n), .mon_we_n(mon_we_n), .mon_rp_n(mon_rp_n),
        .ea(ea), .ed(ed), .e_ce_n(e_ce_n), .e_oe_n(e_oe_n),
        .we_req(we_req), .override(override), .connect_req(connect_req),
        .led_ready(led_ready), .led_serve(led_serve), .led_load(led_load), .led_fault(led_fault)
    );
endmodule
