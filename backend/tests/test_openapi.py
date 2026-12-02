"""Verify the full app, including the community router's custom response class."""
from test_flow import client
from app.community import NoStoreJSONResponse


def test_full_openapi_includes_community_and_image_edit_contract():
    response = client.get('/openapi.json')
    assert response.status_code == 200
    schema = response.json()
    for path in ('/feed', '/posts', '/diaries/{diary_id}/revise', '/discussions/settings'):
        assert path in schema['paths']
    assert '200' in schema['paths']['/feed']['get']['responses']
    assert 'edit_instruction' in schema['components']['schemas']['ArtworkRevisionInput']['properties']


def test_private_response_keeps_explicit_status_and_cache_protection():
    response = NoStoreJSONResponse({'ok': True}, 201, headers={'Cache-Control': 'public', 'X-Probe': 'retained'})
    assert response.status_code == 201
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['X-Probe'] == 'retained'
