"""Offline regression tests. Never connect to a real client or use the live library."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import downloads as d
import metadata

class Imports(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.key='a'*32
        self.job=dict(id=self.key,hash='b'*40,system='nes',status='Imported',verified=True,
                      minutes=14400,entry='Demo.nes')
        self.row=dict(hash='b'*40,save_path=d.SAVE+'/'+self.key,category='games',
                      progress=1,state='stoppedUP',ratio=.1,seeding_time=86400)
        for name,path in [('ROOT',self.root/'incoming'),('LIBRARY',self.root/'library')]:
            (path/self.key).mkdir(parents=True)
            scoped=patch.object(d,name,path)
            scoped.start()
            self.addCleanup(scoped.stop)
        self.src=d.ROOT/self.key/'Demo.nes'
        self.dst=d.LIBRARY/'nes'/'Demo.nes'
        self.src.write_bytes(b'fixture')
        d.import_file(self.src,self.dst)

    def test_link_survives_removal(self):
        self.assertTrue(self.src.samefile(self.dst))
        self.src.unlink()
        self.assertEqual(self.dst.read_bytes(),b'fixture')

    def test_limits(self):
        with patch.object(d.qb,'request',return_value=json.dumps([self.row])) as api:
            d.cleanup(self.job,self.row)
            api.assert_not_called()
            for field,value in [('category','other'),('hash','d'*40),('progress',.6),('state','uploading'),('save_path','/other')]:
                d.cleanup(self.job,dict(self.row,ratio=1,**{field:value}))
            api.assert_not_called()
            d.cleanup(self.job,dict(self.row,seeding_time=864000))
            self.assertEqual(api.call_args.args[0],'torrents/delete')
            self.assertIn(('hashes='+self.job['hash']).encode(),api.call_args.args[1])

    def test_missing_library(self):
        self.dst.unlink()
        with patch.object(d.qb,'request') as api:
            d.cleanup(self.job,dict(self.row,ratio=2))
            api.assert_not_called()

    def test_imports_use_normal_platform_paths(self):
        self.dst.unlink()
        job=dict(self.job,status='Ready to import',query='Fixture')
        with patch.object(d.library,'scan'),patch.object(d.metadata,'WAKE'):
            d.install(job,('Demo.nes',''))
            self.assertTrue(self.src.samefile(self.dst))
            pc=dict(job,system='windows',status='Ready to import')
            exe=self.src.parent/'Game.exe'
            exe.write_bytes(b'test')
            d.install(pc,('Game.exe',''))
            folder=d.LIBRARY/'windows'/'Fixture'
            self.assertEqual((folder/'launch.txt').read_text().strip(),'Game.exe')
            self.assertTrue(exe.samefile(folder/'Game.exe'))
            alias=self.root/'games'
            alias.symlink_to(d.LIBRARY,target_is_directory=True)
            entries=list(d.library.entries(alias))
            self.assertIn(('WINDOWS','Fixture','windows',str(alias/'windows'/'Fixture'),'Game.exe'),entries)

    def test_options(self):
        body,_=d.multipart(b'fixture',d.SAVE+'/'+self.key,14400)
        self.assertIn(b'14400',body)
        self.assertIn(b'MatchAny',body)
        self.assertIn(b'Stop',body)

    def test_catalog(self):
        page='<a href="/games/details/1-test"><h3>Test &amp; Demo</h3><p>Windows</p><h5>1999</h5></a>'
        record=metadata.parse(page)[0]
        self.assertEqual((record['title'],record['year']),('Test & Demo','1999'))

if __name__=='__main__':
    unittest.main()
