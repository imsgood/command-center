"""M5.5 desktop regression: no Windows changes, no live AI requests."""
import os,tempfile,time,sys
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import command_center as cc
    app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
    def pump(s=.2):
        end=time.monotonic()+s
        while time.monotonic()<end:app.update();time.sleep(.01)
    pump(3)
    assert app.page=='Start' and len(app.pages)==42
    assert app.home_tiles['CPU LOAD'].value.endswith('%') and len(app.history[0])>0
    assert app.home_tiles['GPU LOAD'].value==cc.fmt((app.last_snapshot.get('gpu') or {}).get('load'), '%',0)
    assert app.home_tiles['MEMORY'].value.endswith('%')
    for n in app.pages:app.show(n);app.update_idletasks()
    app.show('Start');pump(.3)
    app.home_boost.click();assert app.game_mode_saved and 'Disable' in app.home_boost._text
    app.home_boost.click();assert not app.game_mode_saved and 'Enable' in app.home_boost._text
    app.choose_theme('Nebula');assert app.home_tiles['CPU LOAD'].color==cc.ACCENTS['Amethyst'];app.apply_accent('Glacier')
    if '--capture' in sys.argv:
        from PIL import ImageGrab
        pump(.4);ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_M55_HOME.png')
    app.show('Assistant');pump(.4)
    assert app.ai_question.winfo_rooty()+app.ai_question.winfo_height() <= app.viewport.winfo_rooty()+app.viewport.winfo_height()
    if '--capture' in sys.argv:ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_M55_AI.png')
    app.geometry('1000x680+0+0');pump(.5);assert app.ai_question.winfo_rooty()+app.ai_question.winfo_height() <= app.viewport.winfo_rooty()+app.viewport.winfo_height()
    app.geometry('1360x900+0+0');app.show('Settings home');pump(.5)
    if '--capture' in sys.argv:ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_M55_SETTINGS.png')
    assert not app.ui_errors,app.ui_errors
    app.close()
print('PASS: live dashboard, missing sensor handling, 42 pages, gaming mode, theme, chat composer visibility at 1360x900 and 1000x680.')
