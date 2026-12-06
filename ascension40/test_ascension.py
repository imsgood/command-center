import os,tempfile,time,sys
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import command_center as cc
    app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
    def pump(seconds=.3):
        end=time.monotonic()+seconds
        while time.monotonic()<end:app.update();time.sleep(.02)
    assert app.page=='Start';assert len(app.pages)==35;assert len(cc.TOOL_INFO)==29
    pump(.5);assert app.page=='Start'
    for n in app.pages:app.show(n);app.update_idletasks()
    app.show('Start');app.group_buttons['Gaming'].click();assert app.page=='Gaming home'
    app.show('Smart boost');app.explicit_boost.click();assert app.game_mode_saved;app.explicit_boost.click();assert not app.game_mode_saved
    app.go_back();assert app.page=='Gaming home'
    app.open_search();app.tool_query.set('ping');assert 'Network watch' in cc.find_tools('ping');assert app.search_tiles['Network watch'].winfo_manager()=='grid'
    app.tool_query.set('qzxnotatool');assert not cc.find_tools('qzxnotatool');assert not any(t.winfo_manager() for t in app.search_tiles.values())
    app.tool_query.set('measure my fps');app.open_first_result();assert app.page=='Frame lab'
    app.show('Theme studio');app.choose_theme('Nebula');assert app.accent_name=='Amethyst'
    with patch.object(cc.messagebox,'showinfo') as msg:
        app.apply_power();app.restore_power();app.apply_moderation();app.restore_moderation();assert msg.call_count==4
    app.choose_theme('Genesis Mint');app.show('Start');pump(.6);assert not app.ui_errors,list(app.ui_errors)
    if '--capture' in sys.argv:
        from PIL import ImageGrab
        for n,filename in [('Start','ASCENSION_HOME.png'),('Gaming home','ASCENSION_GAMING.png'),('Tool directory','ASCENSION_SEARCH.png')]:
            app.show(n)
            if n=='Tool directory':app.tool_query.set('ping')
            pump(.5);ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/'+filename)
    app.close()
print('35 pages; all 29 tools retained; home, navigation, search, theme, boost and preview safety passed.')
