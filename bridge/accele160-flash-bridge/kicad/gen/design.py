"""Single source of truth for the main-board draft: parts, pin->net maps, placement."""
G, V3, V12, V5 = 'GND', '+3V3_B', '+1V2', '+5V_IN'
P = []          # parts
def part(ref, value, sym, fp, pins, pos, mpn='', note=''):
    P.append(dict(ref=ref, value=value, sym=sym, fp=fp, pins={str(k): v for k, v in pins.items()},
                  pos=pos, mpn=mpn, note=note))

# ---------------------------------------------------------------- card cable J2 (50-way FFC)
ffc = {1: G, 6: G, 11: G, 12: 'CARD_CE#', 13: 'FLASH_CE#', 14: 'VCC_CARD', 15: 'VCC_CARD', 16: G,
       17: 'VPP_SENSE', 18: G, 19: 'CARD_RP#', 20: G, 25: G, 30: G, 35: G, 40: G, 45: G,
       46: 'CARD_RYBY#', 47: 'CARD_OE#', 48: G, 49: 'CARD_WE#', 50: G, 'MP': G}
for i, a in zip([2, 3, 4, 5, 7, 8, 9, 10, 21, 22, 23, 24, 26, 27, 28, 29, 31, 32, 33, 34], range(19, -1, -1)):
    ffc[i] = 'CARD_A%d' % a
for i, d in zip([36, 37, 38, 39, 41, 42, 43, 44], range(8)):
    ffc[i] = 'CARD_DQ%d' % d
part('J2', 'FFC-50 0.5mm (card cable)', ('Connector_Generic_MountingPin', 'Conn_01x50_MountingPin'),
     ('Connector_FFC-FPC', 'Hirose_FH12-50S-0.5SH_1x50-1MP_P0.50mm_Horizontal'), ffc, (7.5, 40, 270),
     'Hirose FH12-50S-0.5SH(55)')

# ---------------------------------------------------------------- bus switches U3/U4 (SN74CB3Q16211)
A_PINS = [2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 18, 20, 21, 22, 23, 24, 25, 26, 27, 28]
B_PINS = [54, 53, 52, 51, 50, 48, 47, 46, 45, 44, 43, 42, 41, 40, 39, 37, 36, 35, 34, 33, 32, 31, 30, 29]
CB_NAMES = {1: 'NC', 8: 'GND', 19: 'GND', 38: 'GND', 49: 'GND', 17: 'VCC', 55: '~{2OE}', 56: '~{1OE}'}
for i in range(24):
    bank, n = (1, i + 1) if i < 12 else (2, i - 11)
    CB_NAMES[A_PINS[i]] = '%dA%d' % (bank, n); CB_NAMES[B_PINS[i]] = '%dB%d' % (bank, n)
def bridge_net(c):
    if c.startswith('CARD_A'): return 'EA' + c[6:]
    if c.startswith('CARD_DQ'): return 'ED' + c[7:]
    return {'CARD_CE#': 'SWB_CE#', 'CARD_RP#': 'SWB_RP#', 'CARD_RYBY#': 'SWB_RYBY#',
            'CARD_OE#': 'E_OE#', 'CARD_WE#': 'SWB_WE#'}[c]
u3 = ['CARD_A%d' % a for a in range(19, 11, -1)] + ['CARD_CE#', 'CARD_RP#'] + \
     ['CARD_A%d' % a for a in range(11, -1, -1)] + ['CARD_DQ0', 'CARD_DQ1']
u4 = ['CARD_DQ%d' % d for d in range(2, 8)] + ['CARD_RYBY#', 'CARD_OE#', 'CARD_WE#']
for ref, chans, pos in (('U3', u3, (25, 24, 0)), ('U4', u4, (25, 52, 0))):
    pins = {8: G, 19: G, 38: G, 49: G, 17: V3, 55: 'SW_OE#', 56: 'SW_OE#'}
    for i, c in enumerate(chans):
        pins[A_PINS[i]] = c; pins[B_PINS[i]] = bridge_net(c)
    part(ref, 'SN74CB3Q16211', ('custom', 'SN74CB3Q16211'), ('Package_SO', 'TSSOP-56_6.1x14mm_P0.5mm'),
         pins, pos, 'SN74CB3Q16211DGGR')

# ---------------------------------------------------------------- SRAM U2 (IS61WV10248EDBLL, TSOP-II-44)
SR_NAMES = {8: '~{CE}', 37: '~{OE}', 15: '~{WE}', 11: 'VDD', 33: 'VDD', 12: 'GND', 34: 'GND'}
for p, n in zip([9, 10, 13, 14, 31, 32, 35, 36], range(8)): SR_NAMES[p] = 'IO%d' % n
SR_ADDR = {3: 0, 4: 1, 5: 2, 6: 3, 7: 4, 16: 5, 17: 6, 18: 7, 19: 8, 20: 9, 26: 10, 27: 11, 28: 12, 29: 13,
           30: 14, 38: 15, 39: 16, 40: 17, 41: 18, 25: 19}
for p, n in SR_ADDR.items(): SR_NAMES[p] = 'A%d' % n
for p in (1, 2, 21, 22, 23, 24, 42, 43, 44): SR_NAMES[p] = 'NC'
# Address/data pins are interchangeable (loader and card share the same nets), so nets are
# assigned by physical position: top of the package gets the high address bits.
sr = {8: 'E_CE#', 37: 'SRAM_OE#', 15: 'SRAM_WE#', 11: V3, 33: V3, 12: G, 34: G}
order = [41, 3, 40, 4, 39, 5, 38, 6, 7, 16, 30, 17, 29, 18, 28, 19, 27, 20, 26, 25]   # top -> bottom
for p, a in zip(order, range(19, -1, -1)): sr[p] = 'EA%d' % a
for p, d in zip([9, 10, 13, 14, 31, 32, 35, 36], [0, 1, 2, 3, 7, 6, 5, 4]): sr[p] = 'ED%d' % d
part('U2', 'IS61WV10248EDBLL-10TLI', ('custom', 'IS61WV10248-TSOP44'),
     ('Package_SO', 'TSOP-II-44_10.16x18.41mm_P0.8mm'), sr, (43, 38, 0), 'IS61WV10248EDBLL-10TLI')

# ---------------------------------------------------------------- FPGA U5 (iCE40HX4K-TQ144)
left = [1, 2, 3, 4, 7, 8, 9, 10, 11, 12, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 28, 29, 31, 32, 33, 34]
FPGA_SIG = {}
for p, s in zip(left, ['ea[%d]' % a for a in range(19, -1, -1)] + ['ed[%d]' % d for d in range(8)]):
    FPGA_SIG[p] = s
FPGA_SIG.update({37: 'e_ce_n', 38: 'e_oe_n', 39: 'mon_ce_n', 41: 'mon_we_n', 42: 'mon_rp_n', 43: 'sw_oe_n',
                 52: 'clk50', 78: 'brd_rst_n', 87: 'spi_sck', 88: 'spi_mosi', 90: 'spi_cs_n', 91: 'spi_miso',
                 112: 'led_ready', 113: 'led_serve', 114: 'led_load', 115: 'led_fault',
                 117: 'mode_sram', 118: 'allow', 139: 'card_pg', 142: 'connect_req', 143: 'we_req',
                 144: 'override'})
def fnet(s):
    if s.startswith('ea['): return 'F_EA' + s[3:-1]
    if s.startswith('ed['): return 'F_ED' + s[3:-1]
    return {'e_ce_n': 'F_ECE', 'e_oe_n': 'F_EOE', 'mon_ce_n': 'F_MONCE', 'mon_we_n': 'F_MONWE',
            'mon_rp_n': 'F_MONRP', 'sw_oe_n': 'SW_OE#', 'clk50': 'CLK50', 'brd_rst_n': 'BRD_RST#',
            'spi_sck': 'SPI_SCK', 'spi_mosi': 'SPI_MOSI', 'spi_cs_n': 'SPI_CS#', 'spi_miso': 'SPI_MISO',
            'led_ready': 'LED_READY', 'led_serve': 'LED_SERVE', 'led_load': 'LED_LOAD', 'led_fault': 'LED_FAULT',
            'mode_sram': 'F_MODE', 'allow': 'ALLOW', 'card_pg': 'CARD_PG', 'connect_req': 'CONNECT_REQ',
            'we_req': 'WE_REQ', 'override': 'OVERRIDE'}[s]
fp = {p: fnet(s) for p, s in FPGA_SIG.items()}
for p in (123, 131, 89, 100, 46, 57, 6, 30, 72, 108): fp[p] = V3      # VCCIO_0..3, VCC_SPI, VPP_2V5
for p in (27, 40, 92, 111, 126, 54): fp[p] = V12                       # VCC, VCCPLL1, VCCPLL0
for p in (5, 13, 14, 59, 69, 86, 103, 132, 140, 127, 53): fp[p] = G    # GND, GNDPLL1, GNDPLL0
fp.update({65: 'CDONE', 66: 'CRESET#', 67: 'CFG_SDO', 68: 'CFG_SDI', 70: 'CFG_SCK', 71: 'CFG_SS#'})
part('U5', 'iCE40HX4K-TQ144', ('FPGA_Lattice', 'ICE40HX4K-TQ144'), ('Package_QFP', 'TQFP-144_20x20mm_P0.5mm'),
     fp, (72, 36, 0), 'ICE40HX4K-TQ144')

# ---------------------------------------------------------------- interlock gates
part('U6', '74LVC1G10', ('74xGxx', '74LVC1G10'), ('Package_TO_SOT_SMD', 'SOT-23-6'),
     {1: 'CARD_PG', 3: 'CONNECT_REQ', 6: 'ALLOW', 4: 'SW_OE#', 2: G, 5: V3}, (36, 8, 0), 'SN74LVC1G10DBVR')
part('U7', '74LVC1G00', ('74xGxx', '74LVC1G00'), ('Package_TO_SOT_SMD', 'SOT-23-5'),
     {1: 'WE_REQ', 2: 'SW_OE#', 4: 'SRAM_WE#', 3: G, 5: V3}, (44, 8, 0), 'SN74LVC1G00DBVR')
part('U8', '74LVC1G32', ('74xGxx', '74LVC1G32'), ('Package_TO_SOT_SMD', 'SOT-23-5'),
     {1: 'E_OE#', 2: 'OVERRIDE', 4: 'SRAM_OE#', 3: G, 5: V3}, (52, 8, 0), 'SN74LVC1G32DBVR')

# ---------------------------------------------------------------- supervisors, isolator, power, config
part('U9', 'TPS3839G33', ('Power_Supervisor', 'TPS3839DBZ'), ('Package_TO_SOT_SMD', 'SOT-23'),
     {1: G, 2: 'BRD_RST#', 3: V3}, (97, 50, 0), 'TPS3839G33DBZR')
part('U10', 'TPS3808G01', ('Power_Supervisor', 'TPS3808DBV'), ('Package_TO_SOT_SMD', 'SOT-23-6'),
     {1: 'CARD_PG', 2: G, 3: V3, 4: 'PG_CT', 5: 'CARD_SENSE', 6: V3}, (16, 70, 0), 'TPS3808G01DBVR')
part('U11', 'Si8641BB-B-IS', ('Isolator', 'Si8641BB-B-IS'), ('Package_SO', 'SOIC-16W_7.5x10.3mm_P1.27mm'),
     {1: 'VHOST', 2: G, 3: 'H_SCK', 4: 'H_MOSI', 5: 'H_CS#', 6: 'H_MISO', 7: 'VHOST', 8: G,
      9: G, 10: V3, 11: 'SPI_MISO', 12: 'SPI_CS#', 13: 'SPI_MOSI', 14: 'SPI_SCK', 15: G, 16: V3},
     (101, 32, 180), 'Si8641BB-B-IS')
part('U12', 'AP2112K-3.3', ('Regulator_Linear', 'AP2112K-3.3'), ('Package_TO_SOT_SMD', 'SOT-23-5'),
     {1: V5, 2: G, 3: V5, 5: V3}, (101, 68, 0), 'AP2112K-3.3TRG1')
part('U13', 'AP2112K-1.2', ('Regulator_Linear', 'AP2112K-1.2'), ('Package_TO_SOT_SMD', 'SOT-23-5'),
     {1: V3, 2: G, 3: V3, 5: V12}, (88, 68, 0), 'AP2112K-1.2TRG1')
part('U14', 'W25Q32JVSS', ('Memory_Flash', 'W25Q32JVSS'), ('Package_SO', 'SOIC-8_5.23x5.23mm_P1.27mm'),
     {1: 'CFG_SS#', 2: 'CFG_SDI', 3: V3, 4: G, 5: 'CFG_SDO', 6: 'CFG_SCK', 7: V3, 8: V3}, (80, 57, 0),
     'W25Q32JVSSIQ')
part('X1', '50MHz', ('Oscillator', 'ASE-xxxMHz'), ('Oscillator', 'Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm'),
     {1: V3, 2: G, 3: 'CLK50_X', 4: V3}, (66, 56, 0), 'ASE-50.000MHZ-LC-T')

# ---------------------------------------------------------------- connectors, switch, jumpers
SW_NAMES = {1: 'A_STOCK', 2: 'A_COM', 3: 'A_SRAM', 4: 'B_STOCK', 5: 'B_COM', 6: 'B_SRAM',
            7: 'C_STOCK', 8: 'C_COM', 9: 'C_SRAM', 10: 'D_STOCK', 11: 'D_COM', 12: 'D_SRAM'}
part('SW1', '4PDT slide (PLACEHOLDER footprint)', ('custom', 'SW_4PDT'),
     ('Connector_PinHeader_2.54mm', 'PinHeader_2x06_P2.54mm_Vertical'),
     {1: 'CARD_CE#', 2: 'FLASH_CE#', 3: 'VCC_CARD', 4: V3, 5: 'E_CE#', 6: 'SWB_CE#',
      7: 'JP1_A', 8: 'ALLOW', 9: V3, 10: G, 11: 'MODE_SW', 12: V3}, (60, 6.5, 90), '',
     'Replace with the chosen break-before-make 4PDT part')
part('JP1', 'MONITOR EN', ('Connector_Generic', 'Conn_01x02'), ('Connector_PinHeader_2.54mm', 'PinHeader_1x02_P2.54mm_Vertical'),
     {1: 'JP1_A', 2: V3}, (78, 5.5, 90))
part('JP2', '5V FROM HOST', ('Connector_Generic', 'Conn_01x02'), ('Connector_PinHeader_2.54mm', 'PinHeader_1x02_P2.54mm_Vertical'),
     {1: '5V_HOST', 2: V5}, (110, 56, 90))
part('J3', 'HOST SPI', ('Connector_Generic', 'Conn_02x05_Odd_Even'), ('Connector_PinHeader_2.54mm', 'PinHeader_2x05_P2.54mm_Vertical'),
     {1: 'VHOST', 2: G, 3: 'H_SCK', 4: 'H_MOSI', 5: 'H_MISO', 6: 'H_CS#', 7: '5V_HOST', 8: G, 10: G}, (113, 27, 0))
la = {i + 1: 'EA%d' % i for i in range(20)}
la.update({21 + i: 'ED%d' % i for i in range(8)})
la.update({29: 'E_OE#', 30: 'SWB_CE#', 31: 'SWB_WE#', 32: 'SWB_RP#', 33: 'SWB_RYBY#', 34: 'SW_OE#'})
la.update({i: G for i in range(35, 41)})
part('J4', 'LOGIC ANALYSER', ('Connector_Generic', 'Conn_02x20_Odd_Even'), ('Connector_PinHeader_2.54mm', 'PinHeader_2x20_P2.54mm_Vertical'),
     la, (26, 73.5, 90))
part('J5', 'FPGA PROG', ('Connector_Generic', 'Conn_02x04_Odd_Even'), ('Connector_PinHeader_2.54mm', 'PinHeader_2x04_P2.54mm_Vertical'),
     {1: V3, 2: G, 3: 'CFG_SCK', 4: 'CFG_SDI', 5: 'CFG_SDO', 6: 'CFG_SS#', 7: 'CRESET#', 8: 'CDONE'}, (90, 55, 0))
part('J6', 'USB-C 5V', ('Connector', 'USB_C_Receptacle_PowerOnly_6P'), ('Connector_USB', 'USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal'),
     {'A9': V5, 'B9': V5, 'A12': G, 'B12': G, 'A5': 'CC1', 'B5': 'CC2', 'S1': G}, (116.3, 68, 90), 'GCT USB4125-GF-A')

# ---------------------------------------------------------------- passives
R0402 = ('Resistor_SMD', 'R_0402_1005Metric'); C0402 = ('Capacitor_SMD', 'C_0402_1005Metric')
C0805 = ('Capacitor_SMD', 'C_0805_2012Metric')
def R(ref, val, a, b, pos): part(ref, val, ('Device', 'R'), R0402, {1: a, 2: b}, pos)
def C(ref, val, a, pos, fp=C0402, b=G): part(ref, val, ('Device', 'C'), fp, {1: a, 2: b}, pos)
# series resistors in one column between the SRAM bus and the FPGA, same top->bottom order as the FPGA pins
y = 13.0
for i, a in enumerate(range(19, -1, -1)):
    R('R1%02d' % a, '330', 'EA%d' % a, 'F_EA%d' % a, (57, y, 0)); y += 1.5
for d in range(8):
    R('R2%02d' % d, '220', 'ED%d' % d, 'F_ED%d' % d, (57, y, 0)); y += 1.5
R('R1', '330', 'E_CE#', 'F_ECE', (57, y, 0)); y += 1.5
R('R2', '330', 'E_OE#', 'F_EOE', (57, y, 0)); y += 1.5
R('R3', '1k', 'SWB_CE#', 'F_MONCE', (57, y, 0)); y += 1.5
R('R4', '1k', 'SWB_WE#', 'F_MONWE', (57, y, 0)); y += 1.5
R('R5', '1k', 'SWB_RP#', 'F_MONRP', (57, y, 0)); y += 1.5
R('R6', '1k', 'MODE_SW', 'F_MODE', (70, 14, 0))
x = 32.0
for ref, val, a, b in [('R9', '10k', 'E_OE#', V3), ('R10', '10k', 'SWB_CE#', V3), ('R11', '10k', 'SWB_WE#', V3),
                       ('R12', '10k', 'SWB_RP#', V3), ('R13', '10k', 'SWB_RYBY#', V3), ('R14', '10k', 'E_CE#', V3),
                       ('R15', '10k', 'CARD_PG', V3), ('R22', '10k', 'SW_OE#', V3),
                       ('R16', '4k7', 'CONNECT_REQ', G), ('R17', '4k7', 'WE_REQ', G), ('R18', '4k7', 'OVERRIDE', G),
                       ('R23', '10k', 'ALLOW', G), ('R32', '10k', 'MODE_SW', G)]:
    R(ref, val, a, b, (x, 13.5, 90)); x += 1.6
R('R19', '33', 'CLK50_X', 'CLK50', (66, 52.5, 90))
R('R20', '10k', 'CRESET#', V3, (86, 53.3, 90)); R('R21', '10k', 'CDONE', V3, (87.6, 53.3, 90))
# CC pull-downs sit directly left of their J6 pads (pad 1 facing the connector) so +5V_IN can leave pads A9/B9
# past them; placed above/below the connector, the CC traces walled the 5 V pads in and the router could not finish.
R('R24', '5k1', 'CC1', G, (110.8, 68.55, 180)); R('R25', '5k1', 'CC2', G, (110.8, 67.45, 180))
R('R26', '62k', 'VCC_CARD', 'CARD_SENSE', (12, 66.5, 0)); R('R27', '10k', 'CARD_SENSE', G, (12, 68, 0))
for i, (n, col) in enumerate([('READY', 'green'), ('SERVE', 'blue'), ('LOAD', 'yellow'), ('FAULT', 'red')]):
    x = 86 + 4.5 * i
    R('R%d' % (28 + i), '1k', 'LED_' + n, 'LEDA_' + n, (x, 9.5, 90))
    part('D%d' % (i + 1), n + ' ' + col, ('Device', 'LED'), ('LED_SMD', 'LED_0603_1608Metric'),
         {1: G, 2: 'LEDA_' + n}, (x, 5.5, 90))
# decoupling
caps = [('C1', '100n', V3, (25, 14.8, 0)), ('C2', '100n', V3, (25, 42.8, 0)),             # U3, U4
        ('C3', '100n', V3, (43, 27, 0)), ('C4', '100n', V3, (43, 49, 0)),                 # U2
        ('C5', '100n', V3, (36, 5.2, 0)), ('C6', '100n', V3, (44, 5.2, 0)), ('C7', '100n', V3, (52, 5.2, 0)),
        ('C8', '100n', V3, (97, 53, 0)), ('C9', '100n', V3, (16, 73, 0)), ('C10', '1n', 'PG_CT', (19.5, 70, 90)),
        ('C11', '100n', V3, (96, 24.5, 0)), ('C12', '100n', 'VHOST', (106, 24.5, 0)),
        ('C13', '100n', V3, (80, 52.5, 0)), ('C14', '100n', V3, (62.5, 56, 90)),
        # FPGA corners: 3V3 and 1V2
        ('C20', '100n', V3, (59.8, 23.2, 0)), ('C21', '100n', V3, (59.8, 21.8, 0)), ('C22', '100n', V12, (61.6, 20.4, 0)),
        ('C23', '100n', V3, (84.2, 23.2, 0)), ('C24', '100n', V3, (84.2, 21.8, 0)), ('C25', '100n', V12, (82.4, 20.4, 0)),
        ('C26', '100n', V3, (59.8, 48.8, 0)), ('C27', '100n', V3, (59.8, 50.2, 0)), ('C28', '100n', V12, (61.6, 51.6, 0)),
        ('C29', '100n', V3, (84.2, 48.8, 0)), ('C30', '100n', V3, (84.2, 50.2, 0)), ('C31', '100n', V12, (82.4, 51.6, 0))]
for c in caps: C(*c)
C('C40', '10u', V5, (105, 64.5, 0), C0805); C('C41', '10u', V3, (97, 64.5, 0), C0805)
C('C42', '10u', V3, (92, 72, 0), C0805);  C('C43', '10u', V12, (84, 64.5, 0), C0805)
C('C44', '10u', V12, (76, 62.5, 0), C0805)
for i, (n, pos) in enumerate([('VCC_CARD', (5, 62)), ('VPP_SENSE', (5, 66)), (V3, (97, 59)), (V12, (80, 68)),
                              (G, (5, 70)), (G, (104, 59)), ('SW_OE#', (30, 8)), ('CARD_PG', (22, 66)), (V5, (108, 60))]):
    part('TP%d' % (i + 1), n, ('Connector', 'TestPoint'), ('TestPoint', 'TestPoint_Pad_D1.5mm'), {1: n}, pos + (0,))
HOLES = [(4, 4), (116, 4), (4, 76), (116, 46)]
BOARD = (120, 80)

NETS = {}
for p in P:
    for pin, n in p['pins'].items():
        NETS.setdefault(n, []).append((p['ref'], pin))
if __name__ == '__main__':
    print(len(P), 'parts', len(NETS), 'nets')
    for n, v in sorted(NETS.items()):
        if len(v) < 2: print('single-node net', n, v)
