from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get('/api/v1/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}

def test_metrics_are_demo_only():
    response = client.get('/api/v1/intersections/demo-1/metrics')
    assert response.status_code == 200
    assert response.json()['data_source'] == 'synthetic_demo'

def test_unknown_intersection():
    assert client.get('/api/v1/intersections/unknown/metrics').status_code == 404
