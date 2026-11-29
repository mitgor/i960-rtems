import json,sys
d=json.load(open(sys.argv[1]));v=d['insn_profile']
for fn in sys.argv[2:]:
    L=v[fn];tot=sum(x['count'] for x in L);print('==',fn,'instr/frame %.0f'%tot,'miss %.0f'%sum(x['read_miss'] for x in L))
    thr=float(tot)*0.004
    for x in L:
        if x['count']>=thr: print('%s %8.0f %6.0f  %s'%(x['addr'],x['count'],x['read_miss'],x['text']))
