#!/usr/bin/env python3
"""Read-only audit of known DLSS-NR status producers; never instruments engine code."""
from __future__ import annotations
import argparse,json,re
from pathlib import Path
from loclib import mask_cpp,find_matching,split_args,extract_string_expression,read_source_text,_string_literals_in_region

def inventory(root: Path):
    exact={};dynamic=[]
    paths=[]
    for scope in ('OptiScaler/shaders/dlssnr','OptiScaler/dlssnr'):
        paths += sorted(p for p in (root/scope).glob('*') if p.suffix in ('.cpp','.h'))
    for path in paths:
        text,_=read_source_text(path);masked=mask_cpp(text);rel=path.relative_to(root).as_posix()
        producers = ['Say', 'say', 'Fail']
        if path.name == 'DlssNr_Calibrate.cpp':
            producers += ['Publish', 'End', 'refuse', 'stop']
        if path.name == 'NrPassBorrow.cpp':
            producers += ['Refuse', 'Drop']
        if path.name == 'DlssNr_Presets.cpp':
            for m in re.finditer(r'\breturn\b([^;]*);',masked):
                source=extract_string_expression(text[m.start(1):m.end(1)].strip())
                if source:
                    exact.setdefault(source,[]).append(f'{rel}:{text.count(chr(10),0,m.start())+1}')
        for match in re.finditer(r'\b('+'|'.join(producers)+r')\s*\(',masked):
            op=masked.find('(',match.start());end=find_matching(text,op)
            if end<0:continue
            args=split_args(text,op+1,end)
            index={'Publish': 1, 'End': 2, 'Refuse': 1, 'Drop': 1}.get(match[1],0)
            if len(args)<=index:continue
            a,b=args[index];expr=text[a:b].strip();source=extract_string_expression(expr)
            loc=f'{rel}:{text.count(chr(10),0,a)+1}'
            if source:exact.setdefault(source,[]).append(loc)
            elif '?' in masked[a:b] and '+' not in masked[a:b]:
                for _,_,source,_ in _string_literals_in_region(text,a,b):
                    if source:exact.setdefault(source,[]).append(loc)
            elif '+' in masked[a:b]:dynamic.append({'location':loc,'expression':expr})
        extra = '|why' if path.name == 'NrFp8_Vk.cpp' else ''
        for match in re.finditer(r'\b(?:reason|spatialStatus|spatialFallbackReason|enlargementStatus|failureReason|compareNote|skinNote|status|independentStatus|independentSpatialStatus'+extra+r')\s*\+?=(?!=)',masked):
            end=masked.find(';',match.end())
            if end<0:continue
            expr=text[match.end():end].strip()
            source=extract_string_expression(expr)
            loc=f'{rel}:{text.count(chr(10),0,match.end())+1}'
            if source and source != '; ':
                exact.setdefault(source,[]).append(loc)
            elif '"' in expr and any(x in masked[match.end():end] for x in ('+', '?', 'format(')):
                dynamic.append({'location':loc,'expression':expr})
    # Displayed by RenderAdaUnlockOptions. This is a read-only audit; no
    # instrumentation of the frame-generation provider or its private keys.
    for name in ('MfgUnlock.cpp', 'MfgUnlockFlip.h', 'MfgUnlockPtx.h'):
        path=root/'OptiScaler/framegen/dlssg'/name
        if not path.is_file():continue
        text,_=read_source_text(path)
        tokens={'MfgUnlock.cpp':r'\b(?:result|FlipMetering|TemporalDetail)\s*=(?!=)',
                'MfgUnlockFlip.h':r'\breturn\b','MfgUnlockPtx.h':r'\bresult\.detail\s*=(?!=)'}[name]
        masked=mask_cpp(text)
        for match in re.finditer(tokens,masked):
            end=masked.find(';',match.end())
            if end<0:continue
            loc=path.relative_to(root).as_posix()
            expr=masked[match.end():end]
            if 'std::format' in expr:continue
            for a,_,source,_ in _string_literals_in_region(text,match.end(),end):
                if source and source != 'off':
                    exact.setdefault(source,[]).append(f'{loc}:{text.count(chr(10),0,a)+1}')
    return exact,dynamic

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    if not (args.source/'OptiScaler/dlssnr').is_dir():
        parser.error('source must contain OptiScaler/dlssnr')
    rows=json.loads((Path(__file__).resolve().parents[1]/'Localization/status.zh-CN.json').read_text(encoding='utf-8'))['entries']
    known={r['source'] for r in rows if not r.get('pattern')}
    exact,dynamic=inventory(args.source);missing={s:loc for s,loc in exact.items() if s not in known}
    result={'static_sources':len(exact),'missing_static':missing,'dynamic_compositions_for_manual_audit':dynamic,'note':'Vendor/runtime error payloads and unrecognized future text intentionally fall back to English; this audit does not claim game-tested coverage.'}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'static status sources={len(exact)} missing={len(missing)} dynamic compositions={len(dynamic)}')
    return bool(missing)
if __name__=='__main__':raise SystemExit(main())
