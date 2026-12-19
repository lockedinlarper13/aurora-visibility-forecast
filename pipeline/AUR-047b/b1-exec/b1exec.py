#!/usr/bin/env python3
"""B1 / AUR-047b journaled GFS byte-range executor.

Authority: Aurora_Data_v3/tasks/OVERNIGHT/CLAUDE_REPLIES.md lines 41-52 (04:25Z admission
standard) and 86-95 (06:45Z §2.8 amendment), recorded in DECISIONS.md.

Guarantees implemented here (see test_b1exec.py):
  * SQLite journal, rollback-journal mode, synchronous=EXTRA + fullfsync; one durable
    reservation row is committed BEFORE each request and the receipt (UTC start/end, URL,
    exact request headers, status, response headers, body bytes received, SHA-256,
    disposition, bytes charged) is committed BEFORE the worker issues its next request.
  * Global byte budget: before every GET the worst case (read limit + 1 + socket slack) is
    reserved; a request is refused if committed + reserved would exceed the cap.  A body
    read cleanly to EOF is charged at the bytes received; anything else (abort, oversize,
    reset, timeout, kill) is charged at the FULL reservation.  Interrupted reservations
    from a killed process stay charged.  HEADs are journaled but never charged.
  * At most 4 parallel requests; at most 3 retries (4 attempts) per item, counted across
    restarts; exponential backoff; no automatic redirects (http.client never follows).
  * Range GETs send the exact Range and If-Match headers and require HTTP 206, exact
    inclusive Content-Range, exact Content-Length and received count; a 200 is rejected
    and charged.
  * Resumable: items with a final disposition are never redone.
"""
import argparse, csv, datetime as dt, hashlib, http.client, json, os, random, re, socket, sqlite3, ssl, sys, threading, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
AUR = HERE.parent                                   # .../AUR-047b
DATA_ROOT = Path(os.environ.get('AUR040_ROOT', '/Users/leo/Aurora_Data_v3'))
CAP = 2_000_000_000
UA = 'Aurora AUR-047b (leonardobertolucci1027@gmail.com)'   # exact UA of extend.py
REAL_BASE = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
SLACK = 4 * 1024 * 1024        # in-flight socket data that may arrive after an abort
ERR_BODY_MAX = 65536           # max error-body bytes read on a non-success response
MAX_PARALLEL = 4
MAX_RETRIES = 3
SEED = 20261206
MANIFEST_SHA = '2753f2706a17f9f6953c9b10a7df415843f0677c1ecb49558491199d3a0c44df'
PLAN_SHA = '1fcdc18827bc82614e2a5b9b2bbd842ad1b885832c630e5ce99e56db96deec35'
PROVENANCE = ('local_bytes_decode_verified + audit_redownload_match(122, seed 20261206); '
              'original transfer receipt lost')
FINAL = 'final'
OUT = HERE                     # output root for fetched messages (tests point this at a temp dir)


def now():
    return dt.datetime.now(dt.UTC).isoformat()


class BudgetExhausted(Exception):
    pass


class Halt(Exception):
    pass


# ----------------------------------------------------------------------------- journal
class Journal:
    def __init__(self, path, cap=CAP):
        self.lock = threading.RLock()
        self.path = Path(path)
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False, timeout=120)
        self.db.execute('PRAGMA journal_mode=DELETE')
        self.db.execute('PRAGMA synchronous=EXTRA')
        self.db.execute('PRAGMA fullfsync=ON')
        self.db.execute('PRAGMA checkpoint_fullfsync=ON')
        if self.db.execute('PRAGMA synchronous').fetchone()[0] != 3:
            raise Halt('synchronous=EXTRA not active')
        if self.db.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
            raise Halt('rollback journal mode not active')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(
              id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT NOT NULL, attempt_no INTEGER NOT NULL,
              method TEXT NOT NULL, url TEXT NOT NULL, request_headers TEXT NOT NULL,
              counts_budget INTEGER NOT NULL, reserved INTEGER NOT NULL,
              start_utc TEXT NOT NULL, end_utc TEXT, status INTEGER, response_headers TEXT,
              bytes_received INTEGER, sha256 TEXT, clean_eof INTEGER, disposition TEXT,
              charged INTEGER, error TEXT, pid INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS items(
              item_id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL,
              disposition TEXT, result TEXT, updated_utc TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS attempts_item ON attempts(item_id);
        ''')
        with self.tx():
            row = self.db.execute("SELECT v FROM meta WHERE k='cap'").fetchone()
            if row is None:
                self.db.execute("INSERT INTO meta VALUES('cap',?)", (str(cap),))
                self.db.execute("INSERT INTO meta VALUES('created_utc',?)", (now(),))
            elif int(row[0]) != cap:
                raise Halt(f'journal cap {row[0]} != requested cap {cap}')
            # Reservations left open by a killed process stay charged at the reservation.
            self.db.execute("""UPDATE attempts SET end_utc=?, disposition='interrupted_reservation_kept',
                               charged=reserved, error='process ended before receipt was journaled'
                               WHERE end_utc IS NULL""", (now(),))
        self.cap = cap

    class _Tx:
        def __init__(s, j): s.j = j
        def __enter__(s):
            s.j.lock.acquire()
            try:
                s.j.db.execute('BEGIN IMMEDIATE')
            except BaseException:
                s.j.lock.release(); raise
        def __exit__(s, et, ev, tb):
            try:
                s.j.db.execute('COMMIT' if et is None else 'ROLLBACK')
            finally:
                s.j.lock.release()

    def tx(self):
        return Journal._Tx(self)

    def q(self, sql, args=()):
        with self.lock:                     # one shared connection: serialize every statement
            return self.db.execute(sql, args).fetchall()

    def committed(self):
        with self.lock:
            return self._committed()

    def _committed(self):
        return self.db.execute('''SELECT COALESCE(SUM(CASE WHEN end_utc IS NULL THEN reserved ELSE charged END),0)
                                  FROM attempts WHERE counts_budget=1''').fetchone()[0]

    def charged_final(self):
        return self.q('SELECT COALESCE(SUM(charged),0) FROM attempts WHERE counts_budget=1 AND end_utc IS NOT NULL')[0][0]

    def reserve(self, item_id, method, url, req_headers, reserved, counts):
        with self.tx():
            n = self.db.execute('SELECT COUNT(*) FROM attempts WHERE item_id=?', (item_id,)).fetchone()[0]
            if counts and self._committed() + reserved > self.cap:
                raise BudgetExhausted(f'{item_id}: committed {self._committed()} + reserve {reserved} > cap {self.cap}')
            cur = self.db.execute('''INSERT INTO attempts(item_id,attempt_no,method,url,request_headers,counts_budget,
                                     reserved,start_utc,pid) VALUES(?,?,?,?,?,?,?,?,?)''',
                                  (item_id, n + 1, method, url, json.dumps(req_headers), int(counts), reserved, now(), os.getpid()))
            return cur.lastrowid

    def finish(self, aid, r, disposition, charged):
        with self.tx():
            self.db.execute('''UPDATE attempts SET end_utc=?, status=?, response_headers=?, bytes_received=?, sha256=?,
                               clean_eof=?, disposition=?, charged=?, error=? WHERE id=?''',
                            (r['end_utc'], r['status'], json.dumps(r['headers']), r['received'], r['sha256'],
                             int(r['eof']), disposition, charged, r['error'], aid))

    def attempts_used(self, item_id):
        return self.q('SELECT COUNT(*) FROM attempts WHERE item_id=?', (item_id,))[0][0]

    def item(self, item_id):
        rows = self.q('SELECT state,disposition,result FROM items WHERE item_id=?', (item_id,))
        if not rows:
            return None
        row = rows[0]
        return dict(state=row[0], disposition=row[1], result=json.loads(row[2]) if row[2] else None)

    def set_item(self, item_id, kind, disposition, result, state=FINAL):
        with self.tx():
            self.db.execute('''INSERT INTO items VALUES(?,?,?,?,?,?) ON CONFLICT(item_id) DO UPDATE SET
                               state=excluded.state, disposition=excluded.disposition, result=excluded.result,
                               updated_utc=excluded.updated_utc''',
                            (item_id, kind, state, disposition, json.dumps(result, sort_keys=True), now()))

    def export_jsonl(self, path):
        cols = [d[1] for d in self.q('PRAGMA table_info(attempts)')]
        with open(path, 'w') as f:
            for row in self.q('SELECT * FROM attempts ORDER BY id'):
                d = dict(zip(cols, row))
                for k in ('request_headers', 'response_headers'):
                    d[k] = json.loads(d[k]) if d[k] else None
                f.write(json.dumps(d, sort_keys=True) + '\n')
            f.flush(); os.fsync(f.fileno())


# --------------------------------------------------------------------------- transport
class Transport:
    def __init__(self, base=REAL_BASE, allow_test=False, timeout=60):
        u = urlsplit(base)
        if u.scheme == 'https' and u.hostname == 'noaa-gfs-bdp-pds.s3.amazonaws.com' and u.port is None:
            self.ctx = ssl.create_default_context()      # certificate + hostname verification ON
            if self.ctx.verify_mode != ssl.CERT_REQUIRED or not self.ctx.check_hostname:
                raise Halt('TLS verification not active')
        elif allow_test and u.scheme == 'http' and u.hostname == '127.0.0.1':
            self.ctx = None
        else:
            raise Halt('unapproved base URL ' + base)
        self.base, self.host, self.port, self.timeout = base, u.hostname, u.port, timeout

    def url(self, key):
        return self.base + key

    def headers_for(self, extra):
        h = {'Host': self.host if self.port is None else f'{self.host}:{self.port}', 'User-Agent': UA,
             'Accept-Encoding': 'identity', 'Connection': 'close'}
        h.update(extra or {})
        return h

    def request(self, method, key, headers, read_limit):
        """One request, no redirects, no implicit retry. Returns receipt dict."""
        res = dict(status=None, headers={}, received=0, sha256=None, eof=False, error=None, body=b'',
                   overflow=False, end_utc=None)
        if self.ctx:
            c = http.client.HTTPSConnection(self.host, timeout=self.timeout, context=self.ctx)
        else:
            c = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        buf = bytearray()
        try:
            c.putrequest(method, '/' + urlsplit(self.base + key).path.lstrip('/'), skip_host=True, skip_accept_encoding=True)
            for k, v in headers.items():
                c.putheader(k, v)
            c.endheaders()
            r = c.getresponse()
            res['status'] = r.status
            hd = {}
            for k, v in r.getheaders():
                k = k.lower(); hd[k] = v if k not in hd else hd[k] + ', ' + v
            res['headers'] = hd
            if method == 'HEAD':
                res['eof'] = True
            else:
                limit = read_limit if r.status in (200, 206) else min(read_limit, ERR_BODY_MAX)
                while len(buf) <= limit:
                    chunk = r.read1(min(65536, limit + 1 - len(buf)))
                    if not chunk:
                        res['eof'] = True
                        break
                    buf += chunk
                if len(buf) > limit:
                    res['overflow'] = True
        except Exception as e:  # noqa: BLE001 - every transport failure is journaled
            res['error'] = f'{type(e).__name__}: {e}'
        finally:
            try:
                c.close()
            except Exception:
                pass
        res['received'] = len(buf)
        res['body'] = bytes(buf)
        res['sha256'] = hashlib.sha256(buf).hexdigest() if method != 'HEAD' else None
        res['end_utc'] = now()
        return res


def charge_for(res, reserved, method):
    if method == 'HEAD':
        return 0
    if res['eof'] and not res['error'] and not res['overflow']:
        return res['received']
    return reserved


RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class Executor:
    def __init__(self, journal, transport, backoff=1.0, stop=None):
        self.j, self.t, self.backoff = journal, transport, backoff
        self.stop = stop or threading.Event()

    def _loop(self, item_id, kind, method, key, extra_headers, read_limit, judge, counts=True):
        """Generic attempt loop. judge(res) -> (disposition, ok, retryable, result_dict)."""
        done = self.j.item(item_id)
        if done and done['state'] == FINAL:
            return done['disposition'], done['result'], None
        last = None
        while True:
            if self.stop.is_set():
                raise Halt('stop requested')
            if self.j.attempts_used(item_id) >= 1 + MAX_RETRIES:
                disp = 'transport_failure_retries_exhausted'
                result = dict(last_error=last, attempts=self.j.attempts_used(item_id))
                self.j.set_item(item_id, kind, disp, result)
                return disp, result, None
            n = self.j.attempts_used(item_id)
            if n:
                time.sleep(self.backoff * 2 ** (n - 1))
            headers = self.t.headers_for(extra_headers)
            reserved = (max(read_limit, ERR_BODY_MAX) + 1 + SLACK) if counts else 0
            aid = self.j.reserve(item_id, method, self.t.url(key), headers, reserved, counts)
            res = self.t.request(method, key, headers, read_limit)
            disp, ok, retry, result = judge(res)
            charged = charge_for(res, reserved, method)
            self.j.finish(aid, res, disp, charged)          # durable receipt before anything else
            result.update(attempt_id=aid, end_utc=res['end_utc'], status=res['status'], response_headers=res['headers'],
                          bytes_received=res['received'], sha256=res['sha256'], charged=charged)
            if retry:
                last = f'{disp}: {res["error"] or res["status"]}'
                continue
            return disp, result, (res['body'] if ok else None)

    # --- HEAD (metadata only, never charged)
    def head(self, item_id, key):
        def judge(res):
            if res['error']:
                return 'transport_error', False, True, {}
            s = res['status']
            if s in RETRYABLE_STATUS:
                return f'http_{s}_retryable', False, True, {}
            h = res['headers']
            if s == 200:
                return 'head_ok', True, False, dict(etag=h.get('etag'), last_modified=h.get('last-modified'),
                                                   content_length=h.get('content-length'),
                                                   version_id=h.get('x-amz-version-id', 'ABSENT'))
            if s == 404:
                return 'not_found_404', False, False, {}
            if 300 <= s < 400:
                return f'redirect_{s}_not_followed', False, False, dict(location=h.get('location'))
            if s == 403:
                return 'access_denied_403', False, False, {}
            return f'http_{s}', False, False, {}
        disp, result, _ = self._loop(item_id, 'head', 'HEAD', key, {}, 0, judge, counts=False)
        if not (self.j.item(item_id) or {}).get('state') == FINAL:
            self.j.set_item(item_id, 'head', disp, result)
        return disp, result

    # --- exact byte range
    def range_get(self, item_id, key, a, b, total=None, etag=None, expected_sha=None, sink=None):
        length = b - a + 1
        extra = {'Range': f'bytes={a}-{b}'}
        if etag:
            extra['If-Match'] = etag

        def judge(res):
            s, h = res['status'], res['headers']
            if res['error'] and s is None:
                return 'transport_error', False, True, {}
            if s == 200:
                return 'rejected_whole_object_200', False, False, {}
            if s in RETRYABLE_STATUS:
                return f'http_{s}_retryable', False, True, {}
            if s == 412:
                return 'precondition_failed_412_etag_changed', False, False, {}
            if s == 404:
                return 'not_found_404', False, False, {}
            if s == 403:
                return 'access_denied_403', False, False, {}
            if s is not None and 300 <= s < 400:
                return f'redirect_{s}_not_followed', False, False, dict(location=h.get('location'))
            if s != 206:
                return f'rejected_status_{s}', False, False, {}
            cr = h.get('content-range', '')
            want = f'bytes {a}-{b}/{total}' if total is not None else None
            if (want and cr != want) or (not want and not re.fullmatch(rf'bytes {a}-{b}/\d+', cr)):
                return 'rejected_content_range_mismatch', False, False, dict(content_range=cr, expected=want)
            if h.get('content-length') != str(length):
                return 'rejected_content_length_mismatch', False, False, dict(content_length=h.get('content-length'))
            if etag and h.get('etag') != etag:
                return 'rejected_etag_mismatch', False, False, dict(etag=h.get('etag'))
            if res['error'] or not res['eof'] or res['received'] != length:
                # truncated / reset mid-body: transport failure, retry
                return 'short_or_interrupted_body', False, True, {}
            if expected_sha is not None:
                if res['sha256'] == expected_sha:
                    return 'audit_match', True, False, dict(content_range=cr, etag=h.get('etag'),
                                                           last_modified=h.get('last-modified'))
                return 'audit_mismatch', True, False, dict(content_range=cr, expected_sha256=expected_sha)
            return 'range_ok', True, False, dict(content_range=cr, etag=h.get('etag'), last_modified=h.get('last-modified'))

        disp, result, body = self._loop(item_id, 'range', 'GET', key, extra, length, judge)
        if body is not None and sink is not None:
            disp, extra_result = sink(body, disp, result)
            result.update(extra_result)
        if not (self.j.item(item_id) or {}).get('state') == FINAL:
            self.j.set_item(item_id, 'range', disp, result)
        return disp, result

    # --- whole small object (the .idx), conditional on archived ETag
    def get_object(self, item_id, key, size, etag, sink=None):
        def judge(res):
            s, h = res['status'], res['headers']
            if res['error'] and s is None:
                return 'transport_error', False, True, {}
            if s in RETRYABLE_STATUS:
                return f'http_{s}_retryable', False, True, {}
            if s == 412:
                return 'precondition_failed_412_etag_changed', False, False, {}
            if s == 404:
                return 'not_found_404', False, False, {}
            if s is not None and 300 <= s < 400:
                return f'redirect_{s}_not_followed', False, False, {}
            if s != 200:
                return f'rejected_status_{s}', False, False, {}
            if h.get('content-length') != str(size) or (etag and h.get('etag') != etag):
                return 'rejected_identity_mismatch', False, False, dict(content_length=h.get('content-length'), etag=h.get('etag'))
            if res['error'] or not res['eof'] or res['received'] != size:
                return 'short_or_interrupted_body', False, True, {}
            return 'object_ok', True, False, dict(etag=h.get('etag'), last_modified=h.get('last-modified'))
        disp, result, body = self._loop(item_id, 'object', 'GET', key, {'If-Match': etag} if etag else {}, size, judge)
        if body is not None and sink is not None:
            disp, extra_result = sink(body, disp, result)
            result.update(extra_result)
        if not (self.j.item(item_id) or {}).get('state') == FINAL:
            self.j.set_item(item_id, 'object', disp, result)
        return disp, result


def run_parallel(fn, jobs, stop):
    """Run fn(job) with <=4 workers; stop launching new jobs once stop is set or budget runs out."""
    out, errors = {}, []
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
        futs = {pool.submit(_guard, fn, job, stop): job for job in jobs}
        for f in as_completed(futs):
            job = futs[f]
            try:
                out[job] = f.result()
            except BudgetExhausted as e:
                stop.set(); errors.append(('budget_exhausted', job, str(e)))
            except Halt as e:
                errors.append(('halt', job, str(e)))
            except Exception as e:  # noqa: BLE001
                stop.set(); errors.append(('error', job, f'{type(e).__name__}: {e}'))
    return out, errors


def _guard(fn, job, stop):
    if stop.is_set():
        raise Halt('stop requested before start')
    return fn(job)


def fsync_write(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    with open(tmp, 'wb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sha_file(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


# ---------------------------------------------------------------- generic spec runner (tests)
def run_spec(args):
    """Run range items from a JSON spec. Used by the kill/resume test against the mock server."""
    spec = json.loads(Path(args.spec).read_text())
    j = Journal(args.journal, cap=args.cap)
    ex = Executor(j, Transport(args.base, allow_test=args.allow_test), backoff=args.backoff)

    def one(i):
        it = spec[i]
        return ex.range_get(it['id'], it['key'], it['a'], it['b'], it.get('total'), it.get('etag'), it.get('sha256'))
    out, errors = run_parallel(one, list(range(len(spec))), ex.stop)
    print(json.dumps(dict(done=len(out), errors=errors, charged=j.charged_final()), sort_keys=True), flush=True)


# ------------------------------------------------------------------------------ real phases
def load_inputs():
    mpath = AUR / 'offline-recovery-check/manifest.jsonl'
    ppath = AUR / 'audit-plan/plan.json'
    if sha_file(mpath) != MANIFEST_SHA or sha_file(ppath) != PLAN_SHA:
        raise Halt('pinned input hash mismatch')
    rows = [json.loads(x) for x in mpath.read_text().splitlines()]
    plan = json.loads(ppath.read_text())
    keys = [r['expected_object_key'] for r in rows]
    if len(rows) != 2434 or len(set(keys)) != 2434:
        raise Halt('manifest population not 2,434 unique keys')
    # Re-derive the seeded sample independently and require identity with plan.json.
    pop = sorted(rows, key=lambda r: r['expected_object_key'])
    draw = random.Random(SEED).sample(pop, max(120, -(-len(pop) * 5 // 100)))
    if [r['expected_object_key'] for r in draw] != [s['key'] for s in plan['sample']]:
        raise Halt('re-derived sample differs from plan.json')
    if plan['sample_count'] != 122 or sum(s['size'] for s in plan['sample']) != 101_717_142:
        raise Halt('plan sample count/bytes unexpected')
    by_key = {r['expected_object_key']: r for r in rows}
    for s in plan['sample']:
        r = by_key[s['key']]
        if (s['start'], s['end'], s['sha256'], s['etag']) != (r['candidate_start'], r['candidate_end_inclusive'],
                                                               r['payload_sha256'], r['listed_payload']['etag']):
            raise Halt('plan sample row disagrees with manifest: ' + s['key'])
    return rows, plan


def open_real():
    j = Journal(HERE / 'journal.sqlite', cap=CAP)
    return j, Executor(j, Transport(REAL_BASE), backoff=1.0)


def phase_dryrun(_args):
    rows, plan = load_inputs()
    j = Journal(HERE / 'journal.sqlite', cap=CAP)
    committed = j.committed()
    lines = [f'B1 dry run {now()}  (no network)', f'cap_new_bytes={CAP}', f'committed_so_far={committed}',
             f'prior_transfer=unknown; local evidence 2.25 GB (2,248,470,566 bytes on disk)',
             f'HEAD targets (uncharged): {len(rows)}', f'audit sample: n={plan["sample_count"]} seed={SEED}',
             f'per-request reservation slack={SLACK} bytes; parallel<= {MAX_PARALLEL}; retries<= {MAX_RETRIES}', '',
             'draw manifest_line key range_inclusive bytes archived_etag']
    total = 0
    for i, s in enumerate(plan['sample'], 1):
        total += s['size']
        lines.append(f'{i:3d} {s["manifest_line"]:5d} {s["key"]} bytes={s["start"]}-{s["end"]} {s["size"]} {s["etag"]}')
    worst_first = sum(s['size'] + 1 + SLACK for s in plan['sample'][:MAX_PARALLEL])
    lines += ['', f'audit body bytes if every first attempt succeeds: {total}',
              f'worst case if every attempt (4 per item) is charged at full reservation: {sum(4*(s["size"]+1+SLACK) for s in plan["sample"])}',
              f'max simultaneously reserved: {worst_first}',
              f'remaining after clean audit: {CAP - committed - total}']
    txt = '\n'.join(lines) + '\n'
    (HERE / 'dryrun.txt').write_text(txt)
    print(txt)


def phase_heads(_args):
    rows, _ = load_inputs()
    j, ex = open_real()

    def one(i):
        r = rows[i]
        return ex.head(f'head:{r["expected_object_key"]}', r['expected_object_key'])
    out, errors = run_parallel(one, list(range(len(rows))), ex.stop)
    res = []
    for r in rows:
        it = j.item(f'head:{r["expected_object_key"]}')
        lp = r['listed_payload']
        rec = dict(manifest_line=r['quarantine_line'], key=r['expected_object_key'],
                   head_disposition=it['disposition'] if it else 'not_run', archived=lp)
        if it and it['disposition'] == 'head_ok':
            h = it['result']
            lm_ok = parsedate_to_datetime(h['last_modified']) == dt.datetime.fromisoformat(lp['last_modified'].replace('Z', '+00:00'))
            rec.update(head_utc_attempt_id=h['attempt_id'], head_end_utc=h.get('end_utc'), etag=h['etag'], last_modified=h['last_modified'],
                       content_length=h['content_length'], version_id=h['version_id'],
                       etag_match=h['etag'] == lp['etag'], size_match=int(h['content_length']) == lp['size'],
                       last_modified_match=lm_ok)
            rec['identity_match'] = rec['etag_match'] and rec['size_match'] and rec['last_modified_match']
        else:
            rec['identity_match'] = False
        res.append(rec)
    with open(HERE / 'heads.jsonl', 'w') as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + '\n')
    summ = dict(objects=len(rows), heads_ok=sum(x['head_disposition'] == 'head_ok' for x in res),
                identity_match=sum(x['identity_match'] for x in res),
                etag_mismatch=sum(x.get('etag_match') is False for x in res),
                size_mismatch=sum(x.get('size_match') is False for x in res),
                last_modified_mismatch=sum(x.get('last_modified_match') is False for x in res),
                version_id_absent=sum(x.get('version_id') == 'ABSENT' for x in res),
                version_id_present=sum(x.get('version_id') not in (None, 'ABSENT') for x in res),
                dispositions=Counter(x['head_disposition'] for x in res),
                mismatches=[x for x in res if not x['identity_match']], run_errors=errors)
    (HERE / 'head_summary.json').write_text(json.dumps(summ, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: v for k, v in summ.items() if k != 'mismatches'}, sort_keys=True), 'mismatch rows:', len(summ['mismatches']))


def phase_audit(_args):
    rows, plan = load_inputs()
    by_key = {r['expected_object_key']: r for r in rows}
    j, ex = open_real()

    def one(i):
        s = plan['sample'][i]
        local = AUR / by_key[s['key']]['path']
        if sha_file(local) != s['sha256']:
            raise Halt('local quarantined bytes changed: ' + str(local))

        def keep_mismatch(body, disp, result):
            if disp == 'audit_mismatch':
                fsync_write(HERE / 'audit_mismatch' / (s['key'].replace('/', '_') + '.bin'), body)
                ex.stop.set()
            return disp, dict(local_path=str(local), local_sha256=s['sha256'])
        return ex.range_get(f'audit:{s["key"]}', s['key'], s['start'], s['end'], s['object_bytes'], s['etag'],
                            s['sha256'], sink=keep_mismatch)
    out, errors = run_parallel(one, list(range(len(plan['sample']))), ex.stop)
    res = []
    for i, s in enumerate(plan['sample'], 1):
        it = j.item(f'audit:{s["key"]}')
        res.append(dict(draw=i, manifest_line=s['manifest_line'], key=s['key'], range=f'{s["start"]}-{s["end"]}',
                        bytes=s['size'], expected_sha256=s['sha256'], disposition=it['disposition'] if it else 'not_run',
                        received_sha256=(it or {}).get('result', {}) and it['result'].get('sha256'),
                        attempt_id=(it or {}).get('result', {}) and it['result'].get('attempt_id')))
    with open(HERE / 'audit_results.jsonl', 'w') as f:
        for x in res:
            f.write(json.dumps(x, sort_keys=True) + '\n')
    c = Counter(x['disposition'] for x in res)
    summ = dict(sample=len(res), dispositions=c, matched=c['audit_match'],
                matched_bytes=sum(x['bytes'] for x in res if x['disposition'] == 'audit_match'),
                charged_total_journal=j.charged_final(), run_errors=errors)
    (HERE / 'audit_summary.json').write_text(json.dumps(summ, indent=1, sort_keys=True) + '\n')
    print(json.dumps(summ, sort_keys=True))


def phase_admit(_args):
    rows, plan = load_inputs()
    heads = {x['key']: x for x in map(json.loads, (HERE / 'heads.jsonl').read_text().splitlines())}
    audit = {x['key']: x for x in map(json.loads, (HERE / 'audit_results.jsonl').read_text().splitlines())}
    if len(audit) != 122 or any(x['disposition'] != 'audit_match' for x in audit.values()):
        raise Halt('audit not 122/122 matched: no admission')
    if len(heads) != 2434 or not all(x['identity_match'] for x in heads.values()):
        raise Halt('HEAD identity not matched for all 2,434: no admission')
    out = HERE / 'admission_manifest.jsonl'
    with open(out, 'w') as f:
        for r in rows:
            k = r['expected_object_key']; h = heads[k]
            if sha_file(AUR / r['path']) != r['payload_sha256']:
                raise Halt('local bytes changed ' + r['path'])
            if r['errors'] or r['status'] != 'local_pass_provenance_unknown' or r['local_payload_bytes'] != r['expected_range_bytes']:
                raise Halt('manifest row not a local pass ' + k)
            rec = dict(expected_object_key=k, cycle_utc=r['cycle_utc'], hour=r['hour'], valid_utc=r['valid_utc'],
                       local_path=str(AUR / r['path']), local_path_rel_AUR047b=r['path'],
                       byte_range_inclusive=[r['candidate_start'], r['candidate_end_inclusive']],
                       bytes=r['local_payload_bytes'], payload_sha256=r['payload_sha256'],
                       index_path=r['index_path'], index_record=r['index_record'], index_sha256=r['index_sha256'],
                       decoded=r['decoded'], decoded_value_count=r['decoded_value_count'],
                       listed_payload=r['listed_payload'], source_manifest_line=r['quarantine_line'],
                       head_identity=dict(attempt_id=h['head_utc_attempt_id'], received_utc=h.get('head_end_utc'), etag=h['etag'], last_modified=h['last_modified'],
                                          content_length=h['content_length'], version_id=h['version_id']),
                       standard_04_25Z=dict(a_sha256_recorded=True, b_length_equals_idx_range=True,
                                            c_decode_tcdc_times_grid=True, d_head_identity_recorded_and_matches=True,
                                            e_audit_sample_all_match=True),
                       audit_sampled=k in audit, audit_attempt_id=audit[k]['attempt_id'] if k in audit else None,
                       provenance=PROVENANCE, historical_availability='unknown (frozen 240-min fixed-delay rule governs)',
                       disposition='admitted', original_files_moved=False)
            f.write(json.dumps(rec, sort_keys=True) + '\n')
        f.flush(); os.fsync(f.fileno())
    print('admission rows', len(rows), 'sha256', sha_file(out))


# ----------------------------------------------------------------------- missing messages
def stamp(v):
    t = dt.datetime.fromisoformat(v.replace('Z', '+00:00'))
    return t.replace(tzinfo=dt.UTC) if t.tzinfo is None else t.astimezone(dt.UTC)


def read_csv(p):
    with open(p, newline='') as f:
        return list(csv.DictReader(f))


def admitted_index(check_hashes=True):
    """(cycle_dt, hour) -> admission record, from all admitted sources. Also prior missing reasons."""
    adm, prior_missing = {}, {}
    ledger = {r['path']: r for r in read_csv(DATA_ROOT / 'manifests/manifest.csv')}
    for r in read_csv(DATA_ROOT / 'plans/gfs_final_messages.csv'):
        k = (stamp(r['cycle_utc']), int(r['forecast_hour']))
        if r['source'] == 'AWS' and r['status'] == 'verified':
            adm[k] = dict(via='AUR-040_verified_receipt', path=str(DATA_ROOT / r['manifest_path']),
                          sha256=ledger[r['manifest_path']]['sha256'])
        elif r['source'] == 'AWS':
            prior_missing[k] = 'AUR-040: ' + r['reason']
    for x in map(json.loads, (AUR / 'message_manifest.jsonl').read_text().splitlines()):
        k = (stamp(x['cycle_utc']), x['hour'])
        if x['status'] == 'verified':
            adm.setdefault(k, dict(via='AUR-047b_checkpoint_journaled_receipt', path=str(AUR / x['path']), sha256=x['sha256']))
        elif x['status'] == 'missing':
            prior_missing.setdefault(k, 'AUR-047b checkpoint: ' + x['reason'])
    ap = HERE / 'admission_manifest.jsonl'
    if ap.exists():
        for x in map(json.loads, ap.read_text().splitlines()):
            adm.setdefault((stamp(x['cycle_utc']), x['hour']),
                           dict(via='B1_admission_audit_match', path=x['local_path'], sha256=x['payload_sha256']))
    dm = HERE / 'data/manifest.jsonl'
    if dm.exists():
        for x in map(json.loads, dm.read_text().splitlines()):
            if x['disposition'] == 'admitted_new_fetch':
                adm.setdefault((stamp(x['cycle_utc']), x['hour']),
                               dict(via='B1_new_fetch_journaled', path=str(HERE / x['path']), sha256=x['sha256']))
    return adm, prior_missing


def planned():
    plan = read_csv(AUR / 'plan.csv')
    msgs = set()
    for r in plan:
        for h in json.loads(r['hours']):
            msgs.add((stamp(r['cycle_utc']), h))
    return plan, msgs


def validate_message(path, c, h, nbytes):
    sys.path.insert(0, str(DATA_ROOT))
    from finish_acquisition import validate_grib
    import eccodes as e
    validate_grib(Path(path), c, h, nbytes)
    g = e.codes_new_from_message(Path(path).read_bytes())
    try:
        want = dict(Ni=1440, Nj=721, gridType='regular_ll', endStep=h, numberOfDataPoints=1038240, centre='kwbc')
        for k, v in want.items():
            got = e.codes_get(g, k)
            if got != v:
                raise Halt(f'{k}={got} != {v}')
        for k in ('iDirectionIncrementInDegrees', 'jDirectionIncrementInDegrees'):
            if abs(e.codes_get(g, k) - 0.25) > 1e-9:
                raise Halt(f'{k} not 0.25')
        vals = e.codes_get_values(g)
        if len(vals) != 1038240:
            raise Halt('decoded value count')
        return dict(shortName=e.codes_get(g, 'shortName'), typeOfLevel=e.codes_get(g, 'typeOfLevel'),
                    dataDate=e.codes_get(g, 'dataDate'), dataTime=e.codes_get(g, 'dataTime'), endStep=h,
                    validityDate=e.codes_get(g, 'validityDate'), validityTime=e.codes_get(g, 'validityTime'),
                    Ni=1440, Nj=721, grid_deg=0.25, decoded_values=len(vals))
    finally:
        e.codes_release(g)


def fetch_message(ex, c, h, tag):
    sys.path.insert(0, str(DATA_ROOT))
    from finish_acquisition import expected_key, offsets
    key = expected_key(c, h)
    base = f'msg:{c:%Y%m%d%H}:f{h:03}'
    rel = Path('data') / f'{c:%Y%m%d%H}' / f'f{h:03}'
    rec = dict(cycle_utc=c.isoformat(), hour=h, key=key, role=tag)
    final = ex.j.item(base + ':result')
    if final and final['state'] == FINAL:
        return final['result']

    def done(disp, **more):
        rec.update(disposition=disp, **more)
        ex.j.set_item(base + ':result', 'message', disp, rec)
        return rec
    di, ri = ex.head(base + ':idx_head', key + '.idx')
    dg, rg = ex.head(base + ':grib_head', key)
    rec.update(idx_head=dict(disposition=di, **{k: ri.get(k) for k in ('etag', 'content_length', 'last_modified', 'version_id', 'attempt_id')}),
               grib_head=dict(disposition=dg, **{k: rg.get(k) for k in ('etag', 'content_length', 'last_modified', 'version_id', 'attempt_id')}))
    if 'access_denied_403' in (di, dg):
        return done('access_denied_403', reason=f'HEAD idx={di} grib={dg}; no credentials used')
    for d in (di, dg):
        if d.startswith('transport_failure') or d.startswith('http_5') or d == 'access_denied_403' or d.startswith('redirect'):
            return done('transport_failure', reason=f'HEAD idx={di} grib={dg}')
    if di == 'not_found_404':
        return done('missing_index', reason=f'.idx HEAD 404 (GRIB HEAD {dg})')
    if dg == 'not_found_404':
        return done('missing_grib_object', reason='GRIB HEAD 404 while .idx present')
    if di != 'head_ok' or dg != 'head_ok':
        return done('transport_failure', reason=f'HEAD idx={di} grib={dg}')
    isize, gsize = int(ri['content_length']), int(rg['content_length'])
    if not 0 < isize <= 500_000:
        return done('missing_index', reason=f'.idx size {isize} outside bound')
    idx_path = OUT / rel.with_suffix('.idx')

    def keep_idx(body, disp, result):
        fsync_write(idx_path, body)
        return disp, dict(path=str(rel.with_suffix('.idx')), sha256=hashlib.sha256(body).hexdigest())
    d, r = ex.get_object(base + ':idx_get', key + '.idx', isize, ri['etag'], sink=keep_idx)
    if d != 'object_ok':
        return done('transport_failure' if 'transport' in d or 'short' in d or d.startswith('http_') else 'missing_index',
                    reason=f'.idx GET {d}')
    if not idx_path.exists() or sha_file(idx_path) != r['sha256']:
        return done('transport_failure', reason='.idx file missing after GET (resume) — not refetched')
    rec.update(index_path=str(rel.with_suffix('.idx')), index_sha256=r['sha256'], index_attempt_id=r['attempt_id'])
    try:
        hits, ran = offsets(idx_path.read_text(), c, h, gsize)
    except Exception as e:  # noqa: BLE001
        return done('missing_field', reason=f'cannot bound TCDC message: {e}')
    if ran is None:
        return done('missing_field', reason='no unique TCDC:entire atmosphere record for this init/lead', tcdc_records=hits)
    a, b = ran
    if b - a + 1 > 5_000_000:
        return done('missing_field', reason=f'implausible range length {b-a+1}')
    gpath = OUT / rel.with_suffix('.grib2')

    def keep_grib(body, disp, result):
        tmp = gpath.with_name(gpath.name + '.unvalidated')
        fsync_write(tmp, body)
        try:
            facts = validate_message(tmp, c, h, len(body))
        except Exception as e:  # noqa: BLE001
            rej = OUT / 'data/rejected' / tmp.name
            rej.parent.mkdir(parents=True, exist_ok=True); os.replace(tmp, rej)
            return 'validation_failed', dict(validation_error=str(e), path=str(rej.relative_to(OUT)))
        os.replace(tmp, gpath)
        return disp, dict(path=str(rel.with_suffix('.grib2')), decoded=facts)
    d, r = ex.range_get(base + ':range', key, a, b, gsize, rg['etag'], sink=keep_grib)
    if d == 'range_ok' and gpath.exists() and sha_file(gpath) == r['sha256']:
        return done('admitted_new_fetch', path=str(rel.with_suffix('.grib2')), sha256=r['sha256'], bytes=b - a + 1,
                    byte_range=f'{a}-{b}', content_range=r['content_range'], range_attempt_id=r['attempt_id'],
                    decoded=r.get('decoded'), provenance='B1 journaled range GET (If-Match archived HEAD ETag) + ecCodes decode')
    if d == 'validation_failed':
        return done('validation_failed', reason=r.get('validation_error'))
    if d == 'range_ok':
        return done('transport_failure', reason='GRIB file absent after journaled GET (resume) — not refetched')
    return done('transport_failure' if ('transport' in d or 'short' in d or d.startswith('http_')) else 'range_rejected',
                reason=f'range GET {d}')


def phase_missing(args):
    sys.path.insert(0, str(DATA_ROOT))
    from acquire_data import members
    j, ex = open_real()
    adm, prior = admitted_index()
    plan, msgs = planned()
    todo = sorted(k for k in msgs if k[0].year >= 2021 and k not in adm)
    print('primary planned AWS-era messages lacking admitted bytes:', len(todo), flush=True)
    out, errors = run_parallel(lambda k: fetch_message(ex, k[0], k[1], 'primary'), todo, ex.stop)
    write_data_manifest(j)
    # Fallback (extend.py rule): older same-source cycle within 24 h supplying every needed hour.
    if not args.no_fallback:
        for back in range(1, 5):
            adm, _ = admitted_index()
            need = set()
            for r in plan:
                v, l = stamp(r['window_utc']), int(r['lead_minutes'])
                c0, hs = stamp(r['cycle_utc']), json.loads(r['hours'])
                if c0.year < 2021 or all((c0, h) in adm for h in hs):
                    continue
                if any(all((c0 - dt.timedelta(hours=6 * bb), h + 6 * bb) in adm for h in hs) for bb in range(1, back)):
                    continue
                c = c0 - dt.timedelta(hours=6 * back); issue = v - dt.timedelta(minutes=l)
                if c.year < 2021 or issue - c > dt.timedelta(hours=24):
                    continue
                need |= {(c, h + 6 * back) for h in hs if (c, h + 6 * back) not in adm}
            need = sorted(need - {k for k in need if (j.item(f'msg:{k[0]:%Y%m%d%H}:f{k[1]:03}:result') or {}).get('state') == FINAL})
            print(f'fallback back={back}: messages to try {len(need)}', flush=True)
            if not need or ex.stop.is_set():
                continue
            o2, e2 = run_parallel(lambda k: fetch_message(ex, k[0], k[1], f'fallback_back{back}'), need, ex.stop)
            errors += e2
            write_data_manifest(j)
    print(json.dumps(dict(errors=errors[:20], n_errors=len(errors), charged=j.charged_final()), default=str))


def write_data_manifest(j):
    rows = [json.loads(r[0]) for r in j.q("SELECT result FROM items WHERE kind='message' ORDER BY item_id")]
    p = HERE / 'data/manifest.jsonl'; p.parent.mkdir(exist_ok=True)
    with open(p, 'w') as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + '\n')
        f.flush(); os.fsync(f.fileno())


# --------------------------------------------------------------------------------- coverage
def phase_coverage(_args):
    adm, prior = admitted_index()
    newres = {}
    dm = HERE / 'data/manifest.jsonl'
    if dm.exists():
        for x in map(json.loads, dm.read_text().splitlines()):
            newres[(stamp(x['cycle_utc']), x['hour'])] = x
    # verify every admitted file that coverage relies on
    plan, msgs = planned()
    used = set(msgs)
    for r in plan:
        c0, hs = stamp(r['cycle_utc']), json.loads(r['hours'])
        for bb in range(1, 5):
            used |= {(c0 - dt.timedelta(hours=6 * bb), h + 6 * bb) for h in hs}
    bad = [k for k in used if k in adm and sha_file(adm[k]['path']) != adm[k]['sha256']]
    if bad:
        raise Halt(f'{len(bad)} admitted files fail SHA-256 re-check')

    def reason(k):
        if k in adm:
            return 'admitted:' + adm[k]['via']
        if k[0].year < 2021:
            return 'missing:pre-AWS (archive starts 2021-01-01; NCAR not fetched, accepted gap)'
        if k in newres:
            x = newres[k]
            return f'missing:{x["disposition"]}'
        if k in prior:
            return 'missing:prior_listing_' + prior[k].split(': ', 1)[1].replace(' ', '_')
        return 'missing:not_attempted'
    msg_rows = []
    for k in sorted(msgs):
        msg_rows.append(dict(cycle_utc=k[0].isoformat(), hour=k[1], year=k[0].year, status=reason(k).split(':')[0], reason=reason(k)))
    with open(HERE / 'coverage_messages.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(msg_rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(msg_rows)
    case_rows = []
    for r in plan:
        v, l, d = stamp(r['window_utc']), int(r['lead_minutes']), int(r['delay_minutes'])
        c0, hs = stamp(r['cycle_utc']), json.loads(r['hours'])
        prim = [(c0, h) for h in hs]
        if all(k in adm for k in prim):
            st, why, fb = 'admitted', 'primary', ''
        else:
            st, fb = 'missing', ''
            why = '; '.join(sorted({reason(k) for k in prim if k not in adm}))
            issue = v - dt.timedelta(minutes=l)
            for bb in range(1, 5):
                c = c0 - dt.timedelta(hours=6 * bb)
                if c.year < 2021 or issue - c > dt.timedelta(hours=24):
                    break
                if all((c, h + 6 * bb) in adm for h in hs):
                    fb = f'fallback_back{bb}:{c.isoformat()}'; break
        case_rows.append(dict(window_utc=r['window_utc'], year=v.year, lead_minutes=l, delay_minutes=d, cycle_utc=r['cycle_utc'],
                              hours=r['hours'], primary_status=st, reason=why, fallback_admitted=fb))
    with open(HERE / 'coverage_cases.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(case_rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(case_rows)
    # aggregate tables
    agg = defaultdict(Counter)
    for c in case_rows:
        a = agg[(c['year'], c['lead_minutes'], c['delay_minutes'])]
        a['cases'] += 1; a[c['primary_status']] += 1
        if c['primary_status'] == 'missing' and c['fallback_admitted']:
            a['fallback'] += 1
    mag = defaultdict(Counter)
    for m in msg_rows:
        mag[m['year']][m['reason']] += 1
    win = defaultdict(lambda: defaultdict(set))
    for c in case_rows:
        win[(c['year'], c['lead_minutes'])][c['window_utc']].add((c['delay_minutes'], c['primary_status']))
    summary = dict(planned_messages=len(msg_rows), message_status=Counter(m['status'] for m in msg_rows),
                   message_reasons=Counter(m['reason'] for m in msg_rows),
                   cases=len(case_rows), case_status=Counter(c['primary_status'] for c in case_rows),
                   cases_missing_but_fallback_admitted=sum(1 for c in case_rows if c['primary_status'] == 'missing' and c['fallback_admitted']),
                   windows=len({c['window_utc'] for c in case_rows}))
    lines = ['## Planned messages by initialization year (deduped by source, cycle, forecast hour)', '',
             '| Year | Planned | Admitted | Missing | Admission routes / missing reasons |', '|---|---:|---:|---:|---|']
    for y in sorted(mag):
        tot = sum(mag[y].values()); ad = sum(n for k, n in mag[y].items() if k.startswith('admitted'))
        lines.append(f'| {y} | {tot} | {ad} | {tot-ad} | ' + '; '.join(f'{k} {n}' for k, n in sorted(mag[y].items())) + ' |')
    lines += ['', '## Window × lead × delay cases by window year (primary planned cycle; fallback shown separately)', '',
              '| Year | Lead min | Delay min | Cases | Admitted | Missing | Missing but older-cycle fallback admitted |', '|---|---:|---:|---:|---:|---:|---:|']
    for (y, l, d), a in sorted(agg.items()):
        lines.append(f'| {y} | {l} | {d} | {a["cases"]} | {a["admitted"]} | {a["missing"]} | {a["fallback"]} |')
    lines += ['', '## Windows by year and lead (window counted admitted if all three delays admitted)', '',
              '| Year | Lead min | Windows | All delays admitted | Some delay missing |', '|---|---:|---:|---:|---:|']
    for (y, l), ws in sorted(win.items()):
        full = sum(all(s == 'admitted' for _, s in v) for v in ws.values())
        lines.append(f'| {y} | {l} | {len(ws)} | {full} | {len(ws)-full} |')
    miss_reasons = Counter()
    for c in case_rows:
        if c['primary_status'] == 'missing':
            miss_reasons[c['reason']] += 1
    lines += ['', '## Missing cases by reason', '', '| Reason | Cases |', '|---|---:|']
    lines += [f'| {k} | {n} |' for k, n in miss_reasons.most_common()]
    (HERE / 'coverage.md').write_text('\n'.join(lines) + '\n')
    (HERE / 'coverage_summary.json').write_text(json.dumps(summary, indent=1, sort_keys=True, default=str) + '\n')
    print(json.dumps(summary, indent=1, default=str))


def phase_export(_args):
    j = Journal(HERE / 'journal.sqlite', cap=CAP)
    j.export_jsonl(HERE / 'journal_export.jsonl')
    q = j.db.execute
    s = dict(attempts=q('SELECT COUNT(*) FROM attempts').fetchone()[0],
             head_attempts=q("SELECT COUNT(*) FROM attempts WHERE method='HEAD'").fetchone()[0],
             get_attempts=q("SELECT COUNT(*) FROM attempts WHERE method='GET'").fetchone()[0],
             open_reservations=q('SELECT COUNT(*) FROM attempts WHERE end_utc IS NULL').fetchone()[0],
             get_body_bytes_received=q("SELECT COALESCE(SUM(bytes_received),0) FROM attempts WHERE method='GET'").fetchone()[0],
             charged_new_bytes=j.charged_final(), cap=CAP,
             charged_by_phase={p: q("SELECT COALESCE(SUM(charged),0) FROM attempts WHERE counts_budget=1 AND item_id LIKE ?", (p + ':%',)).fetchone()[0]
                               for p in ('audit', 'msg')},
             dispositions=dict(q('SELECT disposition, COUNT(*) FROM attempts GROUP BY disposition').fetchall()),
             first_start=q('SELECT MIN(start_utc) FROM attempts').fetchone()[0], last_end=q('SELECT MAX(end_utc) FROM attempts').fetchone()[0])
    s['remaining'] = CAP - s['charged_new_bytes']
    (HERE / 'journal_summary.json').write_text(json.dumps(s, indent=1, sort_keys=True) + '\n')
    print(json.dumps(s, indent=1, sort_keys=True))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sp = sub.add_parser('run-spec'); sp.add_argument('--spec'); sp.add_argument('--journal'); sp.add_argument('--base')
    sp.add_argument('--cap', type=int); sp.add_argument('--backoff', type=float, default=0.01); sp.add_argument('--allow-test', action='store_true')
    for name in ('dryrun', 'heads', 'audit', 'admit', 'coverage', 'export'):
        sub.add_parser(name)
    m = sub.add_parser('missing'); m.add_argument('--no-fallback', action='store_true')
    a = ap.parse_args()
    {'run-spec': run_spec, 'dryrun': phase_dryrun, 'heads': phase_heads, 'audit': phase_audit, 'admit': phase_admit,
     'missing': phase_missing, 'coverage': phase_coverage, 'export': phase_export}[a.cmd](a)


if __name__ == '__main__':
    main()
