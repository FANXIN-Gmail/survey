"""Check a published Pages snapshot against the public build."""
import argparse
import concurrent.futures
import subprocess
import time
from build import DOCS, SITE


def check(path, version):
    name = path.relative_to(DOCS).as_posix()
    if path.name == 'index.html':
        name = name[:-len('index.html')]
    result = subprocess.run(['curl', '--fail', '--silent', '--show-error', '--max-time', '20',
                             SITE + name + '?v=' + version], capture_output=True)
    return result.returncode == 0 and result.stdout == path.read_bytes()


def verify(seconds):
    version = subprocess.check_output(['git','rev-parse','--short','HEAD'],cwd=DOCS,text=True).strip()
    paths = {p for p in DOCS.rglob('*') if p.is_file() and not p.name.startswith('.')}
    deadline = time.monotonic() + seconds
    total = len(paths)
    while paths:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            jobs = {pool.submit(check,p,version): p for p in paths}
            paths = {p for job,p in jobs.items() if not job.result()}
        if paths:
            if time.monotonic() >= deadline:
                raise SystemExit('Not yet verified: '+', '.join(sorted(str(p.relative_to(DOCS)) for p in paths)))
            print(f'Waiting for {len(paths)} of {total} public files',flush=True)
            time.sleep(12)
    print(f'{SITE} matched {total} published files for {version}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wait',type=int,default=180)
    verify(parser.parse_args().wait)
