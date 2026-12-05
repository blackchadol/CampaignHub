"""Temporary HTTPS access through the official Cloudflare quick tunnel."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.local'
STATE=LOCAL/'public-access.json'
URL_FILE=LOCAL/'public-url.txt'
FLAGS=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0


def local_ready():
    try:
        with urllib.request.urlopen('http://127.0.0.1:5000/',timeout=2) as response:
            return response.headers.get('X-CampaignHub-Version')=='seller-media-v2'
    except OSError:
        return False


def start():
    LOCAL.mkdir(exist_ok=True)
    executable=LOCAL/'cloudflared.exe'
    if not executable.exists():
        raise SystemExit('Download official cloudflared-windows-amd64.exe to .local/cloudflared.exe first.')
    if STATE.exists():
        raise SystemExit('Public access state already exists. Use status, or stop before starting again.')
    state={}
    if not local_ready():
        with (LOCAL/'server.log').open('a',encoding='utf-8') as log:
            process=subprocess.Popen([sys.executable,str(ROOT/'scripts'/'serve.py')],cwd=ROOT,
                stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=FLAGS)
        state['server_pid']=process.pid
        STATE.write_text(json.dumps(state),encoding='utf-8')
        for _ in range(40):
            if local_ready():
                break
            if process.poll() is not None:
                raise SystemExit('WSGI server failed to start; inspect .local/server.log.')
            time.sleep(.25)
        if not local_ready():
            raise SystemExit('Port 5000 did not become ready; inspect the existing server before retrying.')
    log_path=LOCAL/'tunnel.log'
    with log_path.open('w',encoding='utf-8') as log:
        tunnel=subprocess.Popen([str(executable),'tunnel','--url','http://127.0.0.1:5000',
            '--no-autoupdate','--protocol','http2'],cwd=ROOT,stdin=subprocess.DEVNULL,
            stdout=log,stderr=log,creationflags=FLAGS)
    state['tunnel_pid']=tunnel.pid
    STATE.write_text(json.dumps(state),encoding='utf-8')
    for _ in range(120):
        output=log_path.read_text(encoding='utf-8',errors='replace')
        match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',output)
        if match:
            state['url']=match.group(0)
            STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
            URL_FILE.write_text(state['url'],encoding='utf-8')
            print('Temporary public HTTPS URL:',state['url'])
            print('Keep this PC, PostgreSQL, WSGI server and tunnel running. The URL changes on restart.')
            return
        if tunnel.poll() is not None:
            raise SystemExit('Tunnel failed to start; inspect .local/tunnel.log.')
        time.sleep(.5)
    raise SystemExit('Tunnel URL was not issued; inspect .local/tunnel.log.')


def stop():
    if not STATE.exists():
        print('No project public access state exists.')
        return
    state=json.loads(STATE.read_text(encoding='utf-8'))
    for key,expected in [('tunnel_pid',str(LOCAL/'cloudflared.exe')),('server_pid',str(ROOT/'scripts'/'serve.py'))]:
        if key not in state:
            continue
        if os.name!='nt':
            raise SystemExit('This process stop helper is Windows-specific.')
        environment=os.environ.copy()
        environment.update(CAMPAIGNHUB_STOP_PID=str(int(state[key])),CAMPAIGNHUB_EXPECTED_COMMAND=expected)
        subprocess.run(['powershell','-NoProfile','-Command',
            '$targetProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $env:CAMPAIGNHUB_STOP_PID"; '
            'if ($targetProcess -and $targetProcess.CommandLine -and '
            '$targetProcess.CommandLine.Contains($env:CAMPAIGNHUB_EXPECTED_COMMAND)) '
            '{ [System.Diagnostics.Process]::GetProcessById([int]$targetProcess.ProcessId).Kill() }'],env=environment,check=True,creationflags=FLAGS)
    STATE.unlink()
    if URL_FILE.exists():
        URL_FILE.unlink()
    print('Project tunnel and owned WSGI server stopped. PostgreSQL remains running.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['start','stop','status'])
    args=parser.parse_args()
    if args.action=='start':
        start()
    elif args.action=='stop':
        stop()
    else:
        print(STATE.read_text(encoding='utf-8') if STATE.exists() else 'Public access is not running.')
