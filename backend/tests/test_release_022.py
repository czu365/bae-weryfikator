"""Regression tests for 0.2.2, using only synthetic data."""
import time
from types import SimpleNamespace
from app import api, security, worker
from app.db import session, Job, Search, now
from app.security import seal
from app.adapter import interpret
from test_contract_adapter import response

def test_address_mismatch_and_missing_current_fields(sample):
    p={**sample,'pesel':'','ulica':'Przykładowa','nr_budynku':'1','kod_pocztowy':'00-000','miejscowosc':'Testowo'}
    r=response(p);identity=r['baeSearchResponses'][0]['baeSearchData'][0]
    identity.pop('officialIds')
    assert interpret(r,p)['status']=='ambiguous'
    identity['address']=[{'addressType':['correspondence'],'countryCode':'PL','city':'Inne Miasto','street':'Inna','postalCode':'11-111','buildingNumber':'99'}]
    assert interpret(r,p)['status']=='ambiguous'
    identity['address'][0].update(city='Testowo',street='Przykładowa',postalCode='00-000',buildingNumber='1')
    assert interpret(r,p)['status']=='found'
    identity['address'][0].pop('buildingNumber')
    assert interpret(r,p)['status']=='ambiguous'

def test_retention_waits_for_active_lease(users):
    with session() as db:
        j=Job(owner_id=users[0].id,label=seal('synthetic'),state='paused',created=now()-31*86400)
        db.add(j);db.flush()
        s=Search(job_id=j.id,fingerprint='synthetic',payload=seal({}),state='running',lease_until=now()+120,lease_token='test')
        db.add(s);db.flush();jid=j.id;sid=s.id
    worker.cleanup()
    with session() as db:
        assert db.get(Job,jid) is not None
        db.get(Search,sid).lease_until=now()-1
    worker.cleanup()
    with session() as db:assert db.get(Job,jid) is None

def test_proxy_ip_only_from_trusted_proxy(monkeypatch):
    monkeypatch.setenv('BAE_TRUSTED_PROXY_HOST','web')
    monkeypatch.setattr(security.socket,'getaddrinfo',lambda *_:[(0,0,0,'',('172.19.0.4',0))])
    def request(peer,header):return SimpleNamespace(client=SimpleNamespace(host=peer),headers={'x-forwarded-for':header})
    assert security.client_ip(request('172.19.0.4','192.0.2.10'))=='192.0.2.10'
    assert security.client_ip(request('172.19.0.5','192.0.2.10'))=='172.19.0.5'
    assert security.client_ip(request('172.19.0.4','192.0.2.10, 192.0.2.11'))=='172.19.0.4'

def test_activation_admin_only_and_rotation(client,users):
    path='/api/admin/users/'+users[0].id+'/activation'
    assert client.post(path).status_code==403
    api.app.dependency_overrides[security.current_user]=lambda:users[2]
    old=client.post(path).json()['activation_code']
    new=client.post(path).json()['activation_code']
    assert old!=new and not security.activation_valid(users[0].id,old)
    assert security.activation_valid(users[0].id,new)
    assert security.cache.ttl('activation:'+users[0].id)<=900
