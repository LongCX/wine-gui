"""packaging/wine-gui-setup, with a server of our own in the place of dl.winehq.org and stand-ins for apt."""
import http.server
import subprocess
import threading

import pytest

from winegui import paths, system

SCRIPT = (paths.ROOT / "packaging/wine-gui-setup").read_text().split('\ncase "${1:-}" in')[0]
# The lists of packages have what is asked for from the start; the tests that need it otherwise replace this
APT = """
apt-get() { echo "apt-get $*"; }
apt-cache() { echo "  Candidate: 11.0"; }
dpkg() { echo i386; }
gpg() { echo "fpr:::::::::$KEY_FINGERPRINT:"; }
"""


@pytest.fixture
def server():
    """Answers what is in `answers`: (end of the address, [status codes, one after the other; the last one stays]). 0 hangs up."""
    answers = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            codes = next((codes for end, codes in answers.items() if self.path.endswith(end)), [404])
            code = codes.pop(0) if len(codes) > 1 else codes[0]
            if code:
                self.send_response(code)
                self.end_headers()
                self.wfile.write(b"x")

        def log_message(self, *_):
            pass
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    httpd.answers = answers
    yield httpd
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def run(tmp_path, server):
    """Runs one of the script's functions. Returns its exit code and what it printed; run.apt is where the sources go.
    With a patience of 1 there may be no second try at all, because bash counts whole seconds."""
    def run(function="install_wine", apt=APT, port=server.server_address[1], patience=1):
        settings = f"WINEHQ=http://127.0.0.1:{port}/wine-builds APT={run.apt} PATIENCE={patience} PAUSE=0.1"
        result = subprocess.run(["bash", "-c", "\n".join((SCRIPT, APT, apt, settings, function))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        return result.returncode, result.stdout
    run.apt = tmp_path / "apt"
    for folder in ("sources.list.d", "preferences.d"):
        (run.apt / folder).mkdir(parents=True)
    return run


def test_the_usual_way(run, server):
    server.answers.update({"/Release": [200], "/winehq.key": [200]})
    code, said = run()
    assert code == 0 and "install --install-recommends winehq-stable" in said.replace("-y ", "")
    assert [f.name for f in (run.apt / "keyrings").iterdir()] == ["winehq-archive.asc"] and list((run.apt / "sources.list.d").iterdir())


def test_no_net_does_not_mean_that_winehq_has_nothing(run):
    """It did once, and the user got the old Wine of the distribution without a word."""
    code, said = run(port=9, patience=3)
    assert code == system.UNREACHABLE and "apt-get" not in said
    assert "step:Cannot reach 127.0.0.1" in said and "Connection refused" in said and "Traceback" not in said


def test_only_a_clear_no_leads_to_the_wine_of_the_distribution(run, server):
    server.answers["/Release"] = [503, 404]
    code, said = run(patience=10)
    assert code == 0 and "WineHQ has nothing" in said and "install -y wine\n" in said


def test_a_firewall_may_let_us_through_later(run, server):
    server.answers.update({"/Release": [0, 503, 200], "/winehq.key": [0, 0, 200]})
    code, said = run(patience=10)
    assert code == 0 and "winehq-stable" in said and "step:Cannot reach" in said


def test_nothing_is_left_behind_without_the_key(run, server):
    server.answers.update({"/Release": [200], "/winehq.key": [0]})
    code, said = run()
    assert code == system.UNREACHABLE and "apt-get" not in said and "Traceback" not in said
    assert not (run.apt / "keyrings").exists() and not list((run.apt / "sources.list.d").iterdir()) and not list((run.apt / "preferences.d").iterdir())


FAILED = "W: Some index files failed to download. They have been ignored, or old ones used instead."


def test_lists_are_fetched_until_the_package_is_known(run, tmp_path):
    state = tmp_path / "tries"
    apt = f"""
    apt-get() {{ echo "apt-get $*"; echo x >> {state}; echo "{FAILED}"; }}
    apt-cache() {{ [ $(wc -l < {state}) -lt 3 ] && echo "  Candidate: (none)" || echo "  Candidate: 11.0"; }}"""
    code, said = run("update winehq-stable dl.winehq.org", apt, patience=10)
    assert code == 0 and said.count("apt-get update") == 3 and "step:Cannot reach dl.winehq.org" in said
    apt = f'apt-get() {{ echo "{FAILED}"; }}\napt-cache() {{ echo "  Candidate: (none)"; }}'
    code, said = run("update winehq-stable dl.winehq.org", apt)
    assert code == system.UNREACHABLE


@pytest.mark.parametrize("said, code", [(FAILED, 0), ("E: The repository of someone else does not have a Release file.", 100)])
def test_sources_of_others_are_no_reason_to_wait_or_stop(run, said, code):
    assert run("update fonts-noto-cjk", f'apt-get() {{ echo "{said}"; return {code}; }}') == (0, f"step:Updating the package lists\n{said}\n")


def test_waiting_does_not_mend_everything(run):
    code, said = run("update winehq-stable", 'apt-get() { echo "E: Conflicting values set for option Signed-By"; return 100; }\napt-cache() { :; }', patience=20)
    assert code == 100 and said.count("Conflicting") == 1
    code, said = run("update wine", 'apt-get() { echo "Reading package lists..."; }\napt-cache() { :; }', patience=20)        # no such package
    assert code == 0 and said.count("Reading") == 1
