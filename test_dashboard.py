import tempfile
import unittest
from dashboard import create_app

class DashboardTest(unittest.TestCase):
    def test_local_and_csrf(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder)
            app.testing=True
            client=app.test_client()
            self.assertEqual(client.get('/').status_code,200)
            self.assertEqual(client.post('/sources',data={'query':'test'}).status_code,403)
            with client.session_transaction() as s: csrf=s['csrf']
            self.assertEqual(client.post('/sources',data={'query':'test','csrf':csrf}).status_code,302)
            self.assertIn(b'test',client.get('/').data)
            self.assertEqual(client.get('/',headers={'Host':'example.com'}).status_code,403)

    def test_live_status_idle(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder)
            app.testing=True
            response=app.test_client().get('/api/job-status')
            self.assertEqual(response.status_code,200)
            self.assertFalse(response.json['running'])
            self.assertIsNone(response.json['result'])
            self.assertEqual(response.json['stats']['videos'],0)
            self.assertEqual(response.headers['Cache-Control'],'no-store')

    def test_security_headers_and_invalid_csrf(self):
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder)
            app.testing=True
            client=app.test_client()
            response=client.get('/healthz')
            self.assertEqual(response.headers['Cache-Control'],'no-store')
            self.assertEqual(response.headers['X-Frame-Options'],'DENY')
            self.assertEqual(client.post('/sources',data={'csrf':'некорректно'}).status_code,403)

    def test_corrupt_settings_has_explicit_error_and_is_not_reset(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'run-configs.json'
            path.write_text('{',encoding='utf-8')
            app=create_app(folder)
            app.testing=True
            result=app.test_client().get('/')
            self.assertEqual(result.status_code,409)
            self.assertEqual(path.read_text(encoding='utf-8'),'{')

    def test_database_backup_through_dashboard(self):
        from pathlib import Path
        from data_integrity import check
        with tempfile.TemporaryDirectory() as folder:
            app=create_app(folder)
            app.testing=True
            client=app.test_client()
            self.assertEqual(client.get('/').status_code,200)
            with client.session_transaction() as s: csrf=s['csrf']
            result=client.post('/storage/backup-database',data={'csrf':csrf})
            self.assertEqual(result.status_code,200)
            self.assertTrue(result.json['ok'])
            self.assertTrue(check(Path(folder)/'backups'/result.json['file'])['ok'])

    def test_manual_publication_mode_blocks_automatic_sends(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict('os.environ',{'CLIP_MANUAL_PUBLICATION':'1'}):
                app=create_app(folder)
            app.testing=True
            client=app.test_client()
            self.assertEqual(client.get('/').status_code,200)
            with client.session_transaction() as s: csrf=s['csrf']
            for action in ('send','run','sync','configure'):
                response=client.post('/publishing/'+action,data={'csrf':csrf})
                self.assertEqual(response.status_code,409,action)
            self.assertEqual(client.get('/healthz').json['app'],'clipfactory')
