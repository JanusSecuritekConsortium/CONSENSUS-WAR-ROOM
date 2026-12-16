"""Regression coverage for remaining unit, ticket-publication and HTTP deadline failures. Synthetic data only."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,threading,time
import httpx,pytest
from core.models import Vote,VoteValue,TribunalResult,FinalVerdict
from core.voting.decision_points import decision_points
from integrations.mcp import tribunal_job as job
from core.llm import online

def points(first,second):
    keys=('RATIONALIS','AETERNUM','BELLATOR');texts=(first,second,first)
    votes={key:Vote(node_key=key,role=key,vote=VoteValue.APPROVE,confidence=.9,reasoning='synthetic',conditions=[text]) for key,text in zip(keys,texts)}
    result=type('SyntheticResult',(),{'verdict':FinalVerdict.APPROVE,'votes':votes})()
    return decision_points(result)

@pytest.mark.parametrize('first,second',[
    ('Keep chamber temperature at 20 degrees Celsius','Keep chamber temperature at 20 degrees Fahrenheit'),
    ('Limit package weight to 5 kilograms','Limit package weight to 5 pounds'),
])
def test_original_unit_counterexamples_are_fixed(first,second):
    found=points(first,second)
    assert not found['settled'] and found['decide']

@pytest.mark.parametrize('first,second',[
    ('Limit van speed to 50 km/h','Limit van speed to 50 km/s'),
    ('Keep tank flow at 5 litres/minute','Keep tank flow at 5 litres/hour'),
    ('Keep chamber pressure below 2 bar','Keep chamber pressure below 2 psi'),
    ('Hold battery current at 5 amps','Hold battery current at 5 milliamps'),
])
def test_additional_conflicting_units_are_not_settled(first,second):
    found=points(first,second)
    assert not found['settled'], 'Different physical quantities were called settled'

def outcome(query):
    vote=Vote(node_key='BELLATOR',role='security',vote=VoteValue.DENY,confidence=.8,reasoning='Synthetic check')
    return TribunalResult(query=query,verdict=FinalVerdict.DENY,confidence=.8,reason='Synthetic check',votes={'BELLATOR':vote},vote_distribution={'DENY':1},quorum_met=True,review_triggers=[],session_id='synthetic',theme='military')

def ticket_at(folder):
    return job.start('Should spare cables be labelled?',jobs_dir=folder,launch=lambda ticket:None,check_memory=lambda:None,free_local_ai=lambda:[])['ticket']

def fail_ticket_marker(monkeypatch,held):
    original=job._write
    def write(path,record):
        if held[0] and record.get('saving_verdict'):raise PermissionError('synthetic ticket writer held')
        return original(path,record)
    monkeypatch.setattr(job,'_write',write)

def test_original_late_cancel_is_refused_when_the_marker_exists(tmp_path,monkeypatch):
    ticket=ticket_at(tmp_path);held=[True];fail_ticket_marker(monkeypatch,held)
    def deliberate(query,ask_owner=None,on_event=None):
        on_event({'type':'verdict_saving','phase':'verdict','verdict':'DENY'});held[0]=False
        assert job._saving_marker(tmp_path/(ticket+'.json')).exists()
        with pytest.raises(ValueError,match='Too late'):job.cancel(ticket,jobs_dir=tmp_path)
        return outcome(query)
    result=job.run(ticket,jobs_dir=tmp_path,deliberate=deliberate)
    assert result['status']=='finished'

def test_final_ticket_write_gap_does_not_accept_a_late_cancel(tmp_path,monkeypatch):
    ticket=ticket_at(tmp_path);held=[True];fail_ticket_marker(monkeypatch,held);original_save=job._save;observed={}
    def save(path,record):
        if record.get('status')=='finished':
            observed['marker_exists']=job._saving_marker(path).exists()
            observed['disk_saving_flag']=json.loads(path.read_text(encoding='utf-8')).get('saving_verdict',False)
            try:observed['cancel_reply']=job.cancel(ticket,jobs_dir=tmp_path)
            except ValueError as error:observed['cancel_refused']=str(error)
        original_save(path,record)
    monkeypatch.setattr(job,'_save',save)
    def deliberate(query,ask_owner=None,on_event=None):
        on_event({'type':'verdict_saving','phase':'verdict','verdict':'DENY'});held[0]=False
        observed['synthetic_verdict_save_reached']=True
        return outcome(query)
    result=job.run(ticket,jobs_dir=tmp_path,deliberate=deliberate)
    assert 'cancel_reply' not in observed, 'Cancel promised no verdict after the save had already been reached'

def test_locked_auxiliary_marker_cannot_lose_a_finished_ticket(tmp_path,monkeypatch):
    ticket=ticket_at(tmp_path);marker=job._saving_marker(tmp_path/(ticket+'.json'));original=Path.unlink
    def unlink(path,*args,**kwargs):
        if path==marker:raise PermissionError('synthetic .saving marker held open')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'unlink',unlink);observed={}
    def deliberate(query,ask_owner=None,on_event=None):
        on_event({'type':'verdict_saving','phase':'verdict','verdict':'DENY'});observed['synthetic_verdict_save_reached']=True
        return outcome(query)
    try:observed['returned_status']=job.run(ticket,jobs_dir=tmp_path,deliberate=deliberate)['status']
    except OSError as error:observed['raised']=type(error).__name__
    disk=json.loads((tmp_path/(ticket+'.json')).read_text(encoding='utf-8'))
    assert observed.get('returned_status')=='finished', 'Marker cleanup prevented the final ticket from being saved'

PAYLOAD=json.dumps({'choices':[{'message':{'content':'READY'},'finish_reason':'stop'}]}).encode()
class SlowHeaders(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']));self.close_connection=True
        try:
            self.connection.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nX-Slow: ')
            for _ in range(24):self.connection.sendall(b'x');time.sleep(.05)
            self.connection.sendall(b'\r\nContent-Length: '+str(len(PAYLOAD)).encode()+b'\r\nConnection: close\r\n\r\n'+PAYLOAD)
        except (BrokenPipeError,ConnectionResetError,OSError):pass

@pytest.fixture()
def slow_header_server():
    server=ThreadingHTTPServer(('127.0.0.1',0),SlowHeaders);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:yield 'http://127.0.0.1:'+str(server.server_port)
    finally:server.shutdown();server.server_close()

@pytest.mark.parametrize('controlled',[False,True])
def test_slow_headers_obey_the_whole_timeout(slow_header_server,controlled):
    sender=online._CancellablePost() if controlled else online._post
    started=time.monotonic();error=None
    try:sender(slow_header_server,{}, {'synthetic':True},.25)
    except httpx.TimeoutException as caught:error=type(caught).__name__
    elapsed=time.monotonic()-started
    assert error is not None, 'A response that exceeds the budget must time out'
    assert elapsed<.8, 'The sender waited for headers far beyond the total deadline'


@pytest.mark.parametrize('first,second', [
    ('Keep flow at 5 litres per minute', 'Keep flow at 5 litres per hour'),
    ('Keep flow at 5 l / min', 'Keep flow at 5 l / h'),
    ('Keep flux at 5 m²', 'Keep flux at 5 m³'),
    ('Keep flux at 5 m^2', 'Keep flux at 5 m^3'),
    ('Limit decline to 5% per minute', 'Limit decline to 5% per hour'),
    ('Limit decline to 5%/minute', 'Limit decline to 5%/hour'),
    ('Keep fuel at 5 fluid ounces', 'Keep fuel at 5 fluid gallons'),
    ('Hold chamber at 20 degrees Rankine', 'Hold chamber at 20 degrees Celsius'),
    ('Hold current at -5 amps', 'Hold current at 5 amps'),
])
def test_further_unit_conflicts_are_never_settled(first, second):
    found = points(first, second)
    assert not found['settled'] and found['decide']


@pytest.mark.parametrize('first,second', [
    ('Keep flow at 5 litres/minute', 'Keep flow at 5 liters per min'),
    ('Limit speed to 5 km/h', 'Limit speed to 5 km / hour'),
    ('Keep package at 1 kg', 'Keep package at 1000 g'),
    ('Retry upload 3 times', 'Retry upload 3 retries'),
    ('Keep pressure at 5 psi', 'Keep pressure at 5 psi'),
])
def test_known_equivalents_and_identical_unknown_units_still_agree(first, second):
    found = points(first, second)
    assert found['settled'] and not found['decide']


def test_failed_final_ticket_publication_retains_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "FINAL_SAVE_WAITS", ())
    ticket = ticket_at(tmp_path)
    original = job._save
    def save(path, record):
        if record.get('status') == 'finished':
            raise PermissionError('synthetic final ticket held')
        original(path, record)
    monkeypatch.setattr(job, '_save', save)
    def deliberate(query, ask_owner=None, on_event=None):
        on_event({'type': 'verdict_saving'})
        return outcome(query)
    with pytest.raises(PermissionError):
        job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert job._saving_marker(tmp_path / (ticket + '.json')).exists()
    with pytest.raises(ValueError, match='Too late'):
        job.cancel(ticket, jobs_dir=tmp_path)


def test_missing_both_save_marks_never_promises_no_verdict(tmp_path, monkeypatch):
    ticket = ticket_at(tmp_path)
    held = [True]
    fail_ticket_marker(monkeypatch, held)
    monkeypatch.setattr(job, '_saving_marker', lambda path: tmp_path / 'missing' / (ticket + '.saving'))
    def deliberate(query, ask_owner=None, on_event=None):
        on_event({'type': 'verdict_saving'})
        held[0] = False
        reply = job.cancel(ticket, jobs_dir=tmp_path)
        assert reply['status'] == 'cancelling'
        assert 'Nothing is saved' not in reply['detail']
        current = job.status(ticket, jobs_dir=tmp_path)
        assert 'Nothing is saved' not in current['detail']
        return outcome(query)
    result = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert result['status'] == 'finished'
    assert result['detail'] == job.LATE_CANCEL_DETAIL


def test_failed_alive_marker_cleanup_keeps_finished_ticket(tmp_path, monkeypatch):
    ticket = ticket_at(tmp_path)
    original = Path.unlink
    def unlink(path, *args, **kwargs):
        if path.suffix == '.alive':
            raise PermissionError('synthetic heartbeat marker held')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'unlink', unlink)
    result = job.run(ticket, jobs_dir=tmp_path, deliberate=lambda query, ask_owner=None: outcome(query))
    assert result['status'] == 'finished'
    assert json.loads((tmp_path / (ticket + '.json')).read_text())['status'] == 'finished'


def test_synchronous_http_deadline_inside_async_host(slow_header_server):
    import asyncio
    async def host():
        started = time.monotonic()
        with pytest.raises(httpx.TimeoutException):
            online._post(slow_header_server, {}, {'synthetic': True}, .25)
        assert time.monotonic() - started < .8
    asyncio.run(host())


def test_slow_client_preparation_is_bounded_and_never_sends_after_timeout(monkeypatch):
    real_client = httpx.AsyncClient
    prepared = threading.Event()
    sent = []
    async def transport(request):
        sent.append(request)
        return httpx.Response(200, json={"ok": True})
    def slow_client(**kwargs):
        time.sleep(.5)
        client = real_client(transport=httpx.MockTransport(transport))
        prepared.set()
        return client
    monkeypatch.setattr(httpx, 'AsyncClient', slow_client)
    started = time.monotonic()
    with pytest.raises(httpx.TimeoutException):
        online._post('http://example.invalid', {}, {}, .05)
    assert time.monotonic() - started < .35
    assert prepared.wait(3)
    assert sent == []


def test_currency_rates_keep_their_denominator():
    found = points('Spend $100 per month', 'Spend $100 per year')
    assert not found['settled'] and found['decide']
    found = points('Spend $5/hour', 'Spend 5 USD per hour')
    assert found['settled'] and not found['decide']


def test_all_report_record_defaults_use_the_test_directory():
    import os
    from core import manual_visual_review as visual
    from core.simulation import store
    from core.paths import RECORDS_REPORTS_DIR
    test_dir = Path(os.environ['CONSENSUS_TEST_DECISION_DIR']).resolve()
    assert test_dir in RECORDS_REPORTS_DIR.resolve().parents
    assert store.SIMULATION_HISTORY_PATH.parent == RECORDS_REPORTS_DIR
    assert visual.REPORTS_DIR == RECORDS_REPORTS_DIR
    assert visual.manual_visual_review_path().parent == RECORDS_REPORTS_DIR


def test_default_simulation_history_write_and_dossier_lookup_are_isolated():
    from core.simulation import store
    from core.paths import RECORDS_REPORTS_DIR
    scenario = store.create_stored_scenario(title='Synthetic isolation check', description='Fixture',
                                          scenario_type='cyber_incident')
    assert store.get_scenario(scenario.scenario_id)['title'] == 'Synthetic isolation check'
    assert store.SIMULATION_HISTORY_PATH.is_file()
    dossier = RECORDS_REPORTS_DIR / 'simulation_dossiers' / 'isolation_simulation_dossier.json'
    dossier.parent.mkdir(parents=True, exist_ok=True)
    dossier.write_text('{}', encoding='utf-8')
    assert store.get_simulation_status()['latest_simulation_dossier'] == str(dossier)


def test_default_visual_registry_write_is_isolated():
    from core import manual_visual_review as visual
    target = visual.manual_visual_review_path()
    registry = visual.load_manual_visual_review_registry()
    assert target.is_file()
    assert json.loads(target.read_text(encoding='utf-8'))['version'] == registry['version']
