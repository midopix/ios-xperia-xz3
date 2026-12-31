#!/usr/bin/env python3
"""Poll the XNU Actions run; on success download the xnu-kernel artifact."""
import json, os, subprocess, time, urllib.request, zipfile, io, sys

_p = subprocess.run(
    ['git', 'credential', 'fill'],
    input='protocol=https\nhost=github.com\n\n',
    capture_output=True, text=True, check=True,
)
TOKEN = next(l.split('=', 1)[1] for l in _p.stdout.splitlines()
             if l.startswith('password='))
RUN_ID = '52869171986'
REPO = 'midopix/ios-xperia-xz3'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xnu', 'out')
HEADERS = {
    'Authorization': 'Bearer ' + TOKEN,
    'Accept': 'application/vnd.github+json',
    'User-Agent': 'workbuddy-xz3-monitor',
}


def api(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def log(msg):
    print(msg, flush=True)


deadline = time.time() + 3600  # max 60 min
last = None
while time.time() < deadline:
    try:
        d = api('https://api.github.com/repos/%s/actions/runs/%s' % (REPO, RUN_ID))
        status, conclusion = d['status'], d.get('conclusion')
        cur = (status, conclusion)
        if cur != last:
            log('[%s] status=%s conclusion=%s' % (
                time.strftime('%H:%M:%S'), status, conclusion))
            last = cur
        if status == 'completed':
            if conclusion == 'success':
                log('BUILD SUCCESS - fetching artifacts')
                arts = api('https://api.github.com/repos/%s/actions/runs/%s/artifacts'
                           % (REPO, RUN_ID))
                for a in arts.get('artifacts', []):
                    log('  artifact: %s (%d bytes)' % (a['name'], a['size_in_bytes']))
                    if a['name'] != 'xnu-kernel':
                        continue
                    req = urllib.request.Request(
                        a['archive_download_url'], headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=120) as r:
                        blob = r.read()
                    os.makedirs(OUT, exist_ok=True)
                    with zipfile.ZipFile(io.BytesIO(blob)) as z:
                        names = z.namelist()
                        log('  zip entries: %s' % names)
                        z.extractall(OUT)
                    for n in names:
                        p = os.path.join(OUT, n)
                        if os.path.isfile(p):
                            log('  extracted %s (%d bytes)' % (n, os.path.getsize(p)))
                    log('DONE: kernel in %s' % OUT)
                    sys.exit(0)
                log('ERROR: no xnu-kernel artifact found')
                sys.exit(2)
            else:
                log('BUILD FAILED: %s' % conclusion)
                jobs = api('https://api.github.com/repos/%s/actions/runs/%s/jobs'
                           % (REPO, RUN_ID))
                for j in jobs.get('jobs', []):
                    log('  job %s: %s' % (j['name'], j['conclusion']))
                    for s in j.get('steps', []):
                        if s['conclusion'] == 'failure':
                            log('    FAILED STEP: %s' % s['name'])
                sys.exit(1)
    except Exception as e:
        log('poll error: %r' % e)
    time.sleep(30)

log('TIMEOUT after 60 min')
sys.exit(3)
