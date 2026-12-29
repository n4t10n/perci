"""QA legal tests: no network, no production credentials."""
import os
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from server import perci_legal as legal
from server.perci_server import ApiError

class LegalTests(unittest.TestCase):
    def setUp(self):
        self.core=Mock()
        self.core.ApiError=ApiError
        self.core.CONFIG={'url': legal.QA_URL}
        self.core.supabase.return_value={'requested':True,'id':'request-fixture'}
        self.user={'id':'11111111-1111-4111-8111-111111111111'}
        self.qa=patch.dict(os.environ,{'VERCEL_ENV':'preview',legal.QA_FLAG:'YES_QA_ONLY'},clear=True)
        self.qa.start()
        self.addCleanup(self.qa.stop)

    def test_guard_rejects_production_and_wrong_database(self):
        with patch.dict(os.environ,{'VERCEL_ENV':'production'}):
            with self.assertRaises(ApiError):legal.deployment_guard(self.core)
        self.core.CONFIG={'url':'https://faoilcfpfijyzichwdmj.supabase.co'}
        with self.assertRaises(ApiError):legal.deployment_guard(self.core)
        self.core.supabase.assert_not_called()

    def test_signup_requires_neutral_age_adult_and_current_acceptance(self):
        ok={'legalVersion':legal.POLICY_VERSION,'legalAccepted':True,'adultConfirmed':True,'ageBand':'18+'}
        self.assertEqual(legal.signup_metadata(self.core,ok,'Valen')['perci_legal_version'],legal.POLICY_VERSION)
        for values in ({'ageBand':'13-15'},{'ageBand':'16-17'},{'legalAccepted':False},{'adultConfirmed':False},{'legalVersion':'old'}):
            with self.assertRaises(ApiError):legal.signup_metadata(self.core,{**ok,**values},'Valen')

    def test_signup_stable_alias_across_deployments(self):
        base={'PERCI_LEGAL_QA_CONFIRM_URL':legal.QA_CONFIRM_URL,
              'VERCEL_BRANCH_URL':legal.QA_BRANCH_HOST,
              'VERCEL_GIT_COMMIT_REF':legal.QA_BRANCH_REF}
        for deploy in ('perci-first-team.vercel.app','perci-second-team.vercel.app'):
            with patch.dict(os.environ,{**base,'VERCEL_URL':deploy}):
                endpoint=legal.signup_endpoint(self.core)
                self.assertEqual(parse_qs(urlsplit(endpoint).query)['redirect_to'],[legal.QA_CONFIRM_URL])

    def test_signup_rejects_unsafe_urls(self):
        base={'VERCEL_BRANCH_URL':legal.QA_BRANCH_HOST,'VERCEL_GIT_COMMIT_REF':legal.QA_BRANCH_REF,
              'VERCEL_URL':'perci-deploy-specific.vercel.app'}
        for url in ('','https://perci-gamma.vercel.app/?auth=verified',
                    'https://perci-deploy-specific.vercel.app/?auth=verified',
                    'https://unrelated.vercel.app/?auth=verified',
                    'http://'+legal.QA_BRANCH_HOST+'/?auth=verified',
                    'https://'+legal.QA_BRANCH_HOST+'@evil.vercel.app/?auth=verified',
                    'https://'+legal.QA_BRANCH_HOST+':443/?auth=verified',
                    'https://'+legal.QA_BRANCH_HOST+'/another?auth=verified',
                    legal.QA_CONFIRM_URL+'&next=https://evil.example',
                    legal.QA_CONFIRM_URL+'#fragment'):
            with self.subTest(url=url),patch.dict(os.environ,{**base,'PERCI_LEGAL_QA_CONFIRM_URL':url}):
                with self.assertRaises(ApiError):legal.signup_endpoint(self.core)

    def test_signup_rejects_missing_or_wrong_branch_metadata(self):
        correct={'PERCI_LEGAL_QA_CONFIRM_URL':legal.QA_CONFIRM_URL,
                 'VERCEL_BRANCH_URL':legal.QA_BRANCH_HOST,'VERCEL_GIT_COMMIT_REF':legal.QA_BRANCH_REF}
        for override in ({'VERCEL_BRANCH_URL':''},{'VERCEL_BRANCH_URL':'unrelated.vercel.app'},
                         {'VERCEL_GIT_COMMIT_REF':''},{'VERCEL_GIT_COMMIT_REF':'main'},
                         {'VERCEL_GIT_COMMIT_REF':'qa/other'},{'VERCEL_ENV':'production'}):
            with self.subTest(override=override),patch.dict(os.environ,{**correct,**override}):
                with self.assertRaises(ApiError):legal.signup_endpoint(self.core)
        self.core.supabase.assert_not_called()

    def test_deletion_requires_auth_and_exact_confirmation(self):
        with self.assertRaises(ApiError):legal.handle(self.core,'',None,{'action':'requestDeletion','confirmation':'ELIMINAR'})
        with self.assertRaises(ApiError):legal.handle(self.core,'jwt',self.user,{'action':'requestDeletion','confirmation':'delete'})
        self.core.supabase.assert_not_called()

    def test_deletion_uses_authenticated_token_ignores_owner_override(self):
        self.assertTrue(legal.handle(self.core,'jwt-A',self.user,{'action':'requestDeletion','confirmation':'ELIMINAR','user_id':'someone-else'})['requested'])
        self.core.supabase.assert_called_once_with('/rest/v1/rpc/perci_legal_action',method='POST',
            data={'p_action':'requestDeletion','p_data':{'confirmation':'ELIMINAR'}},token='jwt-A')

    def test_acceptance_rejects_minor_and_old_version(self):
        for age in ('13-15','16-17',''):
            with self.assertRaises(ApiError):legal.handle(self.core,'jwt',self.user,{'action':'accept','version':legal.POLICY_VERSION,'accepted':True,'adultConfirmed':True,'ageBand':age})
        self.core.supabase.assert_not_called()

    def test_report_and_block_validation(self):
        for body in ({'action':'report','reason':'spam','friendship':'bad'},
                     {'action':'report','reason':'random','code':'PERC-1234567890123456'},
                     {'action':'block','code':'PERC-1234567890123456','friendship':self.user['id']}):
            with self.assertRaises(ApiError):legal.handle(self.core,'jwt',self.user,body)
        self.core.supabase.assert_not_called()
        legal.handle(self.core,'jwt',self.user,{'action':'report','code':'PERC-1234567890123456','reason':'spam','reported_id':'arbitrary'})
        self.assertEqual(self.core.supabase.call_args.kwargs['data']['p_data'],{'code':'PERC-1234567890123456','reason':'spam'})

    def test_migration_static_isolation_and_moderation(self):
        sql=Path('supabase/migrations/202612280001_perci_legal_v120_qa.sql').read_text()
        self.assertIn('vafurtauwarukdcopjnh',sql)
        self.assertIn('enable row level security',sql)
        self.assertIn('revoke all on public.perci_legal_acceptances',sql)
        self.assertIn('auth.uid()',sql)
        self.assertIn('perci_legal_pair_blocked(auth.uid(),owner_id)',sql)
        self.assertIn('before insert or update on public.perci_friendships',sql)
        self.assertIn('perci_legal_can_publish()',sql)
        self.assertNotIn('delete from auth.users',sql.lower())
        self.assertNotIn('faoilcfpfijyzichwdmj',sql)
if __name__=='__main__':unittest.main()
