import tempfile
import unittest
from pathlib import Path
from pipeline import connect
from publishing import init
from diagnostics import factory_preflight
from account_sessions import save_check

class PersonalPreflightTest(unittest.TestCase):
    def test_personal_instagram_counted_without_professional_api(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            db=init(connect(root/'clipfactory.sqlite3'))
            self.addCleanup(db.close)
            with db:
                for name,platform in [('personal','instagram_browser'),('professional','instagram')]:
                    db.execute('INSERT INTO accounts(name,platform,destination,token_env,enabled) VALUES(?,?,?,?,1)',
                               (name,platform,name,'LOCAL_BROWSER_SESSION'))
            session=root/'instagram-sessions'/'personal'/'browser'
            session.mkdir(parents=True)
            (session/'Preferences').write_text('{}',encoding='utf-8')
            aid=db.execute("SELECT id FROM accounts WHERE name='personal'").fetchone()[0]
            save_check(db,aid,True,'OK')
            checks={c['name']:c for c in factory_preflight(db,root,{})}
            personal=checks['Instagram — личный аккаунт']
            self.assertTrue(personal['ok'])
            self.assertIn('последняя проверка успешна: 1',personal['detail'])
            self.assertFalse(checks['Instagram — профессиональный API']['ok'])
            for label in ('VK — личный аккаунт','TikTok — личный аккаунт','Дзен — авторский аккаунт'):
                self.assertFalse(checks[label]['ok'])
                self.assertFalse(checks[label]['required'])
