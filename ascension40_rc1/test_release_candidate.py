"""Regression checks: no dropdown grabs, actual dispatched clicks, widget lifecycle and verified downloads."""
import hashlib, io, os, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
import release_tools as rt
class Response(io.BytesIO):
    def geturl(self):return 'https://release-assets.githubusercontent.com/example'
class UpdateTests(unittest.TestCase):
    def test_integrity(self):
        data=b'example installer bytes';name='CommandCenter-Ascension-Setup-4.0.0-x64.exe';digest=hashlib.sha256(data).hexdigest();url=rt.PREFIX+'v4.0.0/'+name
        row={'tag_name':'v4.0.0','draft':False,'prerelease':False,'assets':[{'name':name,'digest':'sha256:'+digest,'state':'uploaded','size':len(data),'browser_download_url':url}]}
        asset=rt.candidate([row]);self.assertEqual(asset['sha256'],digest)
        self.assertIsNone(rt.candidate([dict(row,prerelease=True)]));self.assertIsNone(rt.candidate([row],preview=False));self.assertIsNone(rt.candidate([dict(row,assets=[dict(row['assets'][0],digest=None)])]))
        with tempfile.TemporaryDirectory() as tmp:
            stop=threading.Event();bad=dict(asset,sha256='0'*64)
            with self.assertRaises(ValueError):rt.download(bad,tmp,stop,opener=lambda *a,**k:Response(data))
            self.assertEqual(list(Path(tmp).iterdir()),[])
            stop.set()
            with self.assertRaises(InterruptedError):rt.download(asset,tmp,stop,opener=lambda *a,**k:Response(data))
            self.assertEqual(list(Path(tmp).iterdir()),[]);stop.clear()
            dest=rt.download(asset,tmp,stop,opener=lambda *a,**k:Response(data));self.assertEqual(dest.read_bytes(),data)
            with self.assertRaises(FileExistsError):rt.download(asset,tmp,stop,opener=lambda *a,**k:Response(data))
    def test_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ['LOCALAPPDATA']=tmp
            import command_center as cc
            app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
            def pump(s=.12):
                end=time.monotonic()+s
                while time.monotonic()<end:app.update();time.sleep(.01)
            def click(w):
                w.event_generate('<ButtonPress-1>',x=15,y=15);w.event_generate('<ButtonRelease-1>',x=15,y=15);pump()
            try:
                for page in list(app.pages):app.show(page);app.update_idletasks()
                app.show('Frame lab');pump();combo=app.capture_length;combo.config(values=['15','30','60','120']);combo.set('30')
                for _ in range(3):
                    click(combo);self.assertIsNotNone(combo.popup);self.assertIsNone(app.grab_current());self.assertIs(combo.popup.master,app)
                    click(app.group_buttons['Home']);self.assertEqual(app.page,'Start');self.assertIsNone(combo.popup);self.assertIsNone(app.grab_current());app.show('Frame lab');pump()
                click(combo);pump(.2);combo._menu.event_generate('<Button-1>',x=35,y=combo._pad+combo._row//2);pump();self.assertEqual(combo.get(),'15');self.assertIsNone(combo.popup)
                click(combo);app.geometry('1100x760+0+0');pump();self.assertIsNone(combo.popup)
                app.rc_open_widget('System');app.rc_open_widget('Gaming');pump();self.assertEqual(len(app.rc_widgets),2);app.rc_close_widgets();self.assertFalse(app.rc_widgets)
                app.motion_times=[0,.001,.003,.007];app.finish_motion();self.assertIn('P95',app.rc_interval_note.cget('text'))
                state={'pointer':10,'repeat':20};app.native_journal.read=state.__getitem__;app.native_journal.write=state.__setitem__;app.native_journal.apply('pointer',15);app.native_journal.apply('repeat',25);app.show('Restore center');pump()
                with patch.object(cc.messagebox,'askyesno',return_value=True):app.rc_restore_all()
                self.assertEqual(state,{'pointer':10,'repeat':20});self.assertEqual(app.native_journal.entries(),{})
                with patch.object(rt,'check',return_value=None):app.rc_check();pump(.8);self.assertIn('No eligible',app.rc_update_note.cget('text'))
                self.assertFalse(app.ui_errors,app.ui_errors)
            finally:app.close()
if __name__=='__main__':unittest.main()
