"""Desktop regression for custom selectors and eased scrolling (no OS changes)."""
import os,tempfile,time,types,sys
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import command_center as cc
    import foundation_native as fn
    app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
    def pump(seconds=.25):
        end=time.monotonic()+seconds
        while time.monotonic()<end:app.update();time.sleep(.01)
    def evt(**kw):return types.SimpleNamespace(**kw)
    state={'pointer':10,'accel':[6,10,0],'scroll':3,'double':500,'primary':0}
    with patch.object(fn,'read_input',side_effect=state.__getitem__):
        app.show('Mouse controls');pump(.25)
        combo=app.native_rows['pointer'][1];assert combo.get()=='10'
        # Page wheel over a closed combo scrolls the page, not the selected value.
        s=app.page_scroller;app.scroll_page(evt(widget=combo,num=5,delta=0));pump(.06);partial=app.viewport.yview()[0];assert partial>0 and s.job
        pump(.3);assert app.viewport.yview()[0]>partial and s.job is None and combo.get()=='10'
        s.wheel(2);s.wheel(2);pump(.3);assert s.target is None
        s.wheel(-5);app.show('Settings home');pump(.3);assert app.viewport.yview()[0]==0 and s.job is None
        app.show('Mouse controls');pump(.2);app.reduce_motion=True;s.wheel(1);assert s.job is None and app.viewport.yview()[0]>0
        app.reduce_motion=False;s.direct('moveto',0);pump(.1)
        combo.toggle();pump(.25);assert combo.popup and combo.popup.grab_current()==combo.popup
        assert not any(isinstance(w,cc.tk.Listbox) for w in combo.popup.winfo_children())
        assert combo._index==combo.current();combo.menu_key(evt(keysym='End'));pump(.25);assert combo._index==len(combo.items)-1 and combo._offset==len(combo.items)-combo._visible
        combo.menu_key(evt(keysym='Home'));pump(.25);assert combo._offset==0
        if '--capture' in sys.argv:
            from PIL import ImageGrab
            combo.menu_key(evt(keysym='End'));pump(.25);combo.menu_key(evt(keysym='Home'));pump(.25);
            for _ in range(9):combo.menu_key(evt(keysym='Down'))
            pump(.25);ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_FLUID_DROPDOWN.png');combo.menu_key(evt(keysym='Home'));pump(.25)
        combo.menu_key(evt(keysym='Down'));combo.choose(combo._index);pump(.25);assert combo.get()==combo.items[1] and combo.popup is None and app.grab_current() is None
        combo.toggle();pump(.25);combo.menu_click(evt(x=-1,y=-1));pump(.25);assert combo.popup is None
        app.reduce_motion=True;combo.toggle();assert combo._animation is None;combo.dismiss();assert combo.popup is None
        app.reduce_motion=False;combo.toggle();pump(.25);app.show('Settings home');pump(.2);assert combo.popup is None
    app.show('Frame lab');pump(.2);app.capture_target.set('CustomGame.exe');assert app.capture_target.get()=='CustomGame.exe';app.capture_target.selector.toggle();pump(.25);app.capture_target.selector.choose(1);pump(.25);assert app.capture_target.get()=='RobloxPlayerBeta.exe'
    app.open_models();pump(.25);w=app.model_window
    def walk(w):
        yield w
        for c in w.winfo_children():yield from walk(c)
    canvas=next(c for c in walk(w) if isinstance(c,cc.tk.Canvas) and not isinstance(c,cc.RoundedScrollbar) and hasattr(c,'_cc_scroller'));app.scroll_page(evt(widget=canvas,num=5,delta=0));pump(.3);assert canvas.yview()[0]>0;w.destroy();pump(.1)
    assert not app.ui_errors,list(app.ui_errors);app.close()
print('PASS: eased page scroll, wheel over closed selector, cancellation, reduced motion, custom popup navigation, selection, outside dismissal, page switch cleanup, editable capture process, model library scrolling.')
