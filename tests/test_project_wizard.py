import tempfile, unittest
from pathlib import Path
from tools.nova_new import create_project
from tools.nova_project import load_project
class WizardTests(unittest.TestCase):
    def test_create_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            p=create_project(d,'demo')
            m=load_project(str(p))
            self.assertEqual(m['name'],'demo')
            self.assertTrue((Path(p)/'main.nova').exists())
if __name__=='__main__': unittest.main()
