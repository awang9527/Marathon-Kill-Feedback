from pathlib import Path
from collections import Counter
import base64
import json
import os
import random
import re
import struct
import sys
import wave
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))
sys.path.insert(0, str(ROOT / 'mdl'))
from lupa.lua51 import LuaRuntime
from PIL import Image, ImageFont
from functools import lru_cache
import gui_assets
from v2.build import HEAVY, MARATHON, VARIANTS, VERSION, package_name


output = ROOT.parent / 'outputs'
name = 'mods/vectorlab/null_trace'
images, clips = {}, {}
prefix = 'data/' + gui_assets.ARCHIVE
variant = sys.argv[1] if __name__=='__main__' and len(sys.argv)>1 else os.environ.get('MKF_VARIANT', 'Unified')
assert variant in VARIANTS
HAS_HEAVY = variant == 'Unified' or variant in HEAVY
NORMAL_KEY = 'kill_rail' if variant == 'Unified' else 'kill'
OPTION_COUNT = 34 if variant == 'Unified' else 30
release = VERSION
folder = Path(sys.argv[2]) if __name__=='__main__' and len(sys.argv)>2 else output
with zipfile.ZipFile(folder / package_name(variant)) as package:
    assert not package.testzip()
    manifest = json.loads(package.read('manifest.json'))
    if variant in MARATHON:
        suffix = f' - {HEAVY[variant]}' if variant in HEAVY else ''
        assert manifest['Name'] == manifest['Options'][0]['Name'] == f'Marathon Kill Feedback Mod v{release}{suffix}'
        assert len(manifest['Options']) == 2
        optional = manifest['Options'][1]
        assert optional['Name'] == 'Hide Original Kill Counter' and optional['Include'] == [optional['Name']]
        assert optional['Image'] in package.namelist()
        counter = optional['Name'] + '/' + gui_assets.ARCHIVE[:-1]
        expected = {counter+number+suffix for number in ('0','1') for suffix in ('','.stream','.gpu_resources')}
        assert set(package.namelist()) == expected | {'manifest.json', 'icon.png', prefix, prefix+'.stream', prefix+'.gpu_resources'}
        for number in ('0','1'):
            block = package.read(counter+number)
            magic, groups, total = struct.unpack_from('<III',block)
            assert magic == 0xf0000011 and groups == 1 and total == (15 if number=='0' else 1)
            assert not package.read(counter+number+'.stream')
            for index in range(total):
                assert struct.unpack_from('<Q',block,72+groups*32+80*index+8)[0] != gui_assets.LUA_TYPE
        print('Optional counter: 2 complete patch groups, no BF scripts or hit marker override')
    else:
        assert variant in manifest['Name'] and f'v{release}' in manifest['Name']
    assert manifest['Guid'] == VARIANTS[variant][0]
    assert manifest['Options'][0]['Include'] == ['data']
    assert package.read(manifest['IconPath']).startswith(b'\x89PNG')
    patch = package.read(prefix)
    graphics = package.read(prefix+'.gpu_resources')
    assert package.read(prefix+'.stream') == b''

magic, groups, total = struct.unpack_from('<III',patch)
assert (magic, groups, total) == (0xf0000011, 3, 39)
assert struct.unpack_from('<Q', patch, 32)[0] == len(patch)
rows = {}
for index in range(total):
    ident, kind, addr, stream, offset, other1, other2, size, stream_size, gsize, align, galign, order = struct.unpack_from('<7Q6I',patch,72+groups*32+80*index)
    assert addr%align == offset%galign == 0 and order==index and ident not in rows
    assert addr+size <= len(patch) and offset+gsize <= len(graphics) and stream_size==0
    rows[ident] = kind, patch[addr:addr+size], graphics[offset:offset+gsize]

kind, body, unused = rows[gui_assets.resource_hash(name)]
assert kind == gui_assets.LUA_TYPE and struct.unpack_from('<II',body)==(len(body)-8,2)
script = body[8:].decode('utf-8')
assert script.startswith('-- HD2-Addon: '+name+'\n') and 'require(' not in script
for file in (ROOT / 'v2/img').glob('*.png'):
    key = name+'/img/'+file.stem
    kind, material, unused = rows[gui_assets.resource_hash(key)]
    assert kind == gui_assets.MATERIAL_TYPE
    texture_id = struct.unpack_from('<Q',material,0x8c)[0]
    assert texture_id==gui_assets.resource_hash(key+'/tex')
    kind, texture, pixels = rows[texture_id]
    assert kind == gui_assets.TEXTURE_TYPE and texture[192:196]==b'DDS '
    height, width = struct.unpack_from('<II', texture, 204)
    decoded = Image.frombytes('RGBA',(width,height),pixels[:width*height*4])
    assert decoded.tobytes() == Image.open(file).tobytes()
    images[key] = decoded.getchannel('A')


@lru_cache(None)
def fontface(size):
    return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)


@lru_cache(None)
def width(word, size):
    return fontface(size).getlength(word)


class Canvas:
    def __init__(self, sim, layer):
        self.sim, self.layer = sim, layer
        self.calls, self.pending = [], []
        self.structure = ()
        self.drawn = self.destroyed = False
        self.stats = Counter()

    def begin(self, panel):
        assert not self.destroyed
        self.stats['begin'] += 1
        self.pending = []

    def commit(self, calls):
        structure = tuple(call[:-1] if call[0] in ('image', 'text') else call[0] for call in calls)
        if structure != self.structure:
            for canvas in self.sim.canvases:
                if not canvas.destroyed and (canvas is self or canvas.layer > self.layer):
                    self.sim.dirty_canvases.add(canvas)
        self.structure, self.calls, self.drawn = structure, calls, bool(calls)

    def finish(self, panel):
        self.stats['finish'] += 1
        self.stats['primitives'] += len(self.pending)
        self.commit(self.pending)

    def clear(self, panel):
        self.stats['clear'] += 1
        self.commit([])

    def destroy(self, panel):
        self.clear(panel)
        self.destroyed = True
        self.sim.destroyed = all(canvas.destroyed for canvas in self.sim.canvases)

    def measure(self, panel, word, size):
        self.stats['measure'] += 1
        return width(word, size)


class Sim:
    @property
    def calls(self):
        return [call for canvas in self.canvases for call in canvas.calls]

    def __init__(self, saved=None, menu_limit=40):
        self.saved = dict(saved or {})
        self.changing = False
        self.runtime = LuaRuntime(unpack_returned_tuples=True,register_eval=False,register_builtins=False)
        self.env = self.runtime.globals()
        self.events, self.canvases, self.tones, self.options = {}, [], [], {}
        self.pitches = []
        self.dirty_canvases = set()
        self.sound_keys = []
        self.previews = []
        self.stopped_roles = []
        self.online, self.released, self.destroyed = True, False, False
        self.width = 1920
        self.available = True
        self.font = True
        table = self.runtime.table

        def subscribe(kind, callback, opts):
            assert opts.owner == name and kind not in self.events
            self.events[kind] = callback
            return table(unsubscribe=lambda panel: self.events.pop(kind,None))

        def register(key, spec):
            if len(spec.mod) > menu_limit:
                return False, 'invalid mod name'
            self.options[key] = spec
            return True

        def bind(key, callback):
            self.options[key].change = callback
            return True

        def set_option(key, value):
            assert not self.changing and key in self.options
            self.saved[key] = value
            self.changing = True
            try:
                self.options[key].change(value)
            finally:
                self.changing = False
            return True

        def store(owner, key, content):
            assert owner == name
            raw = base64.b64decode(content,validate=True)
            folder = ROOT / 'v2/audio'
            if key == 'kill_rail':
                path = ROOT / 'audition-stems/Pulse/03-Rail.wav'
            elif key in ('kill_heavy', 'kill_heavy_l'):
                edition = 'L' if key == 'kill_heavy_l' else HEAVY.get(variant, 'K')
                path = ROOT / 'audition-stems/Resolve' / f'{edition}.wav'
            elif key == 'kill':
                path = folder / 'presence' / ('OriginalA' if variant in MARATHON else variant) / 'kill_elite.wav'
            else:
                path = folder / (key+'.wav')
            with wave.open(str(path),'rb') as source:
                assert raw == source.readframes(source.getnframes())
            clips[key] = raw
            return True

        def define(owner, fmt):
            return struct.unpack('<HHIIHHH',base64.b64decode(fmt)) == (1,1,44100,88200,2,16,0)

        def play(owner, key, opts):
            if opts.pitch is not None:
                assert self.audio.api >= 2 and .5 <= opts.pitch <= 2
            if opts.role == 'preview':
                assert opts.pitch is None
                assert owner == name and key in clips and key.startswith('kill')
                self.previews.append((key, opts.volume))
                return len(self.previews) + len(self.tones)
            assert key in clips and owner == name and opts.role == ('hit' if key == 'hit' else 'kill')
            self.sound_keys.append(key)
            self.pitches.append(opts.pitch)
            self.tones.append(('kill' if key.startswith('kill') else key, opts.volume))
            return len(self.previews) + len(self.tones)

        def stop(owner, role):
            assert owner == name and role == 'preview'
            self.stopped_roles.append(role)
            return True

        def primitive(kind):
            def capture(panel, *args):
                if kind == 'circle': args = args[:4]
                color = args[-1].color if kind=='image' else args[-1]
                rgba = tuple(color.values())
                assert len(rgba)==4 and all(0<=val<=255 for val in rgba)
                if kind=='image': assert args[0] in images
                if kind in ('rect','image'): assert args[-2]>0 and args[-3]>0
                panel.state.pending.append((kind, *args[:-1],rgba))
            return capture

        def text(panel,word,left,top,opts):
            assert self.font and opts.valign=='middle'
            panel.state.pending.append(('text',word,left,top,opts.size,opts.align,tuple(opts.color.values())))

        def canvas(opts):
            state = Canvas(self, opts.layer or 50)
            self.destroyed = False
            self.canvases.append(state)
            self.canvases.sort(key=lambda item: item.layer)
            return table(state=state, begin=state.begin, screen=lambda panel: table(w=self.width,h=1080),
                         clear=state.clear, destroy=state.destroy, finish=state.finish,
                         rect=primitive('rect'),image=primitive('image'),line=primitive('line'),
                         triangle=primitive('triangle'),circle=primitive('circle'),
                         status=lambda panel:table(font=self.font),text=text,measure=state.measure)
        wrap = self.runtime.eval('function(callback) return function(...) return callback(...) end end')
        self.data=table(ready=wrap(lambda:self.online),on=wrap(subscribe),player=lambda:table(name='绝地潜兵',is_local=True),
                        players=lambda:table(self.data.player()))
        self.audio=table(api=2,define_format=define, pool=lambda owner,roles: sum(roles.values())<=12,
                         upload=store,ready=lambda owner,key:self.available, play=play, stop=stop,
                         release=lambda owner:setattr(self,'released',True))
        self.env.HD2Data = self.data
        self.env.MDL3=table(gui=table(api=1,canvas=canvas),audio=self.audio)
        self.env.ModOptionsMenu=table(api=1,register_option=register,on_change=bind,set=set_option,
                                      get=lambda key:self.saved.get(key,self.options[key].default))
        self.mod = self.runtime.execute(script)
        self.mod.on_enable()
        self.step(0)

    def step(self,dt=1/60):
        before = len(self.sound_keys)
        self.mod.on_update(None,dt)
        for canvas in self.dirty_canvases:
            if canvas.calls:
                canvas.stats['rebuilds'] += 1
        self.dirty_canvases.clear()
        for key in self.sound_keys[before:][-1:]:
            if key.startswith('kill') and self.stamps():
                stamp = self.stamps()[-1][0]
                heavy = stamp.endswith(('heavy', 'elite', 'boss'))
                normal_key = 'kill' if self.saved.get('null_trace_02.normalSound') == 2 else NORMAL_KEY
                heavy_key = 'kill_heavy_l' if self.saved.get('null_trace_02.heavySound') == 2 else 'kill_heavy'
                assert key == (heavy_key if HAS_HEAVY and heavy else normal_key), (key, stamp)

    def emit(self,event_name,**payload):
        self.events[event_name](self.runtime.table(event=event_name,**payload))

    def kill(self, target):
        self.emit('entity_killed', local_killer=True, enemy=True, entity_id=target,display_name='虫族战士')

    def down(self, target):
        self.emit('entity_damaged', local_attacker=True, enemy=True, entity_id=target, downed=True,display_name='虫族战士')

    def hit(self):
        self.emit('entity_damaged', local_attacker=True, enemy=True, damage=21)

    def icon_images(self):
        stamps = []
        for command in self.canvases[-1].calls if self.canvases else ():
            if command[0] == 'text':
                break
            if command[0] == 'image':
                stamps.append(command)
        return stamps

    def stamps(self):
        return [(cmd[1].split('/')[-1],cmd[4],cmd[-1][3]) for cmd in self.icon_images()]

    def words(self):
        return [cmd[1] for cmd in self.calls if cmd[0]=='text']

    def change(self, option, value):
        self.env.ModOptionsMenu.set('null_trace_02.'+option, value)


if __name__=='__main__':
    centered = {'null_trace_02.iconPosition': 1}
    sim=Sim(centered)
    assert sim.mod.name == manifest['Name'] and sim.mod.version == release
    title = f'Marathon Kill Feedback v{release}' if variant in MARATHON else f'NULL TRACE - {variant}'
    if variant in HEAVY:
        title += f' {HEAVY[variant]}'
    assert all(spec.mod == title and spec.mod_id == 'vectorlab.null_trace' for spec in sim.options.values())
    assert len(sim.events)==11 and len(sim.options)==OPTION_COUNT and len(images)==19
    expected = {'hit','down','kill'}
    if HAS_HEAVY:
        expected.add('kill_heavy')
    if variant == 'Unified':
        expected.update(('kill_rail', 'kill_heavy_l'))
    assert set(clips)==expected and len(set(clips.values())) == len(expected)
    print(variant, '39 resources, 19 pixel-exact images, audio:', sorted(clips), f'Lua 5.1 startup, {len(sim.events)} events, {OPTION_COUNT} menu bindings OK')
    reference = 'Marathon-Kill-Feedback-Mod-v0.5.3' if variant in MARATHON else f'NULL-TRACE-{variant}-v' + ('0.4.4' if variant == 'BF5-Crack' else '0.4.2')
    with zipfile.ZipFile(output / f'{reference}.zip') as previous:
        old = previous.read(prefix)
        assert all(base64.b64encode(clips[key]) in old for key in ('hit','down','kill'))
        assert previous.read(prefix+'.gpu_resources') == graphics
    print('Shared audio and graphics verified against', reference)
    sim.emit('entity_killed',local_killer=False,enemy=True)
    sim.emit('entity_killed',local_killer=True,enemy=False)
    sim.emit('entity_killed',local_killer=True,enemy=True,avatar=True)
    sim.emit('entity_damaged',local_attacker=False,enemy=True,damage=15)
    sim.step(); assert not sim.calls and not sim.tones
    sim.hit();sim.step();sim.hit();sim.step(); assert len(sim.calls)==4 and sim.tones==[('hit',26)]
    assert all(cmd[0]=='line' and cmd[1]!=cmd[3] and cmd[2]!=cmd[4] for cmd in sim.calls)
    sim.step(.41); assert not sim.calls
    sim.emit('entity_damaged',local_attacker=True,enemy=True,damage=18,zones=sim.runtime.table(sim.runtime.table(destroyed=True)))
    sim.step();assert sim.calls[-1][-1][:3]==(250,215,66)
    sim.down(1);sim.step();sim.down(1);sim.step(.22);assert sim.tones[-1]==('down',61) and sim.words().count('+10分数')==1
    sim.step(.39);assert not sim.stamps()
    sim.hit();sim.kill(1);sim.kill(1);sim.step(); assert sim.tones[-1]==('down',61)
    assert not sim.stamps()
    sim.step(.09)
    for index in range(31):
        if index: sim.step(1/30)
        assert sim.tones[-1] == ('kill',85)
        marks=sim.stamps()
        if index in [0,1,2,3,4,5,6,7,8,10,11,12,20,28,30]: print(index,marks)
        if index < 2: assert marks[-1][:2]==('hollow',120)
        if index in [2,3]: assert marks[-1][:2]==('solid',120)
        if index in [4,5]: assert marks[-1][:2]==('hollow',60)
        if index==8: assert marks[-1][:2]==('solid',30)
        if index==16: assert '+25分数' in sim.words() and '+10分数' in sim.words()
    sim.step(.05); assert not sim.stamps()
    sim.step(5.3); assert not sim.calls
    print('Timing, pulse/fade, part destruction, repeated hits, duplicate kills, down to kill and timeouts OK')
    sim.emit('mission_started');sim.tones.clear();sim.width=2560
    sim.change('burstCadence', False)
    for target in range(60): sim.kill(target)
    sim.step();sim.step(.09);assert sim.tones==[('kill',85)]
    for tick in range(24): sim.step(1/60)
    assert sim.tones==[('kill',85)]*4 and '+1500分数' in sim.words()
    assert '60 连杀' in sim.words() and '累计 +1500分数' in sim.words()
    assert next(cmd[2]+cmd[4]/2 for cmd in sim.icon_images())==1280
    sim.emit('mission_ended');sim.kill(1);sim.step(.2);assert not sim.calls and len(sim.tones)==4
    sim.emit('mission_started');sim.kill(1);sim.step();assert not sim.stamps()
    sim.step(.09);assert sim.stamps()
    sim.online=False;sim.step();assert not sim.events and not sim.calls
    sim.online=True;sim.step();assert len(sim.events)==11
    sim.change('hits',False);sim.change('down',False);sim.change('flashReduction',100);sim.change('confirmVolume',0)
    sim.tones.clear();sim.hit();sim.down(12);sim.step();assert not sim.calls and not sim.tones
    sim.kill(12);sim.step();assert sim.stamps()[-1][1]==55 and not sim.tones
    sim.change('feed',False);sim.change('receipts',False);sim.step(.15);assert not sim.words() and sim.stamps() and not sim.tones
    sim.mod.on_disable();sim.step();assert sim.destroyed and sim.released and not sim.events and not sim.calls
    sim=Sim();sim.font=False;sim.env.MDL3.audio=None;sim.kill(1);sim.step(.21);assert sim.stamps() and not sim.words() and not sim.tones
    sim.env.MDL3.gui=None;sim.env.MDL3.audio=sim.audio;sim.kill(2);sim.step(.32);sim.step(.09);assert sim.tones==[('kill',85)] and not sim.calls
    print('60 kills in one frame, ultrawide, reset/rebind, toggles, audio/GUI/font fallback, disable cleanup OK')
    sim=Sim(centered)
    sim.hit();sim.step();sim.step(1/30)
    assert max(abs(cmd[3]-960) for cmd in sim.calls if cmd[0]=='line') == 32
    def enemy(target, **fields):
        sim.emit('entity_killed',local_killer=True,enemy=True,entity_id=target,**fields)
    enemy(1,type='EACEE39FA017B495')
    enemy(2,semantic_id='enemy/v1/terminids/hunter_base')
    enemy(3,name='warrior_base')
    sim.step()
    assert not sim.stamps()
    enemy(4,entity=sim.runtime.table(type='0xeacee39fa017b495'))
    sim.step(.05); sim.step(.2)
    assert sim.stamps()[0][1]==192 and sim.stamps()[1][1]==120
    print(sim.words())
    assert set(['武斗虫 x3','消灭武斗虫 x3','追猎虫','消灭追猎虫','+75分数','+25分数']) <= set(sim.words())
    assert sim.tones.count(('kill',85))==1
    for tick in range(5): sim.step(.115)
    assert sim.tones.count(('kill',85))==4
    sim.emit('mission_started'); sim.change('cornerScale',1)
    sim.emit('entity_damaged',local_attacker=True,enemy=True,entity_id=5,downed=True,display_name='Bile Titan')
    sim.step();sim.step(1/30)
    assert sim.stamps()[0][1]==240 and sim.stamps()[1][1]==120
    sim.step(.15);assert '击倒吐酸泰坦' in sim.words() and '吐酸泰坦' in sim.words()
    sim.emit('mission_started');enemy(7,display_name='特殊目标');sim.step();assert '特殊目标' in sim.words()
    print('Reduced hit and kill corners, independent skull scale, mixed kills and down names OK')
    catalog=(ROOT/'hub.lua').read_text(encoding='utf8').split('return {["entities"]={',1)[1].split('\n',1)[0]
    names=(ROOT/'bf.lua').read_text(encoding='utf8').split('local TYPE_NAME_BY_RUNTIME = {')[1].split('\n}')[0]
    reference={f'{int(num):016X}':cn for num,cn in re.findall(r'\["(\d+)"\] = \{ en="[^"]*", zh_hans="([^"]+)"',names)}
    missing=[]
    total_enemies=0
    for key,body in re.findall(r'\["([\dA-F]{16})"\]=\{([^{}]*)\}',catalog):
        if '"kill"]=true' not in body: continue
        total_enemies+=1
        sim.tones.clear()
        row=dict(re.findall(r'\["(\w+)"\]="([^"]*)"',body))
        sim.emit('mission_started')
        enemy(1,type=key,semantic_id=row['id'],display_name=row.get('display'),name=row.get('name'),faction=row.get('faction'))
        sim.step(); sim.step(.2)
        assert sim.tones == [('kill', 85)], (key, sim.tones)
        result=sim.words()[1]
        if key in ('52018DEB9AB6827E', 'B056F8FC74ABA02D'):
            assert result == '击杀确认' and sim.words().count(result) == 2, (key,sim.words())
        else:
            assert re.search('[一-鿿]',result) and '消灭'+result in sim.words(), (key,sim.words())
        if key in reference: assert result==reference[key],(key,result,reference[key])
        if result=='击杀确认': missing.append(key)
        if row['id'].startswith('enemy/v1/'):
            sim.emit('mission_started');enemy(1,semantic_id=row['id']);sim.step()
            assert result in sim.words(),(row['id'],result,sim.words())
    print('Hub enemy IDs:',total_enemies,'unresolved:',missing)
    assert total_enemies==129 and missing==['52018DEB9AB6827E','B056F8FC74ABA02D']
    examples = [('warrior_base', '', 25), ('warrior_big', 'medium', 50), ('shrieker', 'air', 75),
                ('charger', 'heavy', 100), ('strider', 'elite', 250), ('hive_lord', 'boss', 1000)]
    for leaf, tier, points in examples:
        sim.tones.clear()
        sim.emit('mission_started');enemy(1,semantic_id='enemy/v1/terminids/'+leaf);sim.step()
        assert not sim.tones
        assert not sim.stamps()
        assert any(cmd[0]=='image' and cmd[1].endswith('/solid'+tier) and cmd[4]==18 for cmd in sim.calls)
        sim.step(.089);assert not sim.tones and not sim.stamps()
        sim.step(.001);assert sim.tones==[('kill',85)], (leaf,sim.tones)
        assert sim.stamps()[-1][0]=='hollow'+tier, (leaf,sim.stamps())
        sim.step(.08)
        assert sim.stamps()[-1][0]=='solid'+tier and f'+{points}分数' in sim.words()
        assert not any('连杀' in word for word in sim.words())
    sim.emit('mission_started')
    sim.tones.clear()
    sim.change('rollXp',False)
    for target,(leaf,tier,points) in enumerate(reversed(examples),1):
        enemy(target,name=leaf);enemy(target,name=leaf)
    sim.step();assert not sim.stamps()
    assert not sim.tones
    assert '6 连杀' in sim.words() and '累计 +1500分数' in sim.words()
    for index, (leaf,tier,points) in enumerate(reversed(examples)):
        if index:
            sim.step(.09);assert sim.stamps()[-1][1]<120
            sim.step(.025)
        else:
            sim.step(.09)
        assert sim.tones==[('kill',85)]*(index+1)
        assert sim.stamps()[-1][:2]==('hollow'+tier,120), (leaf,sim.stamps())
    assert sim.tones==[('kill',85)]*6
    sim.step(2.175);sim.down(12);sim.step(.05)
    assert '6 连杀' in sim.words() and '累计 +1500分数' in sim.words()
    enemy(12,name='charger');sim.step(.05);sim.step(.2)
    assert '7 连杀' in sim.words() and '累计 +1600分数' in sim.words()
    sim.step(2.81);assert not any('连杀' in word for word in sim.words())
    sim.change('streakWindow',1);enemy(13,name='warrior_base');sim.step()
    enemy(14,name='strider');sim.step(.06)
    assert not sim.stamps() and '累计 +275分数' in sim.words()
    sim.change('receipts',False);sim.step(.03);assert not any('连杀' in word for word in sim.words())
    assert sim.stamps()[-1][0]=='hollow'
    sim.step(.12);assert sim.stamps()[-1][0]=='hollowelite'
    sim.change('receipts',True);sim.step(.77);assert '2 连杀' in sim.words()
    sim.down(15);sim.step(.05);assert '2 连杀' in sim.words()
    sim.step(.04);assert not any('连杀' in word for word in sim.words())
    sim.emit('mission_started');sim.change('flashReduction',100);enemy(16,name='hive_lord');sim.step()
    sim.step(.09);assert sim.stamps()[-1][0]=='solidboss' and not any('连杀' in word for word in sim.words())
    print('All six icon pairs, feed and scores; duplicate, mixed burst, promotion, rolling expiry, slider, down exclusion and reduced flash OK')
    sim.emit('mission_started');sim.tones.clear();sim.change('killVolume',47);sim.change('confirmVolume',80)
    sim.down(1);sim.step();enemy(1,name='warrior_base');sim.step(.02)
    enemy(2,name='strider');sim.step(.03);enemy(3,name='charger');sim.step(.05)
    assert sim.tones==[('down',47)]
    sim.step(.02);assert sim.tones==[('down',47),('kill',80)]
    enemy(4,name='hive_lord');sim.step(.02);sim.emit('mission_started');sim.step(.15)
    assert len(sim.tones)==2
    print('Shared buffered confirmation, volume, mission reset OK')
    sim = Sim({'null_trace_02.killVolume':0})
    sim.kill(1);sim.step();sim.step(.10);assert not sim.tones
    sim = Sim({'null_trace_02.killVolume':61})
    sim.change('confirmDelay',0);sim.kill(1);sim.step();assert sim.tones==[('kill',85)]
    sim.kill(2);sim.step(.07);assert len(sim.tones)==1
    sim.step(.045);assert len(sim.tones)==2
    sim.change('confirmDelay',150);sim.kill(3);sim.step(.15);sim.step(.149);assert len(sim.tones)==2
    sim.step(.001);assert len(sim.tones)==3
    sim.kill(4);sim.step();sim.change('confirmVolume',0);sim.change('confirmVolume',80);sim.step(.15)
    sim.kill(5);sim.step();sim.step(.65);assert len(sim.tones)==3
    sim.kill(6);sim.step();sim.emit('mission_ended');sim.step(.15);assert len(sim.tones)==3
    for fps in (30,60,90,120,144):
        sim = Sim()
        sim.kill(1);sim.step(1/fps);assert not sim.stamps() and not sim.tones
        for frame in range(1, fps):
            sim.step(1/fps)
            assert bool(sim.stamps()) == bool(sim.tones)
            if sim.tones: break
        assert .09-1e-9 <= frame/fps < .09+1/fps and sim.tones==[('kill',85)]
        print(f'{fps} FPS: sound and icon together at {1000*frame/fps:.1f} ms')
    print('Saved volume, mute, zero and custom delays, 115 ms retrigger, pause and mission-end expiry OK')

    for fps in (30,60,90,120,144):
        sim = Sim()
        sim.change('burstCadence',False)
        sim.change('feed',False);sim.change('receipts',False)
        for target in range(1,61):
            sim.kill(target);sim.kill(target)
        sim.step(1/fps)
        frames, pulses = [], []
        full = False
        for frame in range(1,10*fps):
            sim.step(1/fps)
            marks = sim.stamps()
            expanded = bool(marks and marks[-1][1] == 45)
            if expanded and not full: pulses.append(frame)
            full = expanded
            if len(sim.tones) > len(frames): frames.append(frame)
        assert pulses == frames, (fps,pulses,frames)
        assert sim.tones == [('kill',85)]*60 and len(frames) == 60
        assert all((after-before)/fps >= .115-1e-9 for before,after in zip(frames,frames[1:]))
        print(f'{fps} FPS: 60 kills plus duplicates, 60 matched icon/audio pulses in {frames[-1]/fps:.3f}s')

        sim = Sim()
        for target in range(1,61):
            sim.kill(target);sim.kill(target)
        sim.step(1/fps)
        assert '60 连杀' in sim.words() and 'NULL EVENT' in sim.words()
        frames = []
        for frame in range(1, 2*fps):
            sim.step(1/fps)
            if len(sim.tones) > len(frames): frames.append(frame)
            if len(sim.tones) == 15: break
        assert len(frames) == 15 and sim.pitches[-1] == .90
        assert (frames[-1]-frames[0])/fps <= 1.4
        assert all((after-before)/fps >= .060-1e-9 for before,after in zip(frames,frames[1:]))
        for _ in range(fps): sim.step(1/fps)
        assert sim.tones == [('kill',85)]*15
        print(f'{fps} FPS: 60 kills plus duplicates, 15 capped pulses in {frame/fps:.3f}s')

    sim = Sim(centered)
    for target in range(1,5): sim.kill(target)
    sim.step();sim.available=False;sim.step(.1);assert not sim.tones and not sim.stamps()
    sim.available=True;sim.step(.04);assert sim.tones==[('kill',85)] and sim.stamps()[-1][1]==120
    normal_play = sim.audio.play
    sim.audio.play = lambda *args: False
    sim.step(.115);assert len(sim.tones)==1 and sim.stamps()[-1][1]<120
    sim.audio.play = normal_play
    sim.step(.02);assert len(sim.tones)==2 and sim.stamps()[-1][1]==120
    sim.change('confirmVolume',0);sim.change('confirmVolume',85)
    sim.step(.2);assert len(sim.tones)==2 and sim.stamps()[-1][1]==120
    print('Audio not ready and temporary play refusal retried; mute cancelled remainder OK')

    sim = Sim(centered)
    table = sim.runtime.table
    sim.change('rollXp',False)

    def start(mission=1):
        sim.emit('mission_started',mission=mission)
        sim.tones.clear()
        sim.step(.01)

    def credit(kills, total, frame, **fields):
        fields.setdefault('local_player', True)
        sim.emit('player_kill_credited', kills=kills, total=total, frame=frame, **fields)

    def check(count, score):
        words = sim.words()
        assert f'{count} 连杀' in words and f'累计 +{score}分数' in words, (count,score,words)

    def damage_charger(target, body, **fields):
        zones = table(table(name='abdomen', before=120, after=0, destroyed=True))
        sim.emit('entity_damaged', entity_id=target, local_attacker=True, enemy=True,
                 name=body, damage=120, zones=zones, **fields)

    start()
    credit(3,3,1);sim.step();check(3,75)
    sim.emit('entity_killed',entity_id=1,name='strider',enemy=True,local_killer=True)
    sim.step(.09);assert sim.stamps()[-1][:2]==('hollowelite',120)
    sim.emit('entity_killed',entity_id=2,name='charger',enemy=True,local_killer=True)
    sim.step(.08);assert len(sim.tones)==1 and sim.stamps()[-1][1]<120
    sim.step(.035);assert sim.stamps()[-1][:2]==('hollowheavy',120)
    sim.step(.115);assert sim.stamps()[-1][:2]==('hollow',120)
    sim.emit('entity_killed',entity_id=3,name='hive_lord',enemy=True,local_killer=True)
    sim.step(.08);assert sim.stamps()[-1][:2]==('solidboss',120)
    sim.step(.2);check(3,1350);assert sim.tones==[('kill',85)]*3
    print('Late identification updates pending and active tiers without extra pulses OK')

    for body in ('charger', 'charger_bull', 'charger_acid', 'charger_burrower', 'charger_tier2'):
        start()
        damage_charger(7,body,health=0,downed=True)
        sim.step()
        assert not sim.words() and not sim.stamps() and sim.tones == [('hit',26)], (body,sim.words(),sim.tones)
        assert sim.calls[-1][-1][:3] == (250,215,66)
        sim.step(.25)
        assert not sim.words() and not sim.stamps()
        sim.step(4.5)
        for channel in ('entity_died','entity_killed'):
            sim.emit(channel, entity_id=7, name=body, local_killer=True, enemy=True, observed='dead_state')
        sim.emit('kill_attributed', victim_id=7, victim_name=body, local_killer=True, enemy=True)
        credit(1,1,50)
        sim.step();sim.step(.1)
        assert sim.words().count('+100分数') == 1 and sim.tones == [('hit',26),('kill',85)]
        assert not any('连杀' in word for word in sim.words())
    print('Charger abdomen down: hit only; delayed bleed-out, credit and three death callbacks count once OK')

    for health in (0, 210):
        start()
        damage_charger(7,'charger',health=health,downed=False,entity=table(is_valid=lambda handle:False))
        credit(1,1,1)
        sim.step()
        assert '强袭虫' not in sim.words() and '击杀确认' in sim.words(), sim.words()
        sim.emit('entity_killed',entity_id=8,local_killer=True,enemy=True,name='warrior_base')
        sim.step(.12)
        assert '武斗虫' in sim.words() and '强袭虫' not in sim.words()
        sim.emit('entity_died',entity_id=7,local_killer=True,enemy=True,name='charger',observed='corpse')
        credit(1,2,2)
        sim.step(.15);sim.step(.1);check(2,125)
        assert sim.tones == [('kill',85),('kill',85)]
    print('Charger zero health and invalid handles do not consume unrelated credits OK')

    start()
    damage_charger(7,'charger',health=0,downed=True)
    sim.emit('entity_killed',entity_id=7,local_killer=True,enemy=True,type='1A7FCDFF98C664B0')
    sim.step();sim.step(.1)
    assert sim.tones == [('kill',85)] and '消灭强袭虫' in sim.words() and '+10分数' not in sim.words()
    print('Charger part and true kill in same frame OK')

    start()
    credit(9,183,50,local_player=True,unattributed=2,sources=table(table(name='orbital',kills=4),table(name='sentry',kills=3)))
    sim.step();check(9,225)
    credit(9,183,50);credit(9,183,51);credit(3,162,47);sim.step(.10);check(9,225)
    assert '击杀确认 x9' in sim.words() and sim.tones==[('kill',85)]
    credit(4,187,52,unattributed=4);sim.step(.05);check(13,325)
    assert '击杀确认 x13' in sim.words()
    sim.emit('kill_attributed',victim_id=4,victim_type='9E2E17F2CCCCAFDD',enemy=True,local_killer=True)
    sim.step(.06);check(13,550)
    assert '击杀确认 x12' in sim.words() and '吐酸泰坦' in sim.words()
    sim.step(.04);assert sim.tones==[('kill',85),('kill',85)]
    for tick in range(12): sim.step(.115)
    assert sim.tones==[('kill',85)]*13
    sim.step(1.515);check(13,550)
    sim.step(.01);assert not any('连杀' in word for word in sim.words())
    print('Bulk personal credits, duplicate totals, disordered frames, late elite correction and unchanged streak expiry OK')

    start()
    for target in range(1,7):
        for event in ('entity_killed','entity_died'):
            sim.emit(event,entity_id=target,local_killer=True,enemy=True,name='warrior_base')
        sim.emit('kill_attributed',victim_id=target,victim_name='warrior_base',enemy=True,local_killer=True)
    sim.step();check(6,150)
    credit(2,50,10);sim.step(.11);check(6,150)
    credit(7,57,12);sim.step(.11);check(9,225)
    sim.emit('entity_died',entity_id=10,enemy=True,killer=table(is_local=True),name='spawner')
    sim.emit('kill_attributed',victim_id=10,victim_name='Factory Strider',local_killer=True,enemy=True)
    sim.step(.13);check(9,450)
    sim.step(.8);enemy(10,name='spawner');sim.step(.22);check(9,450)
    sim.emit('entity_spawned',entity_id=10,enemy=True,name='strider')
    sim.emit('entity_killed',entity_id=10,local_killer=True,enemy=True)
    sim.step();check(10,700)
    print('Three event channels per victim, partial credit batches, late native confirmation, respawned ID OK')

    start()
    position = lambda horizontal: table(x=horizontal,y=5,z=10)
    for target, body in enumerate(('strider','warrior_base','charger','spawner'),1):
        sim.emit('entity_died',entity_id=target,enemy=True,local_killer=False,name=body,position=position(target*3))
    sim.emit('entity_died',entity_id=5,enemy=True,local_killer=False,killer_peer='OTHER',name='hive_lord',position=position(0))
    sim.emit('entity_died',entity_id=6,enemy=True,local_killer=False,name='hive_lord',position=position(65))
    sim.emit('explosion',local_player=True,name='throwable/g60_antitank_seeker/detonation',position=position(0))
    sim.step();assert not sim.stamps() and not sim.tones
    credit(4,4,70,unattributed=4);sim.step();check(4,625)
    sim.step(.1);assert sim.tones==[('kill',85)] and '吐酸泰坦' in sim.words() and '移动工厂' in sim.words()
    for target in range(1,5): enemy(target,name='warrior_base')
    sim.step(.11);check(4,625)
    credit(3,7,71);sim.step(.1);check(7,700)
    assert '霸王虫' not in sim.words()
    for tick in range(8): sim.step(.115)
    assert sim.tones==[('kill',85)]*7
    print('G-60 multi-kill with four unowned deaths, late duplicates, foreign and distant victims OK')

    start()
    sim.emit('entity_killed',entity_id=1,enemy=False,kind='enemy',type='DCF8E74212FBEE3B',local_killer=True)
    sim.emit('entity_killed',entity_id=2,enemy=False,kind='enemy',type='672F7DA17F3BA34A',name='impaler_tentacle',local_killer=True)
    sim.emit('entity_killed',entity_id=3,enemy=False,kind='enemy',name='big_walker_turret_cannon',local_killer=True)
    sim.emit('entity_killed',entity_id=4,enemy=True,kind='structure',name='spawner',local_killer=True)
    sim.emit('entity_killed',entity_id=5,enemy=True,avatar=True,local_killer=True,name='strider')
    sim.emit('kill_attributed',victim=table(id=6,type='965EAE5A51ACDD4A',enemy=True),local_killer=True)
    sim.emit('entity_died',entity_id=7,enemy=False,type='F22D027B37BEEBAA',local_killer=True)
    sim.step();check(3,600)
    assert all(label in sim.words() for label in ['穿刺虫','猎杀器','利维坦'])
    sim.step(.15);assert sim.tones==[('kill',85)]
    print('Known bodies with missing/bad enemy flags, nested victim and component exclusions OK')

    start()
    sim.change('hits',False);sim.change('down',False)
    sim.emit('entity_damaged',entity_id=11,local_attacker=True,enemy=True,health=12,name='strider')
    sim.emit('entity_damaged',entity_id=12,local_attacker=True,enemy=True,health=0,name='charger',downed=True)
    sim.emit('entity_damaged',entity_id=13,local_attacker=True,enemy=True,health=4,name='spawner',entity=table(is_valid=lambda handle:False))
    sim.step();assert not sim.stamps()
    sim.emit('entity_died',entity_id=11,enemy=True,local_killer=False)
    credit(2,44,123);sim.step();check(2,500)
    sim.down(12);sim.step(.1);check(2,500)
    assert '强袭虫' not in sim.words()
    start(2)
    credit(2,46,130,mission=1);credit(15,47,131,local_player=False);credit(50,65,132,player=table(is_local=False))
    sim.emit('entity_killed',mission=1,entity_id=9,local_killer=True,enemy=True)
    sim.emit('mission_ended',mission=1);sim.step(.1);assert not sim.words()
    credit(2,2,1,mission=2);sim.step();check(2,50)
    sim.emit('mission_ended',mission=2);credit(10,12,2,mission=2);sim.step(.2);assert not sim.words() and not sim.tones
    print('Last local hit plus confirmed death or vanished handle, down-only exclusion and mission isolation OK')

    sim.data.player=lambda:table(peer='PERSONAL',name='绝地潜兵')
    sim.emit('mission_started',mission=3)
    sim.emit('entity_died',killer_peer='PERSONAL',local_killer=False,unit_id=50,enemy=True,name='strider')
    sim.emit('entity_killed',killer_peer='PERSONAL',local_killer=False,unit_id=50,enemy=True,name='strider')
    credit(2,120,80);sim.step();check(2,275)
    credit(2,126,82);sim.step(.15);check(8,425)
    credit(4,124,81);credit(2,126,83);sim.step(.1);check(8,425)
    credit(2,2,90);sim.step(.1);check(10,475)
    print('First-frame local peer, unit-only ID, skipped stats, delayed replay and reset baseline OK')

    rng = random.Random(1843)
    total = 0
    for mission in range(1,9):
        start(mission)
        index, points, due = 0, 0, {}
        for tick in range(110):
            if tick < 96 and tick%3 == 0:
                count = rng.randint(1,11)
                due.setdefault(tick+rng.randint(0,2),[]).append(('player_kill_credited',dict(local_player=True,total=index+count,kills=count,frame=tick+1)))
                for part in range(count):
                    index += 1
                    total += 1
                    points += 25
                    if rng.random() < .35: continue
                    unit, score = rng.choice([('strider',250),('warrior_base',25),('charger',100),('hive_lord',1000)])
                    points += score - 25
                    delay = tick+rng.randint(0,5)
                    for event in ('entity_killed','entity_died'):
                        due.setdefault(delay,[]).append((event,dict(entity_id=index,name=unit,local_killer=True,enemy=True)))
                    due.setdefault(delay+rng.randint(0,2),[]).append(('kill_attributed',dict(victim_id=index,victim_name=unit,local_killer=True,enemy=True)))
            batch = due.pop(tick,[])
            rng.shuffle(batch)
            for event, fields in batch: sim.emit(event,mission=mission,**fields)
            sim.step(.032)
        check(index,points)
    print(variant,'8 missions, randomized bursts, missing victims and out-of-order callbacks:',total,'kills OK')
