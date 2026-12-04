from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get('/api/v1/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}


def test_geojson_network():
    response = client.get('/api/v1/networks/almaty_single/geojson')
    assert response.status_code == 200
    data = response.json()
    assert 'roads' in data and 'tls' in data


def test_unknown_network():
    response = client.get('/api/v1/networks/missing/geojson')
    assert response.status_code == 404
