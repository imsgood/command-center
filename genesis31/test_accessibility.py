"""Local desktop regression test. Uses temporary settings only, no Windows tuning."""
import os, tempfile, sys
with tempfile.TemporaryDirectory() as temp:
    os.environ['LOCALAPPDATA']=temp
    import command_center as cc
    app=cc.AccessibilityApp()
    app.update()
    # First-launch guide must show, then persist completion.
    deadline=__import__('time').monotonic()+1.1
    while __import__('time').monotonic()<deadline:
        app.update();__import__('time').sleep(.03)
    assert app.page=='Getting started', app.page
    app.complete_guide();assert app.access_seen and app.access_path.exists()
    # All old tools remain navigable, and new page joins the normal tool selector.
    assert len(app.pages)==27
    for name in app.pages:
        app.show(name);app.update_idletasks();assert app.page==name
    app.show('Smart boost');app.update();app.boost_click();assert app.game_mode_saved is not None
    app.boost_click();assert app.game_mode_saved is None
    # Simulated release data; no network request made.
    app.show('Getting started');app.checking_release=True;app.access_queue.put((((3,2,0),True),None));app.access_tick();assert '3.2.0' in app.release_status.cget('text')
    app.access_queue.put((None,'TimeoutError'));app.access_tick();assert 'unavailable' in app.release_status.cget('text')
    app.copy_bug_report();assert 'Version: 3.1.0' in app.clipboard_get()
    assert not app.ui_errors,list(app.ui_errors)
    app.close()
    app2=cc.AccessibilityApp();assert app2.access_seen;app2.update();app2.close()
    print('27-page navigation, guide persistence, boost, simulated updates and report copy passed.')
