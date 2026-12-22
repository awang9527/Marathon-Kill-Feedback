import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parent
TOOLS = {
    'audio_assets.py': 'ad01789790adf023409b81a1c9ad48e95fa1431545a0cfb0a098315e5bdccdf4',
    'gui_assets.py': '263912f45ae58f26cfe2c156eeeb54884d1d3b14aef96323239122aa1d42a2f5',
}


VARIANTS = {
    'Restore': ('842fcbee-bf77-4609-9307-863fce57ea29', '实机原声修复版'),
    'Prism': ('c6235f34-c751-4375-b979-b3494a33b911', '电子合成版'),
    'Unified': ('439ba55c-7391-4b00-b13a-fe64ef3a876d', '双音效选择版'),
    'HeavyK': ('81d60c82-bbe3-48a1-abd8-8adca746c30d', '荣誉勋章'),
    'HeavyL': ('6ecab498-a96b-4f92-ba17-aa1a5a51acf8', '赏金兑现'),
    'BF5-Crack': ('9c83aa81-ebef-4f10-b884-f77742fa1966', '马拉松 × 战地5 爆裂版'),
}
HEAVY = {'HeavyK': 'K', 'HeavyL': 'L'}
MARATHON = {'Unified', *HEAVY}
TIERS = ('', 'medium', 'air', 'heavy', 'elite', 'boss')


VERSION = '0.8.0'
COUNTER_OPTION = 'Hide Original Kill Counter'
COUNTER_FILES = {
    'patch_0': 'f04b0eb86e9e8888b54ebad263087188ce0272bb100c73397abcd1b6f2db852d',
    'patch_0.gpu_resources': None,
    'patch_0.stream': None,
    'patch_1': '494dc10903cf0ada9e15334fd6e67ef1141edd6dd848d07e46701113ad012b1b',
    'patch_1.gpu_resources': '050b38993bbc948b1561f1315f4eeaea7c5cd8db9582900c3c77c75aba832424',
    'patch_1.stream': None,
}


def counter_files(reference):
    files = {}
    with ZipFile(reference) as archive:
        for suffix, digest in COUNTER_FILES.items():
            path = f'{COUNTER_OPTION}/9ba626afa44a3aa3.{suffix}'
            data = archive.read(path)
            if (hashlib.sha256(data).hexdigest() if data else None) != digest:
                raise ValueError(f'BF 2.6.0 击杀计数器资源不匹配：{path}')
            files[path] = data
    return files


def package_name(variant):
    if variant in MARATHON:
        suffix = f'-Heavy-{HEAVY[variant]}' if variant in HEAVY else ''
        return f'Marathon-Kill-Feedback-Mod-v{VERSION}{suffix}.zip'
    return f'NULL-TRACE-{variant}-v{VERSION}.zip'


def build(tools, output, variant, reference):
    for filename, expected in TOOLS.items():
        path = tools / filename
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'请指定原版 MDL3 3.6.0-dev.1 预览包内的 For Modder 目录：{path} 不存在或版本不符。')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(tools))
    import audio_assets
    import gui_assets

    clips = [ROOT / 'audio' / f'{key}.wav' for key in ('hit', 'down')]
    with TemporaryDirectory(dir=ROOT) as temp:
        normal = 'OriginalA' if variant in MARATHON else variant
        stems = ROOT.parent / 'audition-stems'
        cues = {'kill': ROOT / 'audio' / 'presence' / normal / 'kill_elite.wav'}
        if variant == 'Unified':
            cues.update(kill_rail=stems / 'Pulse/03-Rail.wav', kill_heavy=stems / 'Resolve/K.wav',
                        kill_heavy_l=stems / 'Resolve/L.wav')
        if variant in HEAVY:
            cues['kill_heavy'] = stems / 'Resolve' / f'{HEAVY[variant]}.wav'
        for key, sample in cues.items():
            clip = Path(temp) / f'{key}.wav'
            clip.write_bytes(sample.read_bytes())
            clips.append(clip)
        bank, info = audio_assets.build_assets(clips, codec='pcm16')
    source = (ROOT / 'null_trace.lua').read_text(encoding='utf-8-sig')
    stub = "require('sounds')"
    if source.count(stub) != 1 or not bank.partition('\nreturn ')[2]:
        raise SystemExit('未找到音频嵌入位置。')
    source = source.replace(stub, bank.partition('\nreturn ')[2].strip())
    source = source.replace('@VERSION@', VERSION)
    skulls = [form + tier for tier in TIERS for form in ('hollow','solid')]
    images = [ROOT / 'img' / (name + '.png') for name in skulls + ['weapon'] + [f'flare{num}' for num in range(6)]]
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8-sig'))
    extras = counter_files(reference) if variant in MARATHON else {}
    guid, label = VARIANTS[variant]
    manifest['Guid'] = guid
    if variant in MARATHON:
        manifest['Name'] = f'Marathon Kill Feedback Mod v{VERSION}'
        menu_name = f'Marathon Kill Feedback v{VERSION}'
        if variant in HEAVY:
            manifest['Name'] += f' - {HEAVY[variant]}'
            menu_name += f' {HEAVY[variant]}'
            manifest['Description'] = f'普通击杀使用原生 A，重型、精英和首领使用 {HEAVY[variant]}「{label}」。' + manifest['Description']
        else:
            manifest['Description'] = ('在 MDL 设置中独立选择并一键试听普通击杀音效（默认 03 磁轨闭锁，可选原生 A）'
                                       '和重甲击杀音效（默认 K 荣誉勋章，可选 L 赏金兑现）。' + manifest['Description'])
        manifest['Options'][0]['Name'] = manifest['Name']
        manifest['Options'].append({
            'Name': COUNTER_OPTION,
            'Description': '可选：与主模组一起勾选，隐藏游戏原版连杀骷髅和计数，只保留马拉松击杀反馈。保留原版命中标记。取消勾选并重新部署可恢复。无需同时启用 BF 同名选项。',
            'Include': [COUNTER_OPTION],
            'Image': manifest['IconPath'],
        })
    else:
        menu_name = f'NULL TRACE - {variant}'
        manifest['Name'] = f'NULL TRACE - Marathon {variant} v{VERSION}'
        manifest['Options'][0]['Name'] = f'NULL TRACE | {variant} {label} 统一击杀音'
    for title in (menu_name, manifest['Name']):
        if len(title) > 40:
            raise ValueError(f'MDL title exceeds 40 characters: {title}')
    source = source.replace("'@MOD_NAME@'", json.dumps(manifest['Name'], ensure_ascii=False))
    source = source.replace("'@MENU_NAME@'", json.dumps(menu_name, ensure_ascii=False))
    with TemporaryDirectory(dir=ROOT) as temp:
        entry = Path(temp) / 'null_trace.lua'
        entry.write_bytes(source.encode('utf-8'))
        owner, script = gui_assets.lua_row(entry)
        rows = [script]
        for picture in images:
            rows.extend(gui_assets.picture_rows(owner, picture)[2])
        patch, gpu = gui_assets.make_archive(rows)
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, 'w', compression=ZIP_DEFLATED, compresslevel=9) as package:
        package.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
        package.write(ROOT / 'icon.png', 'icon.png')
        prefix = 'data/' + gui_assets.ARCHIVE
        package.writestr(prefix, patch)
        package.writestr(prefix + '.gpu_resources', gpu)
        package.writestr(prefix + '.stream', b'')
        for path, data in extras.items():
            package.writestr(path, data)
    print(f'{owner}: {len(rows)} resources, {info}, {len(gpu)} GPU bytes -> {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('tools', type=Path, help='MDL3.6 / For Modder')
    parser.add_argument('--out', type=Path, default=ROOT.parents[1] / 'outputs')
    parser.add_argument('--variants', nargs='+', choices=VARIANTS, default=['Unified'])
    parser.add_argument('--bf-package', type=Path, help='BF Hit And Kill Feedback 2.6.0 原始 ZIP')
    args = parser.parse_args()
    if MARATHON.intersection(args.variants) and not args.bf_package:
        parser.error('Marathon 需要 --bf-package 以添加可选的原版击杀计数器隐藏补丁')
    for variant in args.variants:
        build(args.tools.resolve(), args.out.resolve() / package_name(variant), variant, args.bf_package)
