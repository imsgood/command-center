"""UI and measurement regression, temporary local profile and mock network only."""
import os,tempfile,time,threading
from unittest.mock import patch
with tempfile.TemporaryDirectory() as temp:
    os.environ['LOCALAPPDATA']=temp
    import command_center as cc
    app=cc.PerformancePersonalizationApp();app.geometry('1360x950+0+0');app.update();app.complete_guide()
    def pump(seconds=.25):
        end=time.monotonic()+seconds
        while time.monotonic()<end:app.update();time.sleep(.02)
    assert len(app.pages)==29
    for name in app.pages:app.show(name);app.update_idletasks()
    app.show('Theme studio');pump();app.choose_theme('Nebula');assert app.accent_name=='Amethyst';assert app.star_density==125
    app.move_card(2,-1);assert app.workspace_order[1]=='MEMORY';assert app.cards['MEMORY'].grid_info()['column']==1
    app.workspace_name.insert(0,'My layout');app.store_workspace();assert 'My layout' in app.workspace_presets
    app.choose_theme('Blackout');assert app.reduce_motion and not app.stars_enabled
    app.workspace_combo.set('My layout');app.load_workspace();assert app.accent_name=='Amethyst' and not app.reduce_motion and app.stars_enabled
    app.show('Smart boost');app.boost_click();assert app.game_mode_saved;app.choose_theme('Glacier');assert app.accent_name=='Amethyst';app.boost_click();assert not app.game_mode_saved
    app.show('Performance lab');app.frame_groups={'Game.exe | 1 | a':[10]*90+[20]*10};app.frame_selector.set('Game.exe | 1 | a');app.take_lab_capture('Before')
    app.frame_groups={'Game.exe | 1 | a':[5]*100};app.take_lab_capture('After');assert app.lab_metrics()['Before']['within']==0;assert app.lab_metrics()['After']['within']==100;assert 'FPS +' in app.lab_compare.cget('text')
    app.pacing_target.set('100');app.render_lab();assert app.lab_metrics()['Before']['within']==90
    with patch.object(cc,'bounded_ping',side_effect=lambda host,cancel,emit:([20]*10)):
        app.start_lab_ping('Before');pump(.5);assert app.lab_net['Before']['avg']==20
    with patch.object(cc,'bounded_ping',side_effect=lambda host,cancel,emit:([15]*10)):
        app.start_lab_ping('After');pump(.5);assert '−' not in app.lab_net_result.cget('text');assert '-5.0 ms' in app.lab_net_result.cget('text')
    app.lab_host.set('8.8.8.8')
    with patch.object(cc,'bounded_ping',return_value=[15]*10):
        app.start_lab_ping('After');pump(.5);assert 'Different destinations' in app.lab_net_result.cget('text')
    assert not app.ui_errors,list(app.ui_errors)
    app.close();app2=cc.PerformancePersonalizationApp();app2.update();assert app2.workspace_order[1]=='MEMORY';assert 'My layout' in app2.workspace_presets;assert app2.accent_name=='Amethyst';app2.close()
    cancelled=threading.Event();cancelled.set();assert cc.bounded_ping('1.1.1.1',cancelled,lambda *x:None,probe=lambda h:20,count=2) is None
    assert cc.bounded_ping('1.1.1.1',threading.Event(),lambda *x:None,probe=lambda h:20,count=2)==[20,20]
print('29 pages, presets, persistence, widget order, pacing A/B, mocked ICMP and cancellation checks passed.')
