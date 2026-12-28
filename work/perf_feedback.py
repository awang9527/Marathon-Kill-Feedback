from collections import Counter
import json
import struct
from zipfile import ZipFile

import sim02


def previous_script(version):
    current = sim02.package_name(sim02.variant)
    baseline = sim02.variant
    previous = sim02.package_name(baseline).replace(sim02.release, version)
    with ZipFile(sim02.output / previous) as package:
        assert package.testzip() is None
        manifest = json.loads(package.read('manifest.json'))
        assert manifest['Guid'] == sim02.VARIANTS[baseline][0]
        with ZipFile(sim02.output / current) as release:
            assert set(package.namelist()) == set(release.namelist())
            for path in package.namelist():
                if path not in ('manifest.json', sim02.prefix):
                    assert package.read(path) == release.read(path), path
        patch = package.read(sim02.prefix)
    groups, total = struct.unpack_from('<II', patch, 4)
    for index in range(total):
        entry = struct.unpack_from('<7Q6I', patch, 72 + groups*32 + 80*index)
        if entry[0] == sim02.gui_assets.resource_hash(sim02.name):
            assert entry[1] == sim02.gui_assets.LUA_TYPE
            return patch[entry[2]+8:entry[2]+entry[7]].decode('utf-8')
    raise AssertionError('Missing addon')


def events(sim, case, frame, rate):
    if case == 'idle':
        return
    if case == 'single':
        if frame == 0:
            sim.kill(1)
    elif case == 'battle':
        if frame % max(1, rate//10) == 0 and frame < 5*rate:
            sim.hit()
        if frame % (rate//2) == 0 and frame < 5*rate:
            enemy = ('warrior_base', 'charger', 'bile_titan')[frame//(rate//2) % 3]
            sim.emit('entity_killed', entity_id=frame+1, enemy=True, local_killer=True, name=enemy)
    elif case == 'stack':
        if frame == 0:
            for target in range(1, 31):
                sim.kill(target)
    elif case == 'changes':
        if frame == 0:
            sim.kill(1)
        if frame == rate*2:
            sim.emit('kill_attributed', victim_id=1, victim_name='warrior_base', enemy=True,
                     local_killer=True, means=sim.runtime.table(kind='sentry', confidence='owner',
                     name='A/MG-43 Machine Gun Sentry MK2'))
        if frame == rate*2+3:
            sim.width = 2560
        if frame in (rate*2+8, rate*2+15):
            sim.font = not sim.font
        if frame == rate*3:
            sim.change('feedHeight', 550)
            sim.change('receiptHeight', 870)
        if frame == rate*4:
            sim.change('sources', False)
        if frame == rate*4+5:
            sim.emit('mission_ended')
        if frame == rate*5:
            sim.emit('mission_started')
            sim.down(4)
    else:
        raise ValueError(case)


def replay(script, case, rate):
    saved = sim02.script
    try:
        sim02.script = script
        sim = sim02.Sim({'null_trace_02.iconPosition': 1, 'null_trace_02.normalSound': 2,
                         'null_trace_02.streakPitch': False, 'null_trace_02.burstCadence': False}, menu_limit=80)
    finally:
        sim02.script = saved
    if case == 'stack':
        sim.change('iconPosition', 2)
        sim.emit('mission_started')
    trace = []
    for frame in range(rate*10):
        events(sim, case, frame, rate)
        start = len(sim.tones)
        sim.step(1/rate)
        trace.append((Counter(sim.calls), tuple(sim.sound_keys[start:]), tuple(sim.tones[start:]),
                      tuple(sim.pitches[start:])))
    stats = sum((canvas.stats for canvas in sim.canvases), Counter())
    stats['kills'] = sum(key.startswith('kill') for key in sim.sound_keys)
    assert stats['kills'] == {'idle': 0, 'single': 1, 'battle': 10, 'stack': 30, 'changes': 1}[case]
    return stats, trace


if __name__ == '__main__':
    sources = {'0.6.1': previous_script('0.6.1').replace('经验值', '分数').replace(' XP', ' PTS')}
    sources[sim02.release] = sim02.script
    print(sim02.variant, 'version fps case measure finish primitives rebuilds kills')
    for rate in (60, 120):
        for case in ('idle', 'single', 'battle', 'stack', 'changes'):
            reference = None
            for version, script in sources.items():
                stats, trace = replay(script, case, rate)
                print(version, rate, case, *(stats[key] for key in ('measure','finish','primitives','rebuilds','kills')))
                if reference is None:
                    reference = trace
                else:
                    for frame, (expected, actual) in enumerate(zip(reference, trace)):
                        assert expected == actual, (version, rate, case, frame, expected, actual)
    print('Retained primitives (ignoring layer order), sounds, volumes and timing matched frame by frame.')
