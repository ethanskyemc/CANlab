# CANlab GitHub release uploader 1.0 | Publish verified local artifacts for a pushed tag.
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen

def publish(tag, notes, files):
    repo = 'ethanskyemc/CANlab'
    auth = subprocess.check_output(['git','credential','fill'],
        input='protocol=https\nhost=github.com\n\n', text=True)
    secret = dict(line.split('=',1) for line in auth.splitlines() if '=' in line)['password']
    def post(url, data, mime='application/json'):
        request = Request(url, data, headers={'Authorization':'Bearer '+secret,
            'User-Agent':'CANlab-release','Content-Type':mime})
        with urlopen(request,timeout=300) as response:
            return json.load(response)
    metadata = dict(tag_name=tag,name=tag,body=Path(notes).read_text(),
                    make_latest='false' if tag.startswith('cayenne-') else 'true')
    release = post(f'https://api.github.com/repos/{repo}/releases',json.dumps(metadata).encode())
    print(release['html_url'])
    for f in map(Path,files):
        url = f"https://uploads.github.com/repos/{repo}/releases/{release['id']}/assets?name={quote(f.name)}"
        asset = post(url,f.read_bytes(),'application/octet-stream')
        if asset['size'] != f.stat().st_size or asset['state'] != 'uploaded':
            raise RuntimeError('Check release asset '+f.name)
        print(asset['browser_download_url'])

if __name__ == '__main__':
    publish(sys.argv[1],sys.argv[2],sys.argv[3:])
