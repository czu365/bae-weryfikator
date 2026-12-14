#!/usr/bin/env python3
"""Apply a verified 0.2.1 -> 0.2.2 patch bundle, in-place, preserving data."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import time

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def inside(root, name):
    rel=PurePosixPath(name)
    if rel.is_absolute() or not rel.parts or any(p in ('..','.') for p in rel.parts) or rel.parts[0] in ('.git','.env','secrets','backups'):
        raise ValueError(f'Niebezpieczna ścieżka: {name}')
    dest=root.joinpath(*rel.parts)
    if any(p.is_symlink() for p in [dest,*dest.parents] if p!=root and root in p.parents):
        raise ValueError(f'Symlink wymaga ręcznej kontroli: {name}')
    return dest

def copy_atomic(src,dest,mode):
    dest.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix='.upgrade-',dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as out:out.write(src.read_bytes())
        os.chmod(temp,mode)
        os.replace(temp,dest)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def preflight(bundle,target):
    manifest=json.loads((bundle/'manifest.json').read_text())
    if manifest.get('source')!='0.2.1' or manifest.get('version')!='0.2.2':
        raise ValueError('Paczka obsługuje wyłącznie aktualizację 0.2.1 → 0.2.2.')
    if not (target/'compose.yaml').is_file() or not (target/'.env').is_file() or not (target/'secrets').is_dir():
        raise ValueError('Podaj istniejący katalog aplikacji z compose.yaml, .env i secrets/.')
    if any((target/n).exists() for n in ('compose.override.yaml','compose.override.yml','docker-compose.override.yaml','docker-compose.override.yml')):
        raise ValueError('Wykryto lokalny override Compose. Wymagane ręczne połączenie zmian.')
    v=(target/'backend/app/version.py').read_text()
    if "VERSION='0.2.1'" not in v and 'VERSION="0.2.1"' not in v:
        raise ValueError('Nie wykryto źródłowej wersji 0.2.1.')
    todo=[];conflicts=[]
    for entry in manifest['files']:
        name=entry['path']
        src=inside(bundle/'payload',name)
        dest=inside(target,name)
        if not src.is_file() or sha(src)!=entry['new_sha256']:raise ValueError(f'Błędny SHA-256 paczki: {name}')
        if dest.exists() and not dest.is_file():raise ValueError(f'Nie jest plikiem: {name}')
        actual=sha(dest) if dest.exists() else None
        if actual==entry['new_sha256']:continue
        if actual!=entry['old_sha256']:
            # Documentation may differ from source publication (local README etc.).
            # It is not runtime configuration; always snapshot and report changes.
            if name.startswith('docs/') or name in ('README.md','CHANGELOG.md','SECURITY.md','LICENSE'):
                print(f'UWAGA: różna lokalna dokumentacja; zachowam kopię: {name}')
            else:conflicts.append(name);continue
        todo.append((entry,src,dest))
    if conflicts:raise ValueError('Lokalne zmiany lub brak plików; nie nadpisano niczego:\n  '+'\n  '.join(conflicts))
    return todo

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target',required=True,type=Path)
    p.add_argument('--project-name')
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',action='store_true')
    group.add_argument('--apply',action='store_true')
    a=p.parse_args()
    os.umask(0o077)
    target=a.target.resolve(strict=True);bundle=Path(__file__).resolve().parent
    cmd=['docker','compose']
    if a.project_name:cmd+=['--project-name',a.project_name]
    def dc(*args,capture=False):
        return subprocess.run([*cmd,*args],cwd=target,check=True,text=True,
                              stdout=subprocess.PIPE if capture else None).stdout
    def wait_api(path,version=False):
        code="import json,urllib.request; d=json.load(urllib.request.urlopen('http://localhost:8000"+path+"',timeout=5)); "
        code+="assert d.get('version')=='0.2.2'" if version else "assert d.get('status')=='ready'"
        for attempt in range(40):
            try:dc('exec','-T','api','python','-c',code,capture=True);return
            except subprocess.CalledProcessError:
                if attempt==39:raise
                time.sleep(3)
    def checks():
        todo=preflight(bundle,target)
        dc('config','--quiet')
        running=set(dc('ps','--status','running','--services',capture=True).split())
        if not {'db','redis','api','web'}<=running:
            raise ValueError('Oczekuję działających usług db, redis, api, web w istniejącym projekcie Compose.')
        if not todo:raise ValueError('Brak plików do aktualizacji.')
        print(f'Weryfikacja OK: {len(todo)} plików; worker '+('działa' if 'worker' in running else 'zatrzymany')+'.')
        return todo,running
    if a.check:
        checks();print('Kontrola zakończona; niczego nie zmieniono.');return
    backup_root=target/'backups'
    if backup_root.is_symlink():raise ValueError('Katalog backups nie może być symlinkiem.')
    backup_root.mkdir(mode=0o700,exist_ok=True)
    with (backup_root/'.upgrade.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        todo,running=checks()
        backup=Path(tempfile.mkdtemp(prefix='upgrade-022-',dir=backup_root))
        os.chmod(backup,0o700)
        snapshots=backup/'snapshots';snapshots.mkdir()
        applied=[];stopped=False
        try:
            for e,src,dest in todo:
                old=snapshots/e['path']
                if dest.exists():
                    old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,old)
                else:old=None
                applied.append((dest,old))
            for e,src,dest in todo:copy_atomic(src,dest,int(e['mode'],8)&0o777)
            dc('config','--quiet')
            print('Budowa nowych obrazów przed przerwą serwisową...',flush=True)
            dc('build','api','web')
            dc('run','--rm','--no-deps','--entrypoint','caddy','web','validate','--config','/etc/caddy/Caddyfile','--adapter','caddyfile')
            print('Zatrzymanie usług i spójna kopia PostgreSQL...',flush=True)
            stopped=True
            dc('stop','--timeout','120','web','worker','api')
            part=backup/'database.dump.part'
            with part.open('wb') as out:
                subprocess.run([*cmd,'exec','-T','db','pg_dump','-U','bae','-d','bae','-Fc'],cwd=target,stdout=out,check=True)
            if not part.stat().st_size:raise ValueError('Pusta kopia bazy.')
            with part.open('rb') as inp:
                subprocess.run([*cmd,'exec','-T','db','pg_restore','--list'],cwd=target,stdin=inp,stdout=subprocess.DEVNULL,check=True)
            dump=backup/'database.dump';part.rename(dump)
            (backup/'database.dump.sha256').write_text(sha(dump)+'  database.dump\n')
            print(f'Kopia sprawdzona strukturalnie: {dump}',flush=True)
            dc('up','--no-deps','--exit-code-from','migrate','migrate')
            dc('up','-d','--no-deps','--force-recreate','api')
            wait_api('/api/health/live',True)
            dc('up','-d','--no-deps','--force-recreate','web')
            if 'worker' in running:
                dc('up','-d','--no-deps','--force-recreate','worker')
                wait_api('/api/health/ready')
            # A stopped worker remains stopped (the queue is not started).
            dc('ps','-a')
            print(f'Zaktualizowano do 0.2.2. Kopia: {backup}. Sprawdź HTTPS, logowanie i integrację z BAE.')
        except BaseException:
            print(f'Błąd aktualizacji; próba rollbacku plików/usług. Kopia: {backup}',file=sys.stderr)
            # Never restore data automatically or delete a volume. 0.2.2 has no new DB migrations.
            try:
                if stopped:dc('stop','--timeout','120','web','worker','api')
                for dest,old in reversed(applied):
                    if old is None:dest.unlink(missing_ok=True)
                    else:copy_atomic(old,dest,old.stat().st_mode&0o777)
                if stopped:
                    dc('up','-d','--no-deps','--force-recreate','api','web')
                    if 'worker' in running:dc('up','-d','--no-deps','--force-recreate','worker')
                print('Rollback kodu zakończony; sprawdź stan usług. Baza nie została nadpisana.',file=sys.stderr)
            except BaseException as err:print(f'Rollback NIE powiódł się: {err}. Zachowano kopię {backup}.',file=sys.stderr)
            raise

if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print(f'Przerwano: {e}',file=sys.stderr);sys.exit(1)
