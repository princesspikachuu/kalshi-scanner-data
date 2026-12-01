"""Bound individual research downloads without dropping stored evidence."""
import base64
from copy import deepcopy
import gzip
import json
import unittest
from unittest.mock import Mock,patch
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from services.api.shadow import install_shadow


class FavoritesResearchSelection(unittest.TestCase):
    def setUp(self):
        self.store=Mock()
        self.auth=Mock()
        app=FastAPI()
        with patch('services.api.shadow.DemoStore',return_value=self.store):
            install_shadow(app,self.auth,Mock(),Mock())
        self.client=TestClient(app)

    def test_complete_individual_research_survives_oversized_folder(self):
        bots={f'fav_{i}':dict(entry_timing=[],calibration=[dict(
            exact_source='history-'+str(i)+'x'*3100000)]) for i in range(3)}
        status=dict(at=123,experiments=dict(favorites=dict(bots=bots)))
        before=deepcopy(status)
        self.store.get.return_value=dict(progress=status)
        path='/demo/shadow/research-folder/favorites'
        self.assertEqual(self.client.get(path).status_code,503)
        for ident,expected in bots.items():
            response=self.client.get(path+'?bot='+ident,headers={
                'x-pocket-workspace-encoding':'gzip-base64-v1'})
            self.assertEqual(response.status_code,200)
            body=response.json()
            payload=json.loads(gzip.decompress(base64.b64decode(body['data'])))
            self.assertEqual(payload['bots'],{ident:expected})
            self.assertEqual(payload['at'],123)
            self.assertLess(body['bytes'],8388608)
            self.assertLess(len(response.content),2097152)
        self.assertEqual(status,before)
        self.assertEqual(self.store.get.call_count,4)

    def test_invalid_selection_is_rejected_and_authentication_still_required(self):
        self.store.get.return_value=dict(progress=dict(experiments=dict(
            favorites=dict(bots={'fav_a':dict(entry_timing=[])}))))
        root='/demo/shadow/research-folder/'
        for query in ('?bot=bad-id','?bot=fav_a&bot=fav_a','?unknown=x'):
            self.assertEqual(self.client.get(root+'favorites'+query).status_code,422)
        self.assertEqual(self.client.get(root+'favorites_statistics?bot=fav_a').status_code,422)
        self.store.get.assert_not_called()
        self.assertEqual(self.client.get(root+'favorites?bot=missing').status_code,404)
        self.auth.side_effect=HTTPException(401,'Sign in required')
        self.assertEqual(self.client.get(root+'favorites?bot=fav_a').status_code,401)
