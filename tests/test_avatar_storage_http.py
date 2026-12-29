"""Regressions for the real Storage HTTP boundary; no external requests."""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from server import perci_avatar, perci_social
from api import shared

UID = '11111111-1111-4111-8111-111111111111'
FRIEND = '22222222-2222-4222-8222-222222222222'
FRIENDSHIP = '33333333-3333-4333-8333-333333333333'
MISSING = {'statusCode': '404', 'error': 'not_found', 'message': 'Object not found'}


class Core:
    ApiError = shared.core.ApiError
    CONFIG = {'url': perci_avatar.QA_SUPABASE_URL, 'key': 'synthetic-key'}

    @staticmethod
    def supabase(*args, **kwargs):
        return FRIEND


def http_error(status, body):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return urllib.error.HTTPError('https://example.invalid', status, 'mock', {}, io.BytesIO(raw))


def webp():
    chunk = b'VP8X' + (10).to_bytes(4, 'little') + b'\0\0\0\0' + (511).to_bytes(3, 'little') * 2
    return b'RIFF' + (len(chunk) + 4).to_bytes(4, 'little') + b'WEBP' + chunk


class AvatarHTTPTests(unittest.TestCase):
    def test_empty_profile_at_http_boundary(self):
        with patch.object(perci_avatar.urllib.request, 'urlopen',
                          side_effect=[http_error(400, MISSING), http_error(400, MISSING)]) as urlopen:
            self.assertEqual(perci_avatar.fetch(Core, 'synthetic-jwt', UID),
                             {'present': False, 'image': None, 'ownerId': UID})
        self.assertEqual(urlopen.call_count, 2)
        for call, extension in zip(urlopen.call_args_list, ('jpg', 'webp')):
            req = call.args[0]
            self.assertIn('/object/authenticated/perci-avatars-qa/' + UID + '/avatar.' + extension,
                          req.full_url)
            self.assertEqual(req.get_header('Authorization'), 'Bearer synthetic-jwt')

    def test_legacy_jpeg_missing_falls_back_to_existing_webp(self):
        with patch.object(perci_avatar.urllib.request, 'urlopen',
                          side_effect=[http_error(400, MISSING), io.BytesIO(webp())]):
            result = perci_avatar.fetch(Core, 'synthetic-jwt', UID)
        self.assertTrue(result['present'])
        self.assertTrue(result['image'].startswith('data:image/webp;base64,'))

    def test_friend_without_avatar(self):
        with patch.object(perci_avatar.urllib.request, 'urlopen',
                          side_effect=[http_error(400, MISSING), http_error(404, {})]):
            result = perci_social.friend_avatar(Core, 'synthetic-jwt', UID, FRIENDSHIP)
        self.assertEqual(result, {'present': False, 'image': None, 'ownerId': FRIEND})

    def test_other_400_and_permission_failures_are_not_swallowed(self):
        cases = [
            (400, b'not-json', 400),
            (400, b'["Object not found"]', 400),
            (400, {**MISSING, 'statusCode': '403'}, 400),
            (400, {**MISSING, 'message': 'Bucket not found'}, 400),
            (400, {**MISSING, 'error': 'unauthorized'}, 400),
            (400, {'statusCode': '400', 'error': 'invalid_request', 'message': 'Invalid path'}, 400),
            (401, MISSING, 403),
            (403, MISSING, 403),
            (500, MISSING, 503),
        ]
        for status, body, expected in cases:
            with self.subTest(status=status, body=body):
                with patch.object(perci_avatar.urllib.request, 'urlopen',
                                  side_effect=http_error(status, body)) as urlopen:
                    with self.assertRaises(Core.ApiError) as caught:
                        perci_avatar.fetch(Core, 'synthetic-jwt', UID)
                self.assertEqual(caught.exception.status, expected)
                self.assertEqual(urlopen.call_count, 1)

    def test_upload_and_delete_legacy_errors_remain_errors(self):
        path = perci_avatar._object_path(UID, 'jpg', bucket=perci_avatar.active_bucket(Core))
        for method in ('POST', 'DELETE'):
            with self.subTest(method=method):
                with patch.object(perci_avatar.urllib.request, 'urlopen',
                                  side_effect=http_error(400, MISSING)):
                    with self.assertRaises(Core.ApiError) as caught:
                        perci_avatar._storage(Core, path, 'synthetic-jwt', method=method)
                self.assertEqual(caught.exception.status, 400)
        with patch.object(perci_avatar.urllib.request, 'urlopen', side_effect=http_error(404, {})):
            self.assertIsNone(perci_avatar._storage(Core, path, 'synthetic-jwt', method='DELETE'))


if __name__ == '__main__':
    unittest.main()
