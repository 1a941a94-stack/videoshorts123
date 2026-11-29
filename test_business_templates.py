"""Compile every Jinja template and exercise business routes on a fresh database."""
import tempfile
import unittest
from pathlib import Path
from dashboard import create_app

class BusinessTemplateTest(unittest.TestCase):
    def test_all_templates_compile(self):
        with tempfile.TemporaryDirectory() as folder:
            app = create_app(Path(folder))
            for name in app.jinja_env.list_templates():
                with self.subTest(template=name):
                    app.jinja_env.get_template(name)

    def test_business_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            app = create_app(Path(folder))
            app.testing = True
            with app.test_client() as client:
                for path in ('/', '/business', '/business/accounts', '/business/calendar',
                             '/business/monetization', '/business/finance', '/business/analytics',
                             '/business/reports', '/business/resources', '/business/library', '/publishing'):
                    with self.subTest(path=path):
                        self.assertEqual(client.get(path).status_code, 200)

    def test_proxy_inventory_status_in_resources_page(self):
        import time
        from pipeline import connect
        from proxy6_inventory import init
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            db=connect(root/'clipfactory.sqlite3')
            try:
                init(db)
                now=int(time.time())
                db.execute("INSERT INTO proxy6_snapshot VALUES(1,'10','USD',?)",(now-90000,))
                db.executemany('INSERT INTO proxy6_inventory VALUES(?,?,?,?,?)',[
                    ('121',4,'de',now-100,1),('122',6,'de',now+900000,0)])
                db.commit()
            finally: db.close()
            app=create_app(root)
            app.testing=True
            response=app.test_client().get('/business/resources')
            self.assertEqual(response.status_code,200)
            for label in ('Данные старше 24 часов','Просрочен','Неактивен','121','122'):
                self.assertIn(label.encode(),response.data)
