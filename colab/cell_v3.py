import glob, hashlib, json, os, shutil, socket, subprocess, sys, tarfile, time, urllib.request

T0 = time.time()
REPO = '/content/Lucy-stack-3'
OUT = REPO + '/out'
DEST = '/content/llama-cpp'
MODEL = '/content/model.gguf'
print('== the frozen contract on this card ==', flush=True)


def step(n, title):
    print('\n-- %d. %s  [%4.0fs]' % (n, title, time.time() - T0), flush=True)


def tail(path, n=25):
    try:
        lines = open(path, errors='replace').read().strip().splitlines()
        return '\n'.join(lines[-n:])
    except Exception as e:
        return '(no log at %s: %s)' % (path, e)


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def run(cmd, timeout=None, **kw):
    if timeout:
        cmd = ['timeout', str(timeout)] + cmd
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


try:
    step(1, 'card')
    smi = shutil.which('nvidia-smi')
    if not smi:
        raise SystemExit('no nvidia-smi in this runtime: the GPU accelerator is not set. '
                         'Runtime > Change runtime type > T4 GPU > Save, then Run all again.')
    card = run([smi, '--query-gpu=name,memory.total,memory.used,driver_version',
                '--format=csv,noheader']).stdout.strip()
    if not card:
        raise SystemExit('nvidia-smi present but reports no GPU.')
    print('card:', card)
    print('os:', ' '.join(open('/etc/os-release').read().split('\n')[0:2]).replace('\n', ' '))
    print('glibc:', (run(['ldd', '--version']).stdout.splitlines() or ['?'])[0])
    print('python:', sys.version.split()[0])

    step(2, 'frozen repo')
    os.environ['GIT_TERMINAL_PROMPT'] = '0'
    if not os.path.isdir(REPO + '/.git'):
        r = run(['git', 'clone', '--depth', '1', '--branch', 'contract',
                 'https://github.com/jasonfarnham81-ops/Lucy-stack-3', REPO], timeout=180)
        if r.returncode != 0:
            raise SystemExit('git clone failed: %s' % (r.stdout + r.stderr).strip()[-600:])
    else:
        # a clone left over from an earlier session can be an older commit; force it to the branch head
        run(['git', 'fetch', '--depth', '1', 'origin', 'contract'], cwd=REPO, timeout=180)
        run(['git', 'reset', '--hard', 'FETCH_HEAD'], cwd=REPO, timeout=60)
        run(['git', 'clean', '-fd'], cwd=REPO, timeout=60)
    os.chdir(REPO)
    print(run(['git', 'log', '--oneline', '-1']).stdout.strip())
    print(run(['sha256sum', 'CONTRACT.md']).stdout.strip())
    r = run(['bash', 'verify_freeze.sh'], timeout=120)
    print(r.stdout.strip())
    if r.returncode != 0:
        raise SystemExit('verify_freeze.sh exit %d: this tree is not the frozen one. Stop here.' % r.returncode)

    step(3, 'pinned CUDA build')
    BUILD = 'b12900'
    ASSET = 'llama-%s-bin-ubuntu-cuda-12.8-x64.tar.gz' % BUILD
    ASSET_SIZE = 229226636
    URL = 'https://github.com/ggml-org/llama.cpp/releases/download/%s/%s' % (BUILD, ASSET)
    TAR = '/tmp/llama-cuda.tar.gz'
    os.makedirs(DEST, exist_ok=True)
    if not os.path.exists(os.path.join(DEST, 'llama-server')):
        t = time.time()
        rc = subprocess.run(['timeout', '900', 'wget', '--timeout=30', '--tries=3',
                             '--progress=dot:giga', '-O', TAR, URL]).returncode
        size = os.path.getsize(TAR) if os.path.exists(TAR) else 0
        print('wget exit %d, %d bytes in %.0fs' % (rc, size, time.time() - t))
        if rc != 0 or size != ASSET_SIZE:
            raise SystemExit('download failed: exit %d, %d bytes (expected %d). '
                             'The asset URL is %s' % (rc, size, ASSET_SIZE, URL))
        subprocess.run(['tar', '-xzf', TAR, '-C', DEST, '--strip-components=1'], check=True)
    server = os.path.join(DEST, 'llama-server')
    if not os.path.exists(server):
        raise SystemExit('unpacked the asset but %s is not there: %s' % (server, sorted(os.listdir(DEST))[:20]))
    os.chmod(server, 0o755)
    libp = DEST
    os.environ['LD_LIBRARY_PATH'] = libp + ':/usr/local/cuda/lib64:' + os.environ.get('LD_LIBRARY_PATH', '')
    v = run([server, '--version'], timeout=120)
    print(('llama-server: ' + (v.stdout + v.stderr)).strip()[:300])
    if v.returncode != 0:
        raise SystemExit('the pinned llama-server cannot run on this runtime:\n%s\n'
                         'Nothing below can work with it. Copy this block.'
                         % '\n'.join((v.stdout + v.stderr).strip().splitlines()[-12:]))
    if not os.path.exists(os.path.join(libp, 'libggml-cuda.so')):
        raise SystemExit('libggml-cuda.so is not in %s: %s' % (libp, sorted(os.listdir(libp))[:20]))
    ldd = subprocess.run(['bash', '-c', 'ldd %s/libggml-cuda.so 2>&1 | grep -E "not found" || true' % libp],
                         capture_output=True, text=True).stdout.strip()
    if ldd:
        print('CUDA library unresolved (the start test below is the real check):\n%s' % ldd)
    else:
        print('cuda libs: all resolved')

    step(4, 'pinned weights')
    MODEL_URL = ('https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/'
                 'qwen2.5-0.5b-instruct-q4_k_m.gguf')
    MODEL_SHA = '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
    MODEL_SIZE = 491400032
    if not (os.path.exists(MODEL) and os.path.getsize(MODEL) == MODEL_SIZE):
        if os.path.exists(MODEL):
            os.remove(MODEL)
        t = time.time()
        req = urllib.request.Request(MODEL_URL, headers={'User-Agent': 'lucy-contract/1.0'})
        n = last = 0
        with urllib.request.urlopen(req, timeout=60) as r, open(MODEL, 'wb') as f:
            total = int(r.headers.get('Content-Length') or 0)
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                n += len(chunk)
                if n - last >= (64 << 20) or n == total:
                    last = n
                    print('%4.0f / %4.0f MB  %5.1f MB/s  %3.0fs'
                          % (n / 2**20, total / 2**20, n / 2**20 / max(1e-9, time.time() - t), time.time() - t),
                          flush=True)
    h = hashlib.sha256()
    with open(MODEL, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    got = h.hexdigest()
    print('model bytes', os.path.getsize(MODEL), 'sha256', got)
    if got != MODEL_SHA:
        raise SystemExit('model hash differs from the frozen experiment: %s' % got)

    step(5, 'start test, 20 s on this card')
    port = free_port()
    print('free port %d' % port, flush=True)
    proc = subprocess.Popen([server, '-m', MODEL, '-c', '512', '--no-warmup', '--port', str(port)],
                            stdout=open('/content/smoke.log', 'w'), stderr=subprocess.STDOUT)
    ok = False
    t = time.time()
    while time.time() - t < 180:
        if proc.poll() is not None:
            break
        if time.time() - t > 20:
            break
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/health' % port, timeout=5) as r:
                if json.loads(r.read().decode()).get('status') == 'ok':
                    ok = True
                    break
        except Exception:
            time.sleep(1)
    if ok:
        body = json.dumps({'messages': [{'role': 'user', 'content': 'ping'}]}).encode()
        req = urllib.request.Request('http://127.0.0.1:%d/apply-template' % port, data=body,
                                     headers={'Content-Type': 'application/json'})
        prompt = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())['prompt']
        print('PASS in %.0fs: /health ok, /apply-template gave a %d-character prompt' % (time.time() - t, len(prompt)))
    try:
        proc.kill(); proc.wait(timeout=30)
    except Exception:
        pass
    if not ok:
        raise SystemExit('START TEST FAILED after %.0fs (exit %s). The long run would fail the same way.'
                         '\n%s' % (time.time() - t, proc.poll(), tail('/content/smoke.log')))

    step(6, 'the run, streamed')
    os.makedirs(OUT, exist_ok=True)
    os.environ['PYTHONUNBUFFERED'] = '1'
    run_port = free_port()
    print('free port %d for the runner' % run_port, flush=True)
    cmd = ['bash', 'run_4070ti.sh', '--model', MODEL, '--server', server,
           '--out', OUT, '--port', str(run_port)]
    print('starting: %s' % ' '.join(cmd), flush=True)
    p = subprocess.Popen(cmd, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    runlog = open('/content/run.log', 'w')
    for line in p.stdout:
        line = line.rstrip('\n')
        print('[%5.0fs] %s' % (time.time() - T0, line), flush=True)
        runlog.write(line + '\n'); runlog.flush()
    rc = p.wait()
    runlog.close()
    print('run exit %d after %.0fs, log at /content/run.log' % (rc, time.time() - T0))
except SystemExit as e:
    print('\nSTOPPED: %s' % e)
except Exception as e:
    import traceback
    traceback.print_exc()
    print('\nSTOPPED at %.0fs: %s: %s' % (time.time() - T0, type(e).__name__, e))
finally:
    print('\n== FINAL STATE (always printed) ==', flush=True)
    print('elapsed %.0fs' % (time.time() - T0))
    print('card: %s' % (globals().get('card') or 'not read'))
    print('out/ has: %s' % (sorted(os.listdir(OUT)) if os.path.isdir(OUT) else 'no out/ dir: the runner never started'))
    for path in ['/content/run.log'] + sorted(glob.glob(OUT + '/server-*.log'), key=os.path.getmtime)[-1:]:
        if os.path.exists(path):
            print('-- tail of %s --' % path)
            print(tail(path, 40))
    if not os.path.exists(OUT + '/receipt.json'):
        print('NO RECEIPT: nothing was measured. Everything above says where it stopped.')
    else:
        os.chdir(REPO)
        print(open(OUT + '/run_env.txt').read())
        verifier = '/tmp/verify_receipt.py'
        try:
            blob = urllib.request.urlopen('https://raw.githubusercontent.com/jasonfarnham81-ops/'
                                          'Lucy-stack-3/contract/verify_receipt.py', timeout=30).read()
            open(verifier, 'wb').write(blob)
            print('checker: branch copy, sha256 %s' % hashlib.sha256(blob).hexdigest()[:12])
        except Exception as e:
            verifier = 'verify_receipt.py'
            print('checker: clone copy (%s)' % e)
        vr = run(['python3', verifier, OUT + '/receipt.json'])
        print((vr.stdout or vr.stderr).strip())
        print('verify_exit:', vr.returncode, '(0 = receipt checks out)')
        tgz = '/content/lucy-cuda-evidence.tar.gz'
        with tarfile.open(tgz, 'w:gz') as t:
            t.add('out')
        print('evidence_sha256:', hashlib.sha256(open(tgz, 'rb').read()).hexdigest())
        print('--- full receipt.json ---')
        print(open(OUT + '/receipt.json').read())
        print('SEND THE BLOCK ABOVE, or download /content/lucy-cuda-evidence.tar.gz from the file browser.')