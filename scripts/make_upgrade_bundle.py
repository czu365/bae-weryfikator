#!/usr/bin/env python3
"""Create a standalone update archive from two reviewed Git commits."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

def git(*args):
    return subprocess.check_output(['git',*args])

def digest(b):return hashlib.sha256(b).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',required=True)
    p.add_argument('--head',default='HEAD')
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    base=git('rev-parse',a.base).decode().strip()
    head=git('rev-parse',a.head).decode().strip()
    names=git('diff','--name-only','-z',base,head).decode().strip('\0').split('\0')
    entries=[]
    root='BAE-Weryfikator-0.2.2-Aktualizacja/'
    with zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED) as z:
        for name in names:
            if not name or name.startswith('.github/'):continue
            # Only committed files; refuse secrets / database artifacts.
            if name.split('/')[0] in ('secrets','.env','backups','exports','uploads') or Path(name).suffix in ('.key','.pem','.pfx','.p12','.csv','.db','.dump','.zip'):
                raise ValueError('Niebezpieczna ścieżka: '+name)
            line=git('ls-tree',head,'--',name).decode().strip()
            if not line or not line.split()[0] in ('100644','100755'):raise ValueError('Nieobsługiwane usunięcie lub typ: '+name)
            old_present=bool(git('ls-tree',base,'--',name))
            old=git('show',base+':'+name) if old_present else None
            new=git('show',head+':'+name)
            entries.append({'path':name,'old_sha256':digest(old) if old is not None else None,'new_sha256':digest(new),'mode':line.split()[0][-3:]})
            z.writestr(root+'payload/'+name,new)
        z.writestr(root+'manifest.json',json.dumps({'source':'0.2.1','version':'0.2.2','base_commit':base,'target_commit':head,'files':entries},indent=2,ensure_ascii=False))
        z.writestr(root+'upgrade.py',git('show',head+':scripts/upgrade.py'))
        z.writestr(root+'README-AKTUALIZACJA.md',git('show',head+':docs/AKTUALIZACJA.md'))
    print(a.output, digest(a.output.read_bytes()))
if __name__=='__main__':main()
