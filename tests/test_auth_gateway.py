"""Routing and authorization contract for the consolidated Vercel auth gateway."""
import http.server
import json
import os
from pathlib import Path
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from api.auth.gateway import handler, resolve_action, METHODS, ROUTE_PARAM
from api import shared
from server import perci_legal as legal


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        # No real credentials/network; all provider calls are mocked.
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.config = patch.object(shared.core, 'CONFIG', {'url':'https://synthetic.invalid','key':'synthetic'})
        self.config.start()
        self.addCleanup(self.config.stop)

    def call(self, path, method='GET', body=None, origin=True, cookie='', secure=False):
        headers = {}
        if method == 'POST':
            headers['Content-Type'] = 'application/json'
            if origin:
                headers['Origin'] = ('https' if secure else 'http')+'://127.0.0.1:'+str(self.port)
        if secure:
            headers['X-Forwarded-Proto'] = 'https'
        if cookie:
            headers['Cookie']=cookie
        data=json.dumps(body if body is not None else {}).encode() if method == 'POST' else None
        req=urllib.request.Request('http://127.0.0.1:'+str(self.port)+path,method=method,headers=headers,data=data)
        try:
            response=urllib.request.urlopen(req,timeout=3)
        except urllib.error.HTTPError as err:
            response=err
        with response:
            return response.status,json.loads(response.read()),response.headers

    def test_vercel_rewrites_exact_and_function_count(self):
        cfg=json.loads(Path('vercel.json').read_text())
        expected=[{'source':'/api/auth/'+a,'destination':'/api/auth/gateway?'+ROUTE_PARAM+'='+a} for a in METHODS]
        self.assertEqual(cfg['rewrites'],expected)
        self.assertEqual(cfg['headers'][0]['source'],'/api/(.*)')
        self.assertTrue(Path('api/auth/gateway.py').is_file())
        for a in METHODS:
            self.assertFalse(Path('api/auth/'+a+'.py').exists())
        # Conservative bound: count even the shared utility and package files.
        files=list(Path('api').rglob('*.py'))
        self.assertEqual(len(files),11)
        entrypoints=[f for f in files if 'class handler(' in f.read_text()]
        self.assertEqual(len(entrypoints),9)

    def test_rewrite_preserves_original_or_destination_path(self):
        for a in METHODS:
            with self.subTest(action=a):
                self.assertEqual(resolve_action('/api/auth/'+a),a)
                self.assertEqual(resolve_action('/api/auth/'+a+'?'+ROUTE_PARAM+'='+a),a)
                self.assertEqual(resolve_action('/api/auth/gateway?'+ROUTE_PARAM+'='+a),a)

    def test_rejects_unknown_and_ambiguous_routes(self):
        bad=['/api/auth/gateway','/api/auth/gateway?'+ROUTE_PARAM+'=bogus',
             '/api/auth/gateway?'+ROUTE_PARAM+'=login&'+ROUTE_PARAM+'=signup',
             '/api/auth/gateway?'+ROUTE_PARAM+'=login&x=1',
             '/api/auth/login?'+ROUTE_PARAM+'=signup',
             '/api/auth/login?'+ROUTE_PARAM+'=login&'+ROUTE_PARAM+'=login',
             '/api/auth/%6cogin','/api/auth/login/','/api/auth/other','/api/legal',
             'https://evil.example/api/auth/login']
        with patch.object(shared.core,'supabase') as provider:
            for path in bad:
                with self.subTest(path=path):
                    self.assertIsNone(resolve_action(path))
                    if path.startswith('/'):
                        status,_,_=self.call(path,'POST')
                        self.assertEqual(status,404)
            provider.assert_not_called()

    def test_methods_are_fixed_on_original_and_rewritten_paths(self):
        with patch.object(shared.core,'supabase') as provider:
            for action,method in METHODS.items():
                wrong='POST' if method=='GET' else 'GET'
                for path in ('/api/auth/'+action,'/api/auth/gateway?'+ROUTE_PARAM+'='+action):
                    self.assertEqual(self.call(path,wrong)[0],405)
            self.assertEqual(self.call('/api/auth/gateway?'+ROUTE_PARAM+'=session','POST',{},origin=False)[0],403)
            provider.assert_not_called()

    def test_session_contract_and_security_headers(self):
        with patch.object(shared.core,'supabase') as provider:
            for path in ('/api/auth/session','/api/auth/gateway?'+ROUTE_PARAM+'=session'):
                status,body,headers=self.call(path)
                self.assertEqual(status,200)
                self.assertFalse(body['authenticated'])
                self.assertTrue(body['configured'])
                self.assertEqual(headers['Cache-Control'],'private, no-store, max-age=0')
            provider.assert_not_called()

    def test_origin_check_unchanged_all_posts(self):
        with patch.object(shared.core,'supabase') as provider:
            for a in ('login','logout','signup','recovery'):
                for path in ('/api/auth/'+a,'/api/auth/gateway?'+ROUTE_PARAM+'='+a):
                    status,body,_=self.call(path,'POST',{},origin=False)
                    self.assertEqual(status,403)
                    self.assertIn('Origen',body['error'])
            provider.assert_not_called()

    def test_login_and_logout_secure_cookie_contract(self):
        user={'id':'fake-user','email':'a@example.invalid','user_metadata':{'full_name':'QA'}}
        reply={'access_token':'synthetic.access','refresh_token':'synthetic.refresh','expires_in':3600,'user':user}
        with patch.object(shared.core,'supabase',return_value=reply) as provider:
            status,body,h=self.call('/api/auth/gateway?'+ROUTE_PARAM+'=login','POST',
                {'email':'a@example.invalid','password':'fake-password'},secure=True)
            self.assertEqual(status,200)
            self.assertTrue(body['authenticated'])
            self.assertNotIn('access_token',body)
            cookies=h.get_all('Set-Cookie')
            self.assertEqual(len(cookies),2)
            for c in cookies:
                self.assertIn('HttpOnly',c);self.assertIn('Secure',c);self.assertIn('SameSite=Lax',c)
            self.assertIn('grant_type=password',provider.call_args.args[0])
        status,body,h=self.call('/api/auth/gateway?'+ROUTE_PARAM+'=logout','POST',{},secure=True)
        self.assertEqual(status,200)
        self.assertFalse(body['authenticated'])
        for c in h.get_all('Set-Cookie'):
            self.assertIn('Max-Age=0',c);self.assertIn('HttpOnly',c);self.assertIn('Secure',c)

    def test_qa_guard_blocks_production_and_wrong_database(self):
        with patch.object(shared.core,'supabase') as provider:
            for env in ({'VERCEL_ENV':'production',legal.QA_FLAG:'YES_QA_ONLY'},
                        {'VERCEL_ENV':'preview',legal.QA_FLAG:'YES_QA_ONLY'}):
                with patch.dict(os.environ,env):
                    for a in ('session','signup','recovery'):
                        method=METHODS[a]
                        self.assertEqual(self.call('/api/auth/gateway?'+ROUTE_PARAM+'='+a,method)[0],503)
            provider.assert_not_called()

    def test_signup_and_recovery_use_distinct_handlers_and_qa_gate(self):
        env={'VERCEL_ENV':'preview',legal.QA_FLAG:'YES_QA_ONLY',
             'VERCEL_BRANCH_URL':legal.QA_BRANCH_HOST,'VERCEL_GIT_COMMIT_REF':legal.QA_BRANCH_REF,
             'PERCI_LEGAL_QA_CONFIRM_URL':legal.QA_CONFIRM_URL,
             'PERCI_RECOVERY_QA_ENABLED':'YES_QA_ONLY'}
        with patch.dict(os.environ,env),patch.object(shared.core,'CONFIG',{'url':legal.QA_URL,'key':'synthetic'}),patch.object(shared.core,'supabase',return_value={'user':{'id':'fake'}}) as provider:
            payload={'name':'QA','email':'a@example.invalid','password':'fake-password',
                     'legalVersion':legal.POLICY_VERSION,'legalAccepted':True,'adultConfirmed':True,'ageBand':'18+'}
            for route in ('/api/auth/signup','/api/auth/gateway?'+ROUTE_PARAM+'=signup'):
                code,body,_=self.call(route,'POST',payload)
                self.assertEqual(code,200)
                self.assertFalse(body['authenticated'])
                self.assertIn('/auth/v1/signup?',provider.call_args.args[0])
            for route in ('/api/auth/recovery','/api/auth/gateway?'+ROUTE_PARAM+'=recovery'):
                code,body,_=self.call(route,'POST',{'action':'request','email':'a@example.invalid'})
                self.assertEqual(code,200)
                self.assertEqual(body,{'requested':True})
                self.assertEqual(provider.call_args.args[0],'/auth/v1/recover')
            os.environ.pop('PERCI_RECOVERY_QA_ENABLED')
            provider.reset_mock()
            code,_,_=self.call('/api/auth/gateway?'+ROUTE_PARAM+'=recovery','POST',{'action':'request','email':'a@example.invalid'})
            self.assertEqual(code,503)
            provider.assert_not_called()

if __name__=='__main__':
    unittest.main()
