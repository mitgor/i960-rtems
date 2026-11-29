#!/usr/bin/env python3
"""Build private pinned Newlib, rename every libc/port symbol, final-link oracle."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from card_profiles import require_workflow
p=argparse.ArgumentParser();p.add_argument('--cross',default='/home/mit/i960/tools/bin/i960-coff-');p.add_argument('--newlib',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--engine',type=Path);p.add_argument('--doom',type=Path,required=True);p.add_argument('--target',choices=('i960','host32'),default='i960');p.add_argument('--startup',action='store_true');p.add_argument('--visible',action='store_true');p.add_argument('--play',action='store_true');p.add_argument('--persistent-play',action='store_true');p.add_argument('--double-buffer',action='store_true');p.add_argument('--checkpoints',action='store_true');p.add_argument('--sanitize',action='store_true');p.add_argument('--frame-profile',action='store_true');p.add_argument('--wad-profile',action='store_true');p.add_argument('--no-fnv',action='store_true');p.add_argument('--direct-frame',action='store_true');p.add_argument('--presentation-test',action='store_true');p.add_argument('--low-detail',action='store_true');p.add_argument('--runtime-detail',action='store_true');p.add_argument('--detail-test',action='store_true');p.add_argument('--cpu-profile',action='store_true');p.add_argument('--column-test',action='store_true');p.add_argument('--fast-memory',action='store_true');p.add_argument('--cache-bench',action='store_true');p.add_argument('--doom2',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
r=Path(__file__).resolve().parent;lib=a.newlib/'newlib/libc';cross=a.cross if a.target=='i960' else '';cc=cross+'gcc' if cross else 'gcc'
flags=['-Os','-fno-builtin','-ffreestanding','-D__SINGLE_THREAD__','-DWANT_PRINTF_LONG_LONG','-DCMAP256','-I'+str(lib/'include'),'-I'+str(a.newlib/'newlib/libm/common'),'-I'+str(r.parents[1]/'include'),'-I'+str(a.doom),'-I'+str(r)]+(['-mrp','-msoft-float'] if cross else ['-m32','-D__i386__','-funsigned-char','-D_I386MACH_ALLOW_HW_INTERRUPTS'])
engine_options=json.loads((a.engine.parent/'build.json').read_text()) if a.engine else {}
card_profile=engine_options.get('card_profile','accele160' if engine_options.get('wall_profile_accele160') else 'dac960pg')
require_workflow(card_profile,'doom_i960')
if bool(engine_options.get('wall_profile_accele160')) and card_profile!='accele160':raise ValueError('engine clock/profile mismatch')
if engine_options.get('wall_profile'):
 assert a.frame_profile and a.play and a.double_buffer and not (engine_options.get('input_trace') or engine_options.get('fixed_div_profile'))
 flags+=['-DDOOM_WALL_PROFILE']
 if engine_options.get('wall_profile_accele160'):flags+=['-DDOOM_WALL_PROFILE_ACCELE160']
if engine_options.get('input_trace'):
 assert a.frame_profile and a.play and a.double_buffer and not engine_options.get('fixed_div_profile')
 flags+=['-DDOOM_INPUT_TRACE']
if engine_options.get('fixed_div_profile'):
 assert a.frame_profile and a.play and a.double_buffer
 flags+=['-DDOOM_FIXED_DIV_PROFILE']
if engine_options.get('runtime_half_height'):
 assert a.play and a.double_buffer and a.frame_profile and a.cpu_profile
 flags+=['-DDOOM_RUNTIME_HALF_HEIGHT']
if engine_options.get('runtime_flat'):
 assert a.play and a.double_buffer and a.frame_profile and a.cpu_profile
 flags+=['-DDOOM_RUNTIME_FLAT']
if a.cache_bench:
 assert a.play and a.double_buffer and a.frame_profile
 assert not any(engine_options.get(k) for k in ('wall_profile','input_trace','fixed_div_profile'))
 flags+=['-DDOOM_CACHE_BENCH']
if a.wad_profile:
 assert a.frame_profile
 assert a.engine and json.loads((a.engine.parent/'build.json').read_text()).get('wad_profile'), 'profile the real WAD backend too'
 flags+=['-DDOOM_WAD_PROFILE']
if a.column_test:
 assert a.cpu_profile and a.low_detail and a.no_fnv and a.direct_frame and not a.detail_test and not a.presentation_test
 assert json.loads((a.engine.parent/'build.json').read_text()).get('column_test'), 'column engine mismatch'
if a.runtime_detail:assert a.play and a.double_buffer and not (a.detail_test or a.column_test or a.presentation_test)
if a.cpu_profile:assert a.frame_profile
if a.detail_test:assert a.cpu_profile and a.no_fnv and a.direct_frame and not a.presentation_test and not a.low_detail
if a.frame_profile or a.no_fnv or a.direct_frame or a.presentation_test or a.cpu_profile or a.low_detail or a.detail_test:
 assert a.play and a.double_buffer
for enabled,define in [(a.runtime_detail,'DOOM_RUNTIME_DETAIL'),(a.column_test,'DOOM_COLUMN_TEST'),(a.frame_profile,'DOOM_FRAME_PROFILE'),(a.no_fnv,'DOOM_NO_FNV'),(a.direct_frame,'DOOM_DIRECT_FRAME'),(a.presentation_test,'DOOM_PRESENT_TEST'),(a.low_detail,'DOOM_LOW_DETAIL'),(a.detail_test,'DOOM_DETAIL_TEST'),(a.cpu_profile,'DOOM_CPU_PROFILE')]:
 if enabled:flags+=['-D'+define]
if a.presentation_test:assert a.frame_profile and not a.no_fnv and not a.direct_frame
if a.double_buffer:
 assert a.play
 flags += ['-DDOOM_DOUBLE_BUFFER']
if a.persistent_play:
 assert a.play and a.double_buffer and a.target in ('i960','host32')
 flags+=['-DDOOM_PERSISTENT_PLAY']
if a.doom2:
 assert a.play and a.startup
 flags+=['-DDOOM2_IWAD']
if a.play:
 assert a.visible
 flags+=['-DDOOM_PLAY']
if a.visible:
 assert a.startup and a.checkpoints
 flags+=['-DDOOM_VISIBLE']
if a.checkpoints:
 assert a.startup
 flags+=['-DDOOM_CHECKPOINTS']
if a.startup and cross:flags+=['-mold-align'] # same private ABI as the admitted engine
if a.sanitize:
 assert a.target=='host32'
 flags+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g']
sources=[]
for folder in ('string','ctype'):sources+=[f for f in sorted((lib/folder).glob('*.c')) if f.name not in ('strdup.c','strdup_r.c')]
stdio=(lib/'stdio/Makefile.am').read_text().split('GENERAL_SOURCES =',1)[1].split('## The following',1)[0]
sources += [lib/'stdio'/name for name in re.findall(r'\b\w+\.c\b',stdio)]+[lib/'stdio/vfprintf.c']
for group,names in {'stdlib':'abs atoi atol atof strtod strtol strtoul dtoa mprec mbtowc mbtowc_r wctomb wctomb_r mblen mblen_r mbstowcs mbstowcs_r wcstombs wcstombs_r strtoll_r strtoull_r', 'locale':'locale', 'reent':'impure reent closer openr readr writer lseekr fstatr unlinkr linkr', 'errno':'errno'}.items():sources += [lib/group/(n+'.c') for n in names.split()]
sources += [a.newlib/'newlib/libm/math'/n for n in ('s_isinf.c','s_isnan.c','s_infconst.c')]
sources += [r/'port.c',r/'../cache/cache.c']
if engine_options.get('wall_profile') and a.target=='i960':
 sources += [r/('card_clock_'+card_profile+'.c')]
if a.engine:sources += [r/('startup_entry.c' if a.startup else 'engine_entry.c')]
sources += [lib/('machine/i960/setjmp.S' if cross else 'machine/i386/setjmp.S')]
objs=[];commands=[];source_hashes={str(r/'presentation.h'):hashlib.sha256((r/'presentation.h').read_bytes()).hexdigest()};patches=[]
if a.cache_bench:
 for name in ('bench.h','record.h'):
  f=r/'../cache_bench'/name;source_hashes[str(f)]=hashlib.sha256(f.read_bytes()).hexdigest()
with (a.out/'compile.log').open('w') as log:
 for i,source in enumerate(sources):
  original=source;source_hashes[str(source)]=hashlib.sha256(source.read_bytes()).hexdigest()
  if source.name=='vfprintf.c':
   text=source.read_text();old='GET_ARG(N, ap, quad_ptr_t *)';assert text.count(old)==1
   source=a.out/'patched-vfprintf.c';source.write_text(text.replace(old,'GET_ARG(N, ap, quad_ptr_t)'));patches.append(dict(source=str(original),before=old,after='GET_ARG(N, ap, quad_ptr_t)',sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
  obj=a.out/(str(i)+'-'+source.stem+'.o');speed=['-O2','-fno-strict-aliasing'] if a.fast_memory and original.parent==lib/'string' and original.name in ('memcpy.c','memset.c') else [];cmd=[cc,*flags,*speed,'-I'+str(original.parent),'-c',str(source),'-o',str(obj)];commands.append(cmd)
  run=subprocess.run(cmd,stdout=log,stderr=log)
  if run.returncode:raise SystemExit('compile failed: '+str(source))
  objs.append(obj)
# Archive selection keeps unused functions out of the engine image.
archive=a.out/'raw-newlib.a';subprocess.run([cross+'ar' if cross else 'ar','rcs',str(archive),*map(str,objs)],check=True)
nm=cross+'nm' if cross else 'nm';objcopy=cross+'objcopy' if cross else 'objcopy'
raw=subprocess.check_output([nm,'--defined-only',str(archive)],text=True)
defined=set(row.split()[-1] for row in raw.splitlines() if len(row.split())>=3 and row.split()[-2].upper() in 'TDBRSCVW')
# Preserve application API and cache names; namespace all other definitions,
# including Newlib reentrancy, ctype, errno, syscall and allocation state.
preserve=lambda s:s.lstrip('_').startswith(('doom_platform_','doom_cache_','doom_engine_'))
mapping={s:('_doom_nl'+s if cross else 'doom_nl_'+s) for s in defined if not preserve(s)}
(a.out/'rename.txt').write_text(''.join(k+' '+v+'\n' for k,v in sorted(mapping.items())))
private=a.out/'private-newlib.a';subprocess.run([objcopy,'--redefine-syms='+str(a.out/'rename.txt'),str(archive),str(private)],check=True)
report=dict(persistent_play=a.persistent_play,doom2=a.doom2,card_profile=card_profile,cache_bench=a.cache_bench,runtime_half_height=bool(engine_options.get('runtime_half_height')),runtime_flat=bool(engine_options.get('runtime_flat')),span_four=bool(engine_options.get('span_four')),wall_profile=bool(engine_options.get('wall_profile')),wall_profile_accele160=bool(engine_options.get('wall_profile_accele160')),fast_walls=bool(engine_options.get('fast_walls')),wide_screen_copy=bool(engine_options.get('wide_screen_copy')),fast_point_side=bool(engine_options.get('fast_point_side')),input_trace=bool(engine_options.get('input_trace')),fixed_div_profile=bool(engine_options.get('fixed_div_profile')),fast_fixed_div=bool(engine_options.get('fast_fixed_div')),runtime_detail=a.runtime_detail,fast_columns=json.loads((a.engine.parent/'build.json').read_text()).get('fast_columns',False) if a.engine else False,fast_render=json.loads((a.engine.parent/'build.json').read_text()).get('fast_render',False) if a.engine else False,fast_memory=a.fast_memory,wad_profile=a.wad_profile,column_test=a.column_test,low_detail=a.low_detail,detail_test=a.detail_test,cpu_profile=a.cpu_profile,frame_profile=a.frame_profile,no_fnv=a.no_fnv,direct_frame=a.direct_frame,presentation_test=a.presentation_test,double_buffer=a.double_buffer,play=a.play,visible=a.visible,checkpoints=a.checkpoints,target=a.target,sanitized=a.sanitize,patches=patches,sources=source_hashes,commands=commands,renamed_symbols=mapping,archive_sha256=hashlib.sha256(private.read_bytes()).hexdigest())
if a.engine:
 engine=a.out/'engine-private.o';subprocess.run([objcopy,'--redefine-syms='+str(a.out/'rename.txt'),str(a.engine),str(engine)],check=True)
 libgcc=Path(subprocess.check_output([cc,*(['-mrp','-msoft-float'] if cross else ['-m32']),'-print-libgcc-file-name'],text=True).strip())
 private_gcc=a.out/'private-libgcc.a';subprocess.run([objcopy,'--redefine-syms='+str(a.out/'rename.txt'),str(libgcc),str(private_gcc)],check=True)
 image=a.out/'doom-platform.o';cmd=[cross+'ld',*(['-m','elf_i386'] if not cross else []),'-u','_doom_engine_entry' if cross else 'doom_engine_entry','-r','-d','-o',str(image),str(engine),str(private),str(private_gcc)]
 subprocess.run(cmd,check=True)
 undefined=subprocess.check_output([nm,'-u',str(image)],text=True);(a.out/'undefined.txt').write_text(undefined)
 report.update(undefined=sorted(row.split()[-1] for row in undefined.splitlines()),libgcc_sha256=hashlib.sha256(libgcc.read_bytes()).hexdigest(),image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
 with (a.out/'sections.txt').open('w') as f:subprocess.run([str(Path(cross).parent/'i960-elf-size') if cross else 'size','-A',str(image)],stdout=f,check=True)
 if not undefined.strip():
  final=a.out/'doom-platform.elf';subprocess.run([cross+'ld',*(['-m','elf_i386'] if not cross else []),'-e','_doom_engine_entry' if cross else 'doom_engine_entry','-o',str(final),str(image)],check=True);report['final_link_passed']=True
 else:report['final_link_passed']=False
(a.out/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('commands','sources','renamed_symbols')},indent=2))
