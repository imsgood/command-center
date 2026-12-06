"""Desktop checks with a temporary profile and mocked local Ollama transport."""
import os,tempfile,time,json,threading,http.client
from unittest.mock import patch
with tempfile.TemporaryDirectory() as temp:
    os.environ['LOCALAPPDATA']=temp
    import command_center as cc
    app=cc.FluidityApp();app.geometry('1360x950+0+0');app.show('Assistant');app.update()
    def pump(seconds=.35):
        end=time.monotonic()+seconds
        while time.monotonic()<end:app.update();time.sleep(.02)
    app.ai_mode.toggle();pump();assert app.ai_mode.popup is not None
    lb=app.ai_mode.popup.winfo_children()[0].winfo_children()[0];lb.selection_clear(0,'end');lb.selection_set(2);lb.event_generate('<Return>');pump();assert app.ai_mode.get()=='Balanced' and app.ai_mode.popup is None
    app.open_models();pump();assert len(app.model_rows)==10
    app.model_window.destroy();app.update()
    app.ai_models=[('qwen2.5:0.5b',398000000)];app.ai_model_map={'Qwen':'qwen2.5:0.5b'};app.ai_model.config(values=['Qwen']);app.ai_model.set('Qwen');app.select_ai();app.ai_consent=True
    def fake_stream(model,messages,cancel,emit,mode,metrics):
        assert mode=='Balanced';emit('Test reply.');metrics(32.5);return 'Test reply.'
    with patch.object(cc,'ai_stream',fake_stream):
        app.set_ai_question('Hello');app.ask_ai();pump(1.1);assert not app.ai_running;assert 'Test reply.' in app.ai_text.get('1.0','end');assert '32.5' in app.ai_speed.cget('text')
    app.open_models();pump();
    with patch.object(cc.messagebox,'askyesno',return_value=True),patch.object(cc,'pull_local_model',side_effect=lambda tag,cancel,emit:(emit('downloading • 50%') or True)),patch.object(cc,'discover_models',return_value=[('gemma3:270m',292000000)]):
        app.install_model('gemma3:270m');pump(1.3);assert not app.pulling;assert ('gemma3:270m',292000000) in app.ai_models
    app.model_window.destroy();app.show('Assistant');pump();assert not app.ui_errors,list(app.ui_errors)
    app.close()
class FakeResponse:
    status=200
    def __init__(self,rows):self.rows=iter(rows)
    def readline(self,*args):return json.dumps(next(self.rows)).encode()+b'\n'
class FakeConnection:
    def __init__(self,*a,**k):pass
    def request(self,method,path,body,headers):self.path=path;self.payload=json.loads(body)
    def getresponse(self):
        if self.path=='/api/pull':return FakeResponse([{'status':'pulling','total':10,'completed':5},{'status':'success'}])
        assert self.payload['options']['num_predict']==96 and self.payload['options']['num_ctx']==1024
        return FakeResponse([{'message':{'content':'OK'}},{'done':True,'eval_count':20,'eval_duration':1000000000}])
    def close(self):pass
with patch.object(http.client,'HTTPConnection',FakeConnection):
    rates=[];parts=[];assert cc.ai_stream('qwen2.5:0.5b',[],threading.Event(),parts.append,'Instant',rates.append)=='OK';assert rates==[20.0]
    progress=[];assert cc.pull_local_model('gemma3:270m',threading.Event(),progress.append);assert '50%' in progress[0]
print('Dropdown selection, ten model entries, simulated inference, throughput and install passed.')
