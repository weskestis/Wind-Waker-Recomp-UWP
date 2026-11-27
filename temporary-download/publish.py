import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

REPO = 'weskestis/Wind-Waker-Recomp-UWP'
TAG = 'wwhd-0.2.2.1-temporary'
ASSETS = {
    'Wind_Waker_HD_Series_X_0.2.2.1_x64.msix': (1564944851, '8439133e077eae236ed2f4c54804357b1c9b6d634331e67b7919c11efa2254a4'),
    'Microsoft.VCLibs.x64.14.00.appx': (896581, '9c17b521f9d690a1f504da5108ed6eec5669eb3a8fd1331eef43e40d84e74283')
}
def gh(*args):
    return subprocess.check_output(['gh',*args])
def fetch(link,path,size,digest):
    target = urllib.parse.urlparse(link)
    assert (target.scheme,target.hostname) == ('https','release-assets.githubusercontent.com')
    for attempt in range(3):
        try:
            h=hashlib.sha256()
            with urllib.request.urlopen(link,timeout=120) as src,path.open('wb') as dst:
                while chunk:=src.read(2**20):
                    dst.write(chunk)
                    h.update(chunk)
            assert path.stat().st_size==size and h.hexdigest()==digest
            return
        except Exception:
            if attempt==2:
                raise RuntimeError('Could not verify '+path.name) from None
            time.sleep(3)
assert os.environ['GITHUB_REPOSITORY']==REPO
assert not json.loads(gh('api',f'repos/{REPO}'))['private']
sources=json.loads(Path('temporary-download/verified-assets.json').read_text())
assert ASSETS.keys()==sources.keys()
with tempfile.TemporaryDirectory() as folder:
    files=[]
    for name,(size,digest) in ASSETS.items():
        p=Path(folder)/name
        fetch(sources[name],p,size,digest)
        files.append(str(p))
    gh('release','create',TAG,'--repo',REPO,'--target','main','--title','Wind Waker HD 0.2.2.1 for Xbox Series X','--notes','Choose the MSIX as the app and the x64 APPX as its dependency in Xbox Device Portal. This download is available for one hour. Package integrity verified. Xbox gameplay has not been tested.','--latest=false','--draft',*files)
    try:
        info=json.loads(gh('release','view',TAG,'--repo',REPO,'--json','assets'))
        assert {a['name']:(a['size'],a['digest']) for a in info['assets']}=={k:(v[0],'sha256:'+v[1]) for k,v in ASSETS.items()}
        gh('release','edit',TAG,'--repo',REPO,'--draft=false','--latest=false')
        release=json.loads(gh('api',f'repos/{REPO}/releases/tags/{TAG}'))
        start=datetime.datetime.fromisoformat(release['published_at'].replace('Z','+00:00'))
        end=start+datetime.timedelta(hours=1)
        # Test unauthenticated access using GitHub's public release download paths.
        for a in release['assets']:
            req=urllib.request.Request(a['browser_download_url'],headers={'Range':'bytes=0-3'})
            with urllib.request.urlopen(req,timeout=60) as response:
                assert response.read(4)==b'PK\x03\x04'
        print('Both public downloads verified. Scheduled withdrawal at '+end.isoformat(),flush=True)
        time.sleep(max(0,(end-datetime.datetime.now(datetime.timezone.utc)).total_seconds()))
    finally:
        for attempt in range(4):
            try:
                gh('release','delete',TAG,'--repo',REPO,'--cleanup-tag','--yes')
                break
            except subprocess.CalledProcessError:
                if attempt==3:
                    raise
                time.sleep(10)
