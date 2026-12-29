import os
import unittest
from unittest.mock import patch, Mock
from server import perci_recovery, perci_server

class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.core = Mock()
        self.core.ApiError = perci_server.ApiError
        self.core.CONFIG = {'url': perci_recovery.perci_legal.QA_URL}
        self.p = patch.dict(os.environ, {'VERCEL_ENV':'preview','VERCEL_BRANCH_URL':perci_recovery.perci_legal.QA_BRANCH_HOST,'VERCEL_GIT_COMMIT_REF':perci_recovery.perci_legal.QA_BRANCH_REF,'PERCI_LEGAL_QA_ENABLED':'YES_QA_ONLY','PERCI_RECOVERY_QA_ENABLED':'YES_QA_ONLY'},clear=True)
        self.p.start()
        self.addCleanup(self.p.stop)
        self.body = {'action':'reset','email':'adult@example.invalid','code':'123456','password':'fake-password-123'}

    def test_requires_isolation(self):
        self.core.CONFIG={'url':'https://wrong.invalid'}
        with self.assertRaises(perci_server.ApiError):
            perci_recovery.handle(self.core,self.body)
        self.core.supabase.assert_not_called()

    def test_wrong_branch(self):
        os.environ['VERCEL_GIT_COMMIT_REF']='qa/unrelated'
        with self.assertRaises(perci_server.ApiError):
            perci_recovery.handle(self.core,self.body)
        self.core.supabase.assert_not_called()

    def test_disabled(self):
        os.environ.pop('PERCI_RECOVERY_QA_ENABLED')
        with self.assertRaises(perci_server.ApiError):
            perci_recovery.handle(self.core,self.body)
        self.core.supabase.assert_not_called()

    def test_request_generic(self):
        self.core.supabase.side_effect=perci_server.ApiError('unknown email',400)
        self.assertEqual(perci_recovery.handle(self.core,{'action':'request','email':self.body['email']}),{'requested': True})

    def test_invalid_code(self):
        with self.assertRaises(perci_server.ApiError):
            perci_recovery.handle(self.core,{**self.body,'code':'wrong'})
        self.core.supabase.assert_not_called()

    def test_verified_reset(self):
        self.core.supabase.side_effect=[{'access_token':'synthetic','refresh_token':'synthetic'}, {}, None]
        result=perci_recovery.handle(self.core,self.body)
        self.assertEqual(result,{'reset':True,'sessionsRevoked':True})
        self.assertEqual(self.core.supabase.call_args_list[0].kwargs['data']['type'],'recovery')
        self.assertEqual(self.core.supabase.call_args_list[1].kwargs['token'],'synthetic')
        self.assertNotIn('synthetic',str(result))

    def test_expired_code_no_update(self):
        self.core.supabase.side_effect=perci_server.ApiError('provider details',400)
        with self.assertRaisesRegex(perci_server.ApiError,'Solicitá un código nuevo'):
            perci_recovery.handle(self.core,self.body)
        self.assertEqual(self.core.supabase.call_count,1)

    def test_partial_logout(self):
        self.core.supabase.side_effect=[{'access_token':'synthetic','refresh_token':'synthetic'}, {}, perci_server.ApiError('down',503)]
        self.assertEqual(perci_recovery.handle(self.core,self.body),{'reset':True,'sessionsRevoked':False})
