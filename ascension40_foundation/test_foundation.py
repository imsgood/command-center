import os,tempfile,time,sys
from unittest.mock import patch
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import foundation_native as fn
    import command_center as cc
    # Native transaction semantics, not Windows API execution.
    state={'pointer':10,'accel':[6,10,1]}
    def write(k,v):state[k]=v
    journal=fn.ChangeJournal(Path(tmp)/'journal.json',state.__getitem__,write)
    journal.apply('pointer',14);journal.apply('pointer',17);assert journal.entries()=={'pointer':10} and state['pointer']==17
    journal.undo('pointer');assert state['pointer']==10 and not journal.entries()
    def fail(k,v):
        if v==18:raise RuntimeError('blocked')
        write(k,v)
    journal=fn.ChangeJournal(Path(tmp)/'journal.json',state.__getitem__,fail)
    try:journal.apply('pointer',18)
    except RuntimeError:pass
    else:raise AssertionError('expected failure')
    assert state['pointer']==10 and journal.entries()=={'pointer':10}
    journal.undo('pointer');assert not journal.entries()
    assert fn.C.sizeof(fn.DevMode)==220 and fn.DevMode.width.offset==172 and fn.DevMode.hz.offset==184
    app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
    def pump(seconds=.15):
        end=time.monotonic()+seconds
        while time.monotonic()<end:app.update();time.sleep(.02)
    assert app.page=='Start';assert len(app.pages)==42 and len(cc.TOOL_INFO)==36
    for n in app.pages:app.show(n);app.update_idletasks()
    for uri,dest in cc.SETTINGS_ROUTES.items():app.open_settings(uri);assert app.page==dest
    for name,dest in [('taskmgr.exe','Performance'),('ncpa.cpl','Adapter settings'),('devmgmt.msc','Adapter settings')]:app.launch_native(name);assert app.page==dest
    app.show('Start');app.group_buttons['Gaming'].click();assert app.page=='Gaming home'
    app.show('Smart boost');app.explicit_boost.click();assert app.game_mode_saved;app.explicit_boost.click();assert not app.game_mode_saved
    app.go_back();assert app.page=='Gaming home'
    app.open_search();app.tool_query.set('mouse');assert 'Mouse controls' in cc.find_tools('mouse');assert app.search_tiles['Mouse controls'].winfo_manager()=='grid'
    app.tool_query.set('qzxnotatool');assert not cc.find_tools('qzxnotatool')
    app.tool_query.set('measure my fps');app.open_first_result();assert app.page=='Frame lab'
    app.show('Theme studio');app.choose_theme('Nebula');assert app.accent_name=='Amethyst';app.choose_theme('Genesis Mint')
    app.native_journal=fn.ChangeJournal(Path(tmp)/'ui-journal.json',state.__getitem__,write)
    state.update(scroll=3,double=500,primary=0,repeat=20,delay=1)
    with patch.object(fn,'read_input',side_effect=state.__getitem__),patch.object(cc.messagebox,'askyesno',return_value=True):
        app.show('Mouse controls');assert app.native_rows['pointer'][1].get()=='10';app.native_rows['pointer'][1].set('13');app.apply_input('pointer');assert state['pointer']==13;app.undo_input('pointer');assert state['pointer']==10
        app.native_rows['accel'][1].set('Off');app.apply_input('accel');assert state['accel']==[6,10,0];app.undo_input('accel');assert state['accel']==[6,10,1]
        app.show('Keyboard controls');app.native_rows['repeat'][1].set('28');app.apply_input('repeat');assert state['repeat']==28;app.undo_input('repeat');assert state['repeat']==20
    old=fn.DevMode();old.width=1920;old.height=1080;old.hz=60;old.bits=32
    new=fn.DevMode();new.width=1920;new.height=1080;new.hz=144;new.bits=32
    with patch.object(fn,'display_mode',return_value=old),patch.object(fn,'modes',return_value=(old,{fn.mode_key(old):old,fn.mode_key(new):new})),patch.object(fn,'set_display') as setter,patch.object(cc.messagebox,'askyesno',return_value=True):
        app.show('Display controls');app.display_choice.set('1920 × 1080  /  144 Hz');app.test_display();assert app.native_pending;app.finish_display(False);assert setter.call_args.args==(old,0) and not app.native_pending
        app.display_choice.set('1920 × 1080  /  144 Hz');app.test_display();app.finish_display(True);assert setter.call_args.args==(new,1)
    app.show('Network lab pro');app.foundation_queue.put(('idle',cc.stats([10]*10),None));app.foundation_queue.put(('loaded',cc.stats([25]*10),None));app.foundation_queue.put(('dns',{'Cloudflare':(12,3)},None));pump(.4);assert '+15.0 ms' in app.load_note.cget('text') and '3/3' in app.dns_note.cget('text')
    app.show('Settings home');pump(.3);assert not app.ui_errors,list(app.ui_errors)
    if '--capture' in sys.argv:
        from PIL import ImageGrab
        for n,name in [('Settings home','ASCENSION_FOUNDATION_SETTINGS.png'),('Mouse controls','ASCENSION_FOUNDATION_MOUSE.png'),('Network lab pro','ASCENSION_FOUNDATION_NETWORK.png')]:
            app.show(n);pump(.5);ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/'+name)
    app.close()
print('PASS: 42 pages, 36 tools, 10 Settings routes, 3 native-tool routes, navigation/search, theme, gaming mode, input journal/undo, simulated display rollback/commit and network result rendering.')
