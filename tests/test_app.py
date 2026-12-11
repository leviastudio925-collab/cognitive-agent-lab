from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)

def test_serves_ui():
    r=client.get('/')
    assert r.status_code==200
    assert 'COGNITIVE' in r.text

def test_agents():
    r=client.post('/api/agents',json={'name':'B','background':'Authorized example'})
    assert r.status_code==200
    ident=r.json()['id']
    assert any(x['id']==ident for x in client.get('/api/agents').json()['agents'])
    assert client.delete(f'/api/agents/{ident}').status_code==200

def test_invalid_mode():
    r=client.post('/api/chat',json={'text':'hello','model':'qwen3:4b','mode':'invalid'})
    assert r.status_code==400

def test_invalid_image():
    r=client.post('/api/chat',json={'text':'hello','model':'qwen3:4b','mode':'vision','image':'dGVzdA=='})
    assert r.status_code==400

def test_download_restricts_nonqwen():
    r=client.post('/api/models/pull',json={'model':'other:large'})
    assert r.status_code==400
