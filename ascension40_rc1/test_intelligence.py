import os,tempfile,time,threading,json,sys
from pathlib import Path
from unittest.mock import patch
import intelligence as ia
G=ia.GIB
assert ia.choose_model([('qwen2.5:0.5b',.4*G),('gemma3:270m',.27*G),('qwen2.5:3b',1.9*G)],'Auto',8*G,3*G)=='qwen2.5:0.5b'
assert ia.choose_model([('gemma3:270m',.27*G),('qwen2.5:0.5b',.4*G)],'Instant',8*G)=='gemma3:270m'
assert ia.choose_model([('big:7b',4*G)],'Auto',1*G) is None
assert ia.choose_model([('embed:latest',.2*G)],'Auto',10*G) is None
assert 'No system evidence' in ia.messages_for('ping',[],'Instant')[0]['content']
assert 'ICMP' in ia.messages_for('ping',[],'Auto',{'cpu_percent':20})[0]['content']
assert len(ia.messages_for('fps',[{'role':'user','content':'x'*10000}],'Instant'))==2
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'chats.json';s=ia.Chats(p);r=s.new();r['messages']=[{'role':'user','content':'Hi'}];s.save();assert ia.Chats(p).rows[0]['messages']==r['messages'];s.clear();assert not p.exists()
    p.write_text('bad');s=ia.Chats(p);assert s.error
    try:s.save();raise AssertionError('corrupt history overwritten')
    except OSError:pass
# Exercise exact NDJSON and request fields with fake HTTP transport.
class Response:
    status=200
    def __init__(self):self.lines=iter([b'{"message":{"content":"Hello "},"done":false}\n',b'{"message":{"content":"world"},"done":true,"eval_count":10,"eval_duration":2000000000,"load_duration":100000000}\n'])
    def readline(self,*a):return next(self.lines,b'')
class Socket:
    def shutdown(self,*a):pass
class Conn:
    def __init__(self,host,port,timeout):assert (host,port)==('127.0.0.1',11434);self.sock=Socket()
    def connect(self):pass
    def request(self,method,path,body,headers):assert path=='/api/chat';d=json.loads(body);assert d['options']['num_ctx']==2048 and d['think']==False
    def getresponse(self):return Response()
    def close(self):pass
with patch.object(ia.http.client,'HTTPConnection',Conn):
    chunks=[];q=ia.LocalRequest();out,m=q.chat('qwen3:0.6b',[],'Instant',chunks.append);assert out=='Hello world' and m['tps']==5 and chunks==['Hello ','world'];q.stop();assert q.chat('qwen3:0.6b',[],'Instant',chunks.append)==('',{})
print('PASS: memory-aware model routing, bounded history, knowledge selection, local persistence, corrupt-history protection, local streaming payload and metrics, pre-cancel.')
if '--ui' not in sys.argv and '--capture' not in sys.argv:raise SystemExit(0)
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import command_center as cc
    app=cc.AscensionApp();app.geometry('1360x900+0+0');app.update()
    def pump(s=.2):
        end=time.monotonic()+s
        while time.monotonic()<end:app.update();time.sleep(.01)
    app.show('Assistant');pump(.4)
    if '--capture' in sys.argv:
        from PIL import ImageGrab
        ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_M5_AI.png')
    with patch.object(cc.messagebox,'askyesno',return_value=True),patch.object(cc,'discover_models',return_value=[('qwen2.5:0.5b',400000000)]):
        app.detect_models();pump(.5);assert app.ai_model.get()=='Automatic selection' and app.m5_model()=='qwen2.5:0.5b' and app.ai_btn.enabled
        app.explain_readings();assert 'rule-based' in app.chat[-1]['content'];app.new_chat();assert not app.chat
        def stream(self,model,messages,mode,emit,warm=False):
            assert model=='qwen2.5:0.5b';assert 'PC evidence' in messages[0]['content'] if not warm else not messages
            if not warm:emit('**Measured** ');time.sleep(.1);emit('answer.')
            return ('' if warm else '**Measured** answer.'),{'tps':25,'first':.08,'load':.2,'reason':'stop'}
        with patch.object(ia.LocalRequest,'chat',stream),patch.object(ia,'residency',return_value=100):
            app.set_ai_question('Why low FPS?');app.ask_ai();pump(.6);assert app.chat[-1]['content']=='**Measured** answer.';assert '25.0 tok/s' in app.ai_speed.cget('text');assert app.ai_text.tag_ranges('bold');assert 'Measured' in app.ai_text.get('1.0','end');assert len(ia.Chats(cc.BASE/'ai_chats.json').rows)>=2
            app.m5_regenerate();pump(.6);assert len(app.chat)==2;app.m5_copy();assert app.clipboard_get()=='**Measured** answer.'
            app.m5_warm();pump(.4);assert 'warmed up' in app.ai_status.cget('text') and len(app.chat)==2
        def slow(self,*args,**kw):
            while not self.cancel.wait(.01):pass
            return '',{}
        with patch.object(ia.LocalRequest,'chat',slow):
            app.set_ai_question('Stop test');app.ask_ai();pump(.12);app.stop_ai();pump(.4);assert not app.ai_running and 'Stopped' in app.chat[-1]['content']
        with patch.object(cc,'ping_once',return_value=22):
            app.m5_diagnostic('network');pump(.5);assert app.m5_diagnostics['network']['result']['avg']==22 and '22.0 ms' in app.chat[-1]['content']
        with patch.object(cc,'cpu_consumers',return_value=[(123,'test.exe',20,50)]):
            app.m5_diagnostic('processes');pump(.5);assert 'test.exe' in app.chat[-1]['content']
        app.m5_share.set(False);assert 'No system evidence' in ia.messages_for('fps',[],'Auto',None)[0]['content']
        app.new_chat();app.explain_readings();pump(.2)
        if '--capture' in sys.argv:ImageGrab.grab(bbox=(0,0,1360,900)).save('/mnt/data/ASCENSION_M5_DIAGNOSTICS.png')
    assert not app.ui_errors,list(app.ui_errors);app.close()
print('PASS: desktop connect/auto selection, no-model checks, history persistence, streamed response, formatting, copy, regenerate, warm-up, stop, approved simulated ping and process diagnostics.')
