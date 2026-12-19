"""Mock-server tests for b1exec.py. Localhost only (127.0.0.1); no external network."""
import hashlib, json, os, signal, socket, sqlite3, struct, subprocess, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import b1exec as B  # noqa: E402

TOTAL = 200_000
OBJ = bytes((i * 7 + 13) % 251 for i in range(TOTAL))
ETAG = '"0123456789abcdef0123456789abcdef"'
LM = 'Thu, 04 Nov 2021 15:39:36 GMT'


AUR = HERE.parent
GKEY = 'gfs.20211104/12/atmos/gfs.t12z.pgrb2.0p25.f010'
GIDX = (AUR / 'evidence/2021110412/f010.idx').read_bytes()
GRIB = (AUR / 'evidence/2021110412/f010.grib2').read_bytes()
GA, GSIZE = 450623579, 547178980
NOFIELD_IDX = b'1:0:d=2021110412:PRMSL:mean sea level:11 hour fcst:\n2:100:d=2021110412:TMP:2 m above ground:11 hour fcst:\n'


def gfs_route(path):
    """(status, headers, body-or-callable) for the GFS mock objects."""
    k = path.lstrip('/')
    if k == GKEY + '.idx':
        return GIDX, '"idxetag"'
    if k == GKEY:
        return None, '"gribetag"'
    if k == GKEY.replace('f010', 'f011') + '.idx':
        return 404, None
    if k == GKEY.replace('f010', 'f012') + '.idx':
        return NOFIELD_IDX, '"nofield"'
    if k == GKEY.replace('f010', 'f012'):
        return None, '"gribetag12"'
    return 404, None


class State:
    lock = threading.Lock()
    hits = {}
    inflight = 0
    max_inflight = 0
    reset_done = set()


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def _count(self):
        with State.lock:
            State.hits[(self.command, self.path)] = State.hits.get((self.command, self.path), 0) + 1
            State.inflight += 1
            State.max_inflight = max(State.max_inflight, State.inflight)

    def _done(self):
        with State.lock:
            State.inflight -= 1

    def do_HEAD(self):
        self._count()
        try:
            if self.path.startswith('/gfs.'):
                body, et = gfs_route(self.path)
                if body == 404:
                    self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
                self.send_response(200); self.send_header('ETag', et); self.send_header('Last-Modified', LM)
                self.send_header('Content-Length', str(len(body) if body else GSIZE)); self.end_headers(); return
            if self.path.startswith('/missing/'):
                self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
            if self.path.startswith('/slowhead/'):
                time.sleep(0.2)
            self.send_response(200)
            self.send_header('ETag', ETAG); self.send_header('Last-Modified', LM)
            self.send_header('Content-Length', str(TOTAL))
            if self.path.startswith('/versioned/'):
                self.send_header('x-amz-version-id', 'v123')
            self.end_headers()
        finally:
            self._done()

    def do_GET(self):
        self._count()
        try:
            self._get()
        finally:
            self._done()

    def _get(self):
        p = self.path
        if p.startswith('/gfs.'):
            body, et = gfs_route(p)
            if body == 404:
                self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
            if self.headers.get('If-Match') != et:
                self.send_response(412); self.send_header('Content-Length', '0'); self.end_headers(); return
            if body is not None:
                self.send_response(200); self.send_header('ETag', et); self.send_header('Content-Length', str(len(body)))
                self.end_headers(); self.wfile.write(body); return
            a, b = map(int, self.headers['Range'].split('=')[1].split('-'))
            assert a == GA and b == GA + len(GRIB) - 1, (a, b)
            self.send_response(206); self.send_header('ETag', et); self.send_header('Content-Range', f'bytes {a}-{b}/{GSIZE}')
            self.send_header('Content-Length', str(len(GRIB))); self.end_headers(); self.wfile.write(GRIB); return
        rng = self.headers.get('Range', '')
        a, b = map(int, rng.split('=')[1].split('-')) if rng else (0, TOTAL - 1)
        body = OBJ[a:b + 1]
        if self.headers.get('If-Match') not in (None, ETAG):
            self.send_response(412); msg = b'<Error>PreconditionFailed</Error>'
            self.send_header('Content-Length', str(len(msg))); self.end_headers(); self.wfile.write(msg); return
        if p.startswith('/redirect/'):
            self.send_response(302); self.send_header('Location', 'http://127.0.0.1:1/elsewhere')
            self.send_header('Content-Length', '0'); self.end_headers(); return
        if p.startswith('/full200/'):
            self.send_response(200); self.send_header('ETag', ETAG); self.send_header('Content-Length', str(TOTAL))
            self.end_headers()
            try:
                self.wfile.write(OBJ)
            except OSError:
                pass
            return
        cr = f'bytes {a}-{b}/{TOTAL}'
        if p.startswith('/badcr/'):
            cr = f'bytes {a}-{b + 1}/{TOTAL}'
        self.send_response(206); self.send_header('ETag', ETAG); self.send_header('Last-Modified', LM)
        self.send_header('Content-Range', cr)
        declared = len(body) - 100 if p.startswith('/shortdeclared/') else len(body)
        self.send_header('Content-Length', str(declared)); self.end_headers()
        if p.startswith('/short/'):
            self.wfile.write(body[:-100]); self.wfile.flush(); self.close_connection = True; return
        if p.startswith('/shortdeclared/'):
            self.wfile.write(body[:-100]); return
        if p.startswith('/resetonce/'):
            with State.lock:
                first = p not in State.reset_done; State.reset_done.add(p)
            if first:
                self.wfile.write(body[: len(body) // 2]); self.wfile.flush()
                self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
                self.connection.close(); self.close_connection = True
                raise ConnectionAbortedError('mock reset')
        if p.startswith('/slow/'):
            self.wfile.write(body[:10]); self.wfile.flush(); time.sleep(0.6)
            self.wfile.write(body[10:]); return
        self.wfile.write(body)

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError):
            self.close_connection = True


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.srv.server_address[1]}/'

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR'))
        self.jpath = Path(self.tmp.name) / 'j.sqlite'

    def tearDown(self):
        self.tmp.cleanup()

    def ex(self, cap=10_000_000):
        j = B.Journal(self.jpath, cap=cap)
        return j, B.Executor(j, B.Transport(self.base, allow_test=True), backoff=0.01)

    def rows(self, j, item):
        cur = j.db.execute('SELECT * FROM attempts WHERE item_id=? ORDER BY id', (item,))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    # -------------------------------------------------------------------------
    def test_00_journal_durability_pragmas(self):
        j, _ = self.ex()
        self.assertEqual(j.db.execute('PRAGMA synchronous').fetchone()[0], 3)  # EXTRA
        self.assertEqual(j.db.execute('PRAGMA journal_mode').fetchone()[0], 'delete')

    def test_01_success(self):
        j, ex = self.ex()
        a, b = 1000, 50_999
        d, r = ex.range_get('ok1', 'ok/obj', a, b, TOTAL, ETAG, hashlib.sha256(OBJ[a:b + 1]).hexdigest())
        self.assertEqual(d, 'audit_match')
        rows = self.rows(j, 'ok1')
        self.assertEqual(len(rows), 1)
        rq = json.loads(rows[0]['request_headers'])
        self.assertEqual(rq['Range'], f'bytes={a}-{b}')
        self.assertEqual(rq['If-Match'], ETAG)
        self.assertEqual(rq['User-Agent'], B.UA)
        self.assertEqual(rows[0]['status'], 206)
        self.assertEqual(rows[0]['bytes_received'], 50_000)
        self.assertEqual(rows[0]['charged'], 50_000)
        self.assertEqual(rows[0]['sha256'], hashlib.sha256(OBJ[a:b + 1]).hexdigest())
        self.assertEqual(json.loads(rows[0]['response_headers'])['content-range'], f'bytes {a}-{b}/{TOTAL}')
        self.assertTrue(rows[0]['start_utc'] <= rows[0]['end_utc'])
        # mismatching expected hash is reported as audit_mismatch, not admitted
        d2, _ = ex.range_get('ok2', 'ok/obj2', a, b, TOTAL, ETAG, '0' * 64)
        self.assertEqual(d2, 'audit_mismatch')

    def test_02_wrong_content_range(self):
        j, ex = self.ex()
        d, r = ex.range_get('cr', 'badcr/obj', 0, 9_999, TOTAL, ETAG)
        self.assertEqual(d, 'rejected_content_range_mismatch')
        rows = self.rows(j, 'cr')
        self.assertEqual(len(rows), 1)                      # protocol violation: not retried
        self.assertEqual(rows[0]['charged'], rows[0]['bytes_received'])
        self.assertGreater(rows[0]['charged'], 0)           # rejected bytes are charged

    def test_03_whole_object_200_rejected_and_charged(self):
        j, ex = self.ex()
        d, r = ex.range_get('w200', 'full200/obj', 0, 9_999, TOTAL, ETAG)
        self.assertEqual(d, 'rejected_whole_object_200')
        row = self.rows(j, 'w200')[0]
        self.assertEqual(row['status'], 200)
        self.assertEqual(row['bytes_received'], 10_001)     # read stopped at limit+1
        self.assertEqual(row['charged'], row['reserved'])   # aborted read => full reservation charged
        self.assertEqual(len(self.rows(j, 'w200')), 1)

    def test_04_short_body_retried_then_failed(self):
        j, ex = self.ex()
        d, r = ex.range_get('short', 'short/obj', 0, 9_999, TOTAL, ETAG)
        self.assertEqual(d, 'transport_failure_retries_exhausted')
        rows = self.rows(j, 'short')
        self.assertEqual(len(rows), 1 + B.MAX_RETRIES)       # at most 3 retries
        for x in rows:
            self.assertEqual(x['disposition'], 'short_or_interrupted_body')
            self.assertEqual(x['bytes_received'], 9_900)
            self.assertEqual(x['charged'], 9_900)           # clean EOF: every received byte charged
        self.assertEqual(State.hits[('GET', '/short/obj')], 4)

    def test_05_short_declared_content_length(self):
        j, ex = self.ex()
        d, _ = ex.range_get('sd', 'shortdeclared/obj', 0, 9_999, TOTAL, ETAG)
        self.assertEqual(d, 'rejected_content_length_mismatch')
        self.assertEqual(self.rows(j, 'sd')[0]['charged'], 9_900)

    def test_06_mid_transfer_reset_then_retry(self):
        j, ex = self.ex()
        a, b = 0, 99_999
        d, r = ex.range_get('rst', 'resetonce/obj', a, b, TOTAL, ETAG, hashlib.sha256(OBJ[a:b + 1]).hexdigest())
        self.assertEqual(d, 'audit_match')
        rows = self.rows(j, 'rst')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['disposition'], 'short_or_interrupted_body')
        self.assertEqual(rows[0]['charged'], rows[0]['reserved'])      # unclean => full reservation
        self.assertLess(rows[0]['bytes_received'], 100_000)
        self.assertEqual(rows[1]['disposition'], 'audit_match')
        self.assertEqual(rows[1]['charged'], 100_000)
        self.assertLessEqual(rows[0]['end_utc'], rows[1]['start_utc'])  # receipt journaled before retry
        self.assertEqual(j.charged_final(), rows[0]['reserved'] + 100_000)

    def test_07_budget_exhaustion(self):
        length = 10_000
        reserve = max(length, B.ERR_BODY_MAX) + 1 + B.SLACK
        j, ex = self.ex(cap=reserve + 5_000)
        d, _ = ex.range_get('b1', 'ok/budget1', 0, length - 1, TOTAL, ETAG)
        self.assertEqual(d, 'range_ok')
        with self.assertRaises(B.BudgetExhausted):
            ex.range_get('b2', 'ok/budget2', 0, length - 1, TOTAL, ETAG)
        self.assertNotIn(('GET', '/ok/budget2'), State.hits)           # refused before the request
        self.assertEqual(self.rows(j, 'b2'), [])
        self.assertLessEqual(j.committed(), j.cap)
        # run_parallel stops launching once the budget is exhausted
        stop = ex.stop
        out, errs = B.run_parallel(lambda i: ex.range_get(f'p{i}', f'ok/pb{i}', 0, length - 1, TOTAL, ETAG), list(range(6)), stop)
        self.assertTrue(stop.is_set())
        self.assertTrue(any(e[0] == 'budget_exhausted' for e in errs))
        self.assertLessEqual(j.committed(), j.cap)

    def test_08_head_metadata_uncharged(self):
        j, ex = self.ex()
        d, r = ex.head('h1', 'ok/obj')
        self.assertEqual(d, 'head_ok')
        self.assertEqual((r['etag'], r['content_length'], r['last_modified'], r['version_id']), (ETAG, str(TOTAL), LM, 'ABSENT'))
        d, r = ex.head('h2', 'versioned/obj')
        self.assertEqual(r['version_id'], 'v123')
        d, r = ex.head('h3', 'missing/obj')
        self.assertEqual(d, 'not_found_404')
        self.assertEqual(j.charged_final(), 0)
        self.assertEqual(len(self.rows(j, 'h1')), 1)                   # HEADs are logged

    def test_09_no_redirect_and_412(self):
        j, ex = self.ex()
        d, _ = ex.range_get('rd', 'redirect/obj', 0, 999, TOTAL, ETAG)
        self.assertEqual(d, 'redirect_302_not_followed')
        self.assertEqual(len(self.rows(j, 'rd')), 1)
        d, _ = ex.range_get('pm', 'ok/obj', 0, 999, TOTAL, '"ffffffffffffffffffffffffffffffff"')
        self.assertEqual(d, 'precondition_failed_412_etag_changed')
        self.assertGreater(self.rows(j, 'pm')[0]['charged'], 0)

    def test_10_parallelism_limit(self):
        j, ex = self.ex(cap=100_000_000)
        State.max_inflight = 0
        out, errs = B.run_parallel(lambda i: ex.range_get(f'par{i}', f'slow/par{i}', 0, 999, TOTAL, ETAG), list(range(10)), ex.stop)
        self.assertEqual(errs, [])
        self.assertEqual(len(out), 10)
        self.assertLessEqual(State.max_inflight, 4)
        self.assertGreaterEqual(State.max_inflight, 2)

    def test_11_base_url_allowlist(self):
        with self.assertRaises(B.Halt):
            B.Transport('http://example.com/', allow_test=True)
        with self.assertRaises(B.Halt):
            B.Transport(self.base)                                       # http only in test mode
        with self.assertRaises(B.Halt):
            B.Transport('https://evil.example/', allow_test=False)
        t = B.Transport(B.REAL_BASE)
        import ssl
        self.assertEqual(t.ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(t.ctx.check_hostname)

    def test_12_resume_after_kill(self):
        n = 12
        spec = [dict(id=f'k{i}', key=f'slow/kill{i}', a=0, b=4_999, total=TOTAL, etag=ETAG,
                     sha256=hashlib.sha256(OBJ[0:5000]).hexdigest()) for i in range(n)]
        sp = Path(self.tmp.name) / 'spec.json'; sp.write_text(json.dumps(spec))
        cmd = [sys.executable, str(HERE / 'b1exec.py'), 'run-spec', '--spec', str(sp), '--journal', str(self.jpath),
               '--base', self.base, '--cap', '100000000', '--allow-test']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        deadline = time.time() + 30
        while time.time() < deadline:
            time.sleep(0.05)
            if not self.jpath.exists():
                continue
            try:
                db = sqlite3.connect(self.jpath, timeout=5)
                done = db.execute("SELECT COUNT(*) FROM items WHERE state='final'").fetchone()[0]
                inflight = db.execute('SELECT COUNT(*) FROM attempts WHERE end_utc IS NULL').fetchone()[0]
                db.close()
            except sqlite3.OperationalError:
                continue
            if done >= 4 and inflight >= 1:
                break
        p.send_signal(signal.SIGKILL); p.wait()
        db = sqlite3.connect(self.jpath)
        done_before = {r[0] for r in db.execute("SELECT item_id FROM items WHERE state='final'")}
        open_before = db.execute('SELECT id, reserved FROM attempts WHERE end_utc IS NULL').fetchall()
        db.close()
        self.assertGreaterEqual(len(done_before), 4)
        self.assertLess(len(done_before), n)
        self.assertGreaterEqual(len(open_before), 1)
        hits_before = {k: v for k, v in State.hits.items() if k[1].startswith('/slow/kill')}
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        j = B.Journal(self.jpath, cap=100_000_000)
        self.assertEqual(j.db.execute("SELECT COUNT(*) FROM items WHERE state='final' AND disposition='audit_match'").fetchone()[0], n)
        for it in done_before:                                            # completed items not redone
            i = int(it[1:])
            self.assertEqual(State.hits[('GET', f'/slow/kill{i}')], hits_before[('GET', f'/slow/kill{i}')])
            self.assertEqual(len(self.rows(j, it)), 1)
        for aid, reserved in open_before:                                 # interrupted reservations stay charged
            row = j.db.execute('SELECT disposition, charged FROM attempts WHERE id=?', (aid,)).fetchone()
            self.assertEqual(row, ('interrupted_reservation_kept', reserved))
        expected = 5000 * n + sum(rv for _, rv in open_before)
        self.assertEqual(j.charged_final(), expected)
        self.assertEqual(j.db.execute('SELECT COUNT(*) FROM attempts WHERE end_utc IS NULL').fetchone()[0], 0)

    def test_14_message_pipeline_idx_range_decode(self):
        import datetime as dt
        j, ex = self.ex()
        B.OUT = Path(self.tmp.name)
        c = dt.datetime(2021, 11, 4, 12, tzinfo=dt.UTC)
        r = B.fetch_message(ex, c, 10, 'primary')
        self.assertEqual(r['disposition'], 'admitted_new_fetch', r)
        self.assertEqual(r['sha256'], hashlib.sha256(GRIB).hexdigest())
        self.assertEqual(r['decoded']['shortName'], 'tcc')
        self.assertEqual((r['decoded']['Ni'], r['decoded']['Nj']), (1440, 721))
        self.assertTrue((B.OUT / r['path']).is_file())
        self.assertEqual(B.fetch_message(ex, c, 11, 'primary')['disposition'], 'missing_index')
        r12 = B.fetch_message(ex, c, 12, 'primary')
        self.assertEqual(r12['disposition'], 'missing_field')
        # resume: a finished message is not redone
        before = dict(State.hits)
        self.assertEqual(B.fetch_message(ex, c, 10, 'primary')['disposition'], 'admitted_new_fetch')
        self.assertEqual(before, State.hits)
        self.assertEqual(j.charged_final(), len(GIDX) + len(GRIB) + len(NOFIELD_IDX))

    def test_13_cap_mismatch_on_reopen(self):
        B.Journal(self.jpath, cap=1000)
        with self.assertRaises(B.Halt):
            B.Journal(self.jpath, cap=2000)


if __name__ == '__main__':
    unittest.main(verbosity=2)
