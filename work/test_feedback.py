import base64
from collections import Counter
import json
import unittest
from zipfile import ZipFile

from sim02 import HAS_HEAVY, HEAVY, NORMAL_KEY, OPTION_COUNT, VARIANTS, Sim, clips, fontface, output, package_name, prefix, variant


AWARDS = {3: 'TRIPLE KILL', 5: 'OVERLOAD', 10: 'SYSTEM BREACH',
          15: 'TOTAL WIPE', 25: 'EXTINCTION', 50: 'NULL EVENT'}
SENTRY = 'A/MG-43 Machine Gun Sentry MK2'
EAGLE = 'stratagem/eagle_airstrike/payload_impact'
ORBITAL = 'Orbital Precision Strike'
GUARD_TYPE = 'B2A6FA1E4284C7E6'
GUARD_ID = 'enemy/v1/terminids/warrior_tier_2_guard'
FABRICATOR = 'F0B98FB953B13960'
WARP_SHIP = 'BAF9DBD86B22270A'
BOMB = 'stratagem/eagle_500kg_bomb/payload_impact'


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.sim = Sim()
        self.table = self.sim.runtime.table

    def kill(self, target, body='warrior_base', **fields):
        self.sim.emit('entity_killed', entity_id=target, enemy=True, local_killer=True, name=body, **fields)

    def attribute(self, target, source, kind='sentry', confidence='owner'):
        self.sim.emit('kill_attributed', victim_id=target, victim_name='warrior_base', enemy=True,
                      local_killer=True, means=self.table(kind=kind, confidence=confidence, name=source))

    def credit(self, count, *sources, missing=0):
        entries = self.table(*(self.table(name=source, kills=amount) for source, amount in sources))
        self.sim.emit('player_kill_credited', local_player=True, kills=count, sources=entries, unattributed=missing)

    def reset(self):
        self.sim.emit('mission_started')
        self.sim.tones.clear()
        self.sim.pitches.clear()
        self.sim.sound_keys.clear()
        self.sim.step(.01)
        self.assertFalse(self.sim.calls)

    def text(self, value):
        return next(call for call in self.sim.calls if call[:2] == ('text', value))

    def score(self):
        word = next(word for word in self.sim.words() if word.startswith('累计 +'))
        return int(word[4:-2])

    def sources(self):
        return [call[1] for call in self.sim.calls if call[0] == 'text' and call[-1][:3] == (96, 247, 216)]

    def lines(self):
        return [call for call in self.sim.calls if call[0] == 'line']

    def assert_icon_at(self, center_x, center_y):
        self.assertTrue(self.sim.icon_images())
        for _, key, left, top, width, height, color in self.sim.icon_images():
            self.assertAlmostEqual(left + width/2, center_x, msg=key)
            self.assertAlmostEqual(top + height/2, center_y, msg=key)

    def test_menu_title_and_fallback(self):
        sim = self.sim
        self.assertEqual(len(sim.options), OPTION_COUNT)
        self.assertEqual(len(sim.events), 11)
        self.assertIn('bughole_destroyed', sim.events)
        structures = sim.options['null_trace_02.structures']
        self.assertEqual((structures.label, structures.default), ('破坏巢穴与据点', True))
        self.assertLessEqual(len(structures.mod), 40)
        self.assertTrue(all(key.startswith('null_trace_02.') for key in sim.options))
        self.assertEqual({spec.mod_id for spec in sim.options.values()}, {'vectorlab.null_trace'})
        if HAS_HEAVY:
            title = f'Marathon Kill Feedback v{sim.mod.version}'
            if variant in HEAVY:
                title += f' {HEAVY[variant]}'
            self.assertEqual({spec.mod for spec in sim.options.values()}, {title})
            compact = Sim(menu_limit=19)
            self.assertEqual(set(compact.options), set(sim.options))
            self.assertEqual({spec.mod for spec in compact.options.values()}, {title.replace(' Kill Feedback', '')})

    def test_menu_retries_on_same_api_and_restores_config(self):
        sim = self.sim
        api = sim.env.ModOptionsMenu
        register = api.register_option
        sim.mod.on_disable()
        sim.options.clear()
        sim.saved.update({'null_trace_02.iconPosition': 2, 'null_trace_02.stackIcons': True,
                          'null_trace_02.confirmVolume': 71, 'null_trace_02.feed': False})
        messages = []
        api.register_option = lambda key, spec: (False, 'menu not ready')
        sim.mod.on_enable()
        sim.mod.on_update(self.table(log=messages.append), 0)
        self.assertEqual(len(messages), 1)
        self.assertIn('menu not ready', messages[0])
        api.register_option = register
        sim.step(1.9)
        self.assertFalse(sim.options)
        sim.step(.2)
        self.assertEqual(len(sim.options), OPTION_COUNT)
        self.assertFalse(sim.calls)
        self.kill(1)
        self.kill(2)
        sim.step(.01)
        sim.step(.1)
        sim.step(.12)
        self.assertEqual(sim.tones, [('kill', 71)] * 2)
        self.assertEqual(len(self.skulls()), 2)
        self.assertTrue(all(call[3] > 780 for call in self.skulls()))

    def test_menu_retries_only_unfinished_steps(self):
        sim = self.sim
        api = sim.env.ModOptionsMenu
        sim.mod.on_disable()
        sim.options.clear()
        calls = Counter()
        failures = {('register_option', 'hits'), ('register_option', 'feed'),
                    ('on_change', 'iconPosition'), ('get', 'confirmVolume')}

        def intercept(stage, original):
            def call(key, *args):
                pair = (stage, key.split('.')[-1])
                calls[pair] += 1
                if pair in failures and calls[pair] == 1:
                    if pair[1] == 'hits':
                        raise RuntimeError('temporary registration error')
                    return (None if stage == 'get' else False), 'not ready'
                return original(key, *args)
            return call

        for stage in ('register_option', 'on_change', 'get'):
            api[stage] = intercept(stage, api[stage])
        sim.mod.on_enable()
        sim.step(0)
        self.assertEqual(len(sim.options), OPTION_COUNT - 2)
        sim.step(2.1)
        sim.step(2.1)
        self.assertEqual(len(sim.options), OPTION_COUNT)
        self.assertEqual(len(calls), 3 * OPTION_COUNT)
        self.assertEqual({pair for pair in calls if calls[pair] == 2}, failures)
        self.assertEqual(sum(calls.values()), 3 * OPTION_COUNT + len(failures))
        sim.change('iconPosition', 1)
        sim.step()
        self.assertTrue(sim.stamps())

    def test_menu_compat_provider_and_stale_callbacks(self):
        sim = self.sim
        old_change = sim.options['null_trace_02.iconPosition'].change
        api = sim.env.ModOptionsMenu
        sim.env.ModOptionsMenu = self.table(api=1)
        sim.options.clear()
        sim.step(2.1)
        self.assertFalse(sim.options)
        sim.env.MDL3.mod_options_menu = api
        sim.step(2.1)
        self.assertEqual(len(sim.options), OPTION_COUNT)
        old_change(1)
        sim.step()
        self.assertFalse(sim.calls)
        sim.options['null_trace_02.iconPosition'].change(1)
        sim.step()
        self.assertTrue(sim.stamps())

    def test_position_menu_preview_and_reset(self):
        sim = self.sim
        spec = sim.options['null_trace_02.iconPosition']
        self.assertEqual(spec.type, 'choice')
        self.assertEqual(list(spec.choices.values()), ['准心居中', '分数下方', '自由定位'])
        self.assertEqual(spec.default, 2)
        sim.change('confirmVolume', 71)
        sim.change('receiptHeight', 830)
        sim.change('iconPosition', 3)
        sim.change('iconX', 35.5)
        sim.change('iconY', 70)
        sim.step()
        self.assert_icon_at(681.6, 756)
        self.assertFalse(sim.words() or sim.tones)
        sim.step(2)
        self.assertFalse(sim.calls)
        self.sim = sim = Sim(sim.saved)
        self.assertFalse(sim.calls or sim.tones)
        self.kill(1)
        sim.step()
        sim.step(.09)
        self.assert_icon_at(681.6, 756)
        sim.change('resetIconPosition', True)
        sim.step()
        self.assertGreater(self.skulls()[-1][3], 830)
        for option, value in [('iconPosition', 2), ('iconX', 50), ('iconY', 50),
                              ('resetIconPosition', False), ('confirmVolume', 71), ('receiptHeight', 830)]:
            self.assertEqual(sim.saved['null_trace_02.' + option], value)
        self.assertEqual(sim.tones, [('kill', 71)])
        self.sim = sim = Sim(sim.saved)
        self.assertFalse(sim.calls)
        self.kill(2)
        sim.step()
        sim.step(.09)
        self.assert_icon_at(960, 884)
        self.assertEqual(sim.tones, [('kill', 71)])

    def test_below_xp_respects_rows_and_screen(self):
        sim = self.sim
        sim.change('iconPosition', 2)
        sim.change('stackIcons', False)
        sim.change('feed', False)
        for height, scale, corner in [(660, .4, .5), (780, 1, .8), (960, 1.8, .8), (960, 1.8, 1.8)]:
            sim.change('receiptHeight', height)
            sim.change('markScale', scale)
            sim.change('cornerScale', corner)
            self.reset()
            for index, enemy in enumerate(('warrior_base', 'strider', 'hive_lord')):
                self.kill(index+1, enemy)
                sim.step(.025)
                sim.step(.09)
                self.assertEqual(len(sim.tones), index + 1)
                bottom = max(call[3] for call in sim.calls if call[0]=='text' and call[1].startswith('消灭'))
                self.assertEqual(bottom, height + index*25)
                self.assertEqual(len(sim.icon_images()), 2)
                flare, skull = sim.icon_images()
                if corner == .8:
                    self.assertAlmostEqual(flare[4]/skull[4], 2*corner)
                for _, key, left, top, width, rise, color in sim.icon_images():
                    self.assertAlmostEqual(left + width/2, sim.width/2)
                    self.assertGreater(top, bottom + 10)
                    self.assertLessEqual(top + rise, 1080)
        sim.change('receipts', False)
        sim.step()
        self.assertTrue(sim.stamps())
        self.assertFalse(any('消灭' in word for word in sim.words()))

    def skulls(self):
        return [cmd for cmd in self.sim.icon_images() if '/flare' not in cmd[1]]

    def test_no_cross_at_any_position(self):
        self.sim = sim = Sim({'null_trace_02.axes': True})
        self.assertNotIn('null_trace_02.axes', sim.options)
        sim.change('feed', False)
        sim.change('receipts', False)
        for mode, stack in [(1, True), (2, False), (2, True), (3, True)]:
            sim.change('iconPosition', mode)
            sim.change('stackIcons', stack)
            sim.change('iconX', 65)
            sim.change('iconY', 80)
            self.reset()
            sim.hit()
            for frame in range(10):
                sim.step(1/30)
                self.assertEqual(len(self.lines()), 4)
                self.assertTrue(all(line[1] != line[3] and line[2] != line[4] for line in self.lines()))
            self.reset()
            sim.down(1)
            for frame in range(15):
                sim.step(1/30)
                self.assertFalse(self.lines())
                self.assertTrue(sim.stamps())
            self.reset()
            self.kill(2)
            sim.step()
            for frame in range(30):
                sim.step(.09 if frame == 0 else 1/30)
                self.assertFalse(self.lines(), (mode, stack, frame))
                if frame in (0, 8, 16):
                    self.assertEqual(len(self.skulls()), 1)

    def test_stack_menu_preview_and_switching(self):
        sim = self.sim
        self.assertTrue(sim.options['null_trace_02.stackIcons'].default)
        sim.change('iconPosition', 1)
        sim.change('iconPosition', 2)
        sim.step()
        self.assertEqual(len(self.skulls()), 3)
        self.assertFalse(sim.words() or sim.tones or self.lines())
        sim.step(2)
        self.assertFalse(sim.calls)
        self.credit(3)
        sim.step()
        for index in range(3):
            sim.step(.115)
        self.assertEqual(len(self.skulls()), 3)
        sim.change('stackIcons', False)
        sim.step()
        self.assertEqual(len(self.skulls()), 1)
        self.assert_icon_at(960, 894)
        restored = Sim(sim.saved)
        self.assertFalse(restored.env.ModOptionsMenu.get('null_trace_02.stackIcons'))
        restored.kill(1)
        restored.kill(2)
        restored.step()
        restored.step(.09)
        restored.step(.115)
        self.assertEqual(len(restored.icon_images()), 2)
        self.assertEqual(restored.stamps()[-1][:2], ('hollow', 120))
        sim.change('stackIcons', True)
        sim.change('resetIconPosition', True)
        sim.step()
        self.assertGreater(self.skulls()[-1][3], 780)
        self.assertEqual(len(sim.tones), 3)
        sim.step(1.2)
        self.assertFalse(self.skulls())

    def test_stack_synced_order_bounds_and_overflow(self):
        sim = self.sim
        sim.change('iconPosition', 2)
        sim.change('feed', False)
        sim.change('rollXp', False)
        enemies = [('warrior_base','',25), ('charger','heavy',100), ('shrieker','air',75),
                   ('strider','elite',250), ('warrior_big','medium',50), ('hive_lord','boss',1000)]*2
        for screen, height, size, quiet in [(1920,780,1,False), (1440,960,1.8,False), (3840,660,.4,True)]:
            sim.width = screen
            sim.change('receiptHeight', height)
            sim.change('markScale', size)
            sim.change('flashReduction', 100 if quiet else 0)
            self.reset()
            for target,(body,tier,points) in enumerate(enemies,1):
                self.kill(target,body)
                self.kill(target,body)
            sim.step()
            sim.step(.089)
            self.assertFalse(sim.tones or self.skulls())
            for index in range(1,len(enemies)+1):
                sim.step(.001 if index==1 else .115)
                visible = enemies[max(0,index-10):index]
                row = self.skulls()
                self.assertEqual(len(sim.tones), index)
                self.assertEqual(len(row), len(visible))
                self.assertEqual(self.score(), 3000)
                self.assertIn('12 连杀',sim.words())
                self.assertFalse('hollow' in row[-1][1] and quiet)
                centers = []
                for command, (body,tier,points) in zip(row, visible):
                    _, key, left, top, width, rise, color = command
                    self.assertIn(key.split('/')[-1], ('solid'+tier,'hollow'+tier))
                    centers.append(left+width/2)
                self.assertAlmostEqual((centers[0]+centers[-1])/2, screen/2)
                self.assertTrue(all(before[2]+before[4] < after[2] for before,after in zip(row,row[1:])))
                self.assertTrue(all(before[-1][3] < after[-1][3] for before,after in zip(row,row[1:])))
                for _, key, left, top, width, rise, color in sim.icon_images():
                    self.assertGreater(top, height+60)
                    self.assertGreater(left, 0)
                    self.assertLessEqual(top+rise, 1080)
                    self.assertLessEqual(left+width, screen)
            sim.step(1.1)
            self.assertEqual(len(self.skulls()), 10)
            sim.step(.7)
            self.assertFalse(self.skulls())
            self.kill(30)
            sim.step()
            sim.step(.09)
            self.assertEqual(len(self.skulls()), 1)
            sim.emit('mission_ended')
            sim.step()
            self.assertFalse(sim.calls)

    def test_stack_late_tiers_and_muted_burst(self):
        sim = self.sim
        sim.change('iconPosition', 2)
        sim.change('feed', False)
        sim.change('receipts', False)
        sim.change('milestones', False)
        sim.change('summary', False)
        self.credit(3)
        sim.step()
        sim.available = False
        sim.step(.09)
        self.assertFalse(self.skulls())
        sim.available = True
        sim.step(.01)
        sim.step(.115)
        self.kill(1, 'charger')
        self.kill(2, 'strider')
        self.kill(3, 'shrieker')
        sim.step(.01)
        self.assertEqual([item[1].split('/')[-1] for item in self.skulls()], ['solidheavy', 'hollowelite'])
        sim.step(.105)
        self.assertEqual([item[1].split('/')[-1] for item in self.skulls()], ['solidheavy','solidelite','hollowair'])
        self.assertEqual(sim.sound_keys, [NORMAL_KEY]*3)
        self.reset()
        sim.change('confirmVolume', 0)
        sim.change('streakWindow', 1)
        sim.change('burstCadence', False)
        self.credit(60)
        for index in range(60):
            sim.step(.115)
            self.assertEqual(len(self.skulls()), min(10,index+1))
        self.assertFalse(sim.tones)
        sim.step(.8)
        self.assertFalse(sim.calls)

    def test_free_icon_preserves_reticle_and_audio(self):
        sim = self.sim
        sim.change('iconPosition', 3)
        sim.change('iconX', 25)
        sim.change('iconY', 75)
        sim.change('feed', False)
        sim.change('receipts', False)
        for width in (1440, 1920, 2560, 3840):
            self.reset()
            sim.width = width
            sim.hit()
            sim.step()
            self.assertEqual(len(self.lines()), 4)
            for line in self.lines():
                self.assertLess(abs(line[1]-width/2), 40)
                self.assertLess(abs(line[2]-540), 40)
            sim.down(15)
            sim.step()
            self.assert_icon_at(width/2, 540)
            self.reset()
            self.kill(1, 'hive_lord')
            self.kill(2, 'warrior_base')
            sim.step()
            self.assertFalse(sim.icon_images() or sim.tones)
            sim.step(.09)
            self.assert_icon_at(width/4, 810)
            self.assertEqual(len(self.lines()), 28)
            for line in self.lines():
                self.assertLess(abs(line[1]-width/4), 96)
                self.assertLess(abs(line[2]-810), 96)
            sim.step(.115)
            self.assert_icon_at(width/4, 810)
            self.assertEqual(sim.sound_keys, ['kill_heavy' if HAS_HEAVY else NORMAL_KEY, NORMAL_KEY])

    def test_icon_bounds_and_preview_cancellation(self):
        sim = self.sim
        sim.change('iconPosition', 3)
        sim.change('markScale', 1.8)
        sim.change('cornerScale', 1.8)
        for target, edge in enumerate((0, 100), 1):
            self.reset()
            sim.change('iconX', edge)
            sim.change('iconY', edge)
            sim.step()
            self.assertEqual(len(sim.icon_images()), 1)
            self.kill(target, 'hive_lord')
            sim.step()
            self.assertFalse(sim.stamps())
            sim.step(.09)
            self.assertEqual(len(sim.icon_images()), 2)
            for _, key, left, top, width, height, color in sim.icon_images():
                self.assertGreaterEqual(left, -.001)
                self.assertGreaterEqual(top, -.001)
                self.assertLessEqual(left + width, sim.width + .001)
                self.assertLessEqual(top + height, 1080.001)
            self.assertEqual(len(sim.tones), 1)

    def feed_flashes(self):
        return [(line[2], line[-1][3]) for line in self.lines()
                if line[5] == 1.8 and line[1] < self.sim.width / 3 and line[-1][:3] == (255, 255, 255)]

    def test_flash_reduction_in_all_layouts(self):
        sim = self.sim
        spec = sim.options['null_trace_02.flashReduction']
        self.assertNotIn('null_trace_02.quietFlash', sim.options)
        self.assertEqual((spec.type, spec.min, spec.max, spec.step, spec.default), ('slider', 0, 100, 1, 0))
        for position, stack in [(1, True), (2, False), (2, True), (3, True)]:
            sim.change('iconPosition', position)
            sim.change('stackIcons', stack)
            for percent in (0, 1, 25, 50, 75, 99, 100):
                with self.subTest(position=position, stack=stack, percent=percent):
                    sim.change('flashReduction', percent)
                    self.reset()
                    self.kill(1, 'strider')
                    sim.step(.01)
                    sim.step(.09)
                    scale = (100-percent)/100
                    alpha = int(255*scale + .5)
                    flares = [cmd[-1][3] for cmd in sim.icon_images() if '/flare' in cmd[1]]
                    self.assertEqual(flares, [alpha] if alpha else [])
                    self.assertEqual(self.feed_flashes(), [(732, alpha)] if alpha else [])
                    self.assertEqual(len(self.skulls()), 1)
                    width = 30+15*scale if position == 2 and stack else 55+65*scale
                    self.assertAlmostEqual(self.skulls()[0][4], width)
                    self.assertEqual(sim.tones, [('kill', 85)])

    def test_feed_marker_and_streak_reset(self):
        sim = self.sim
        sim.data.player = lambda: self.table(name='Lsi77')
        for target in (1, 2):
            self.kill(target, killer_name='stratagem/mdi4_incendiary_mines')
        for target in (3, 4):
            self.kill(target)
        for target in (5, 6):
            self.kill(target, 'hunter_base')
        sim.step()
        self.assertFalse(self.feed_flashes())
        self.assertIn('燃烧雷', sim.words())
        self.assertEqual(sim.words().count('武斗虫 x2'), 2)
        self.assertIn('追猎虫 x2', sim.words())
        self.assertFalse(any(call[0] == 'image' and call[1].endswith('/weapon') for call in sim.calls))
        self.assertEqual(sum(call[0] == 'image' and call[1].endswith('/solid') for call in sim.calls), 3)
        self.assertEqual(sum(line[5] == 2 and line[1] < sim.width / 3 for line in self.lines()), 12)
        peaks = []
        for index, top in enumerate((694, 694, 713, 713, 732, 732)):
            sim.step(.09 if not index else .115)
            self.assertEqual(len(sim.tones), index + 1)
            self.assertEqual(len(self.feed_flashes()), 1)
            row, alpha = self.feed_flashes()[0]
            self.assertEqual(row, top)
            peaks.append(alpha)
        self.assertTrue(all(before > after for before, after in zip(peaks, peaks[1:])))
        self.assertEqual(peaks[0], 255)
        sim.step(.06)
        self.assertLess(self.feed_flashes()[0][1], peaks[-1])
        sim.step(.05)
        self.assertFalse(self.feed_flashes())
        sim.step(2.3)
        self.kill(7)
        sim.step()
        sim.step(.09)
        self.assertEqual(self.feed_flashes(), [(732, 255)])

    def test_feed_flash_merged_late_and_quiet(self):
        sim = self.sim
        self.kill(1)
        sim.step()
        self.kill(2)
        sim.step(.04)
        sim.step(.05)
        self.assertEqual(self.feed_flashes(), [(732, 255)])
        sim.step(.115)
        self.assertTrue(0 < self.feed_flashes()[0][1] < 255)
        self.assertEqual(sim.tones, [('kill', 85)] * 2)
        self.reset()
        self.credit(3)
        sim.step()
        self.kill(1, 'strider')
        sim.step(.09)
        self.assertEqual(self.feed_flashes(), [(self.text('吐酸泰坦')[3], 255)])
        sim.step(.115)
        self.assertEqual(self.feed_flashes()[0][0], self.text('击杀确认 x2')[3])
        sim.change('flashReduction', 100)
        sim.step(.115)
        self.assertFalse(self.feed_flashes())
        self.assertEqual(sim.tones, [('kill', 85)] * 3)
        self.reset()
        sim.change('flashReduction', 0)
        sim.down(5)
        sim.step()
        self.assertFalse(self.feed_flashes())
        self.assertFalse(any(call[0] == 'image' and call[1].endswith('/weapon') for call in sim.calls))
        sim.step(.3)
        self.kill(5)
        sim.step()
        sim.step(.09)
        self.assertEqual(self.feed_flashes(), [(732, 255)])

    def test_feed_bulk_credit_pulses(self):
        self.sim.change('burstCadence', False)
        for fps in (30, 60, 90, 120, 144):
            self.reset()
            self.credit(20)
            self.sim.step(1 / fps)
            peaks = []
            for frame in range(fps * 3):
                self.sim.step(1 / fps)
                if len(self.sim.tones) > len(peaks):
                    self.assertEqual(len(self.feed_flashes()), 1)
                    peaks.append(self.feed_flashes()[0][1])
            self.assertEqual(len(peaks), 20)
            self.assertEqual(peaks[0], 255)
            self.assertTrue(all(before >= after for before, after in zip(peaks, peaks[1:])))
            self.assertTrue(45 <= peaks[-1] <= 48)

    def test_pitch_curves_and_capstones(self):
        sim = self.sim
        sim.change('confirmDelay', 0)
        for body, rise in [('warrior_base', .22), ('charger', .08)]:
            self.reset()
            for number in range(1, 52):
                self.kill(number, body)
                sim.step(.115)
                expected = .92 if number in (5, 10, 15, 25, 50) else 1 + rise * min(1, (number-1)/11)
                self.assertAlmostEqual(sim.pitches[-1], expected, msg=(body, number))
            self.assertEqual(len(sim.pitches), 51)

    def test_pitch_fallback_and_previews(self):
        sim = self.sim
        sim.change('confirmDelay', 0)
        sim.audio.api = 1
        self.kill(1)
        sim.step()
        sim.audio.api = 2
        sim.change('streakPitch', False)
        self.kill(2)
        sim.step(.115)
        self.assertEqual(sim.pitches, [None, None])
        sim.change('streakPitch', True)
        if variant == 'Unified':
            for button in ('previewNormal', 'previewHeavy'):
                sim.change(button, True)
                sim.step(.2)
            self.assertEqual(len(sim.previews), 2)

    def test_cadence_boundaries(self):
        sim = self.sim
        sim.change('confirmDelay', 0)
        self.kill(1)
        sim.step()
        for target in range(2, 17):
            self.kill(target)
        for remaining in range(15, 0, -1):
            interval = .115 - .055 * max(0, remaining - 3) / 12
            sim.step(interval - .001)
            self.assertEqual(len(sim.tones), 16 - remaining)
            sim.step(.001)
            self.assertEqual(len(sim.tones), 17 - remaining)
        self.assertNotIn(.90, sim.pitches)

    def test_capped_elite_and_full_score(self):
        sim = self.sim
        sim.change('rollXp', False)
        sim.change('confirmDelay', 0)
        for target in range(1, 41):
            self.kill(target, 'strider' if target == 35 else 'warrior_base')
        sim.step(0)
        self.assertTrue({'40 连杀', 'EXTINCTION'} <= set(sim.words()))
        self.assertEqual(self.score(), 39*25 + 250)
        for frame in range(1, 84):
            sim.step(1/60)
            if len(sim.tones) == 15: break
        self.assertEqual(sim.sound_keys, [NORMAL_KEY]*14 + ['kill_heavy' if HAS_HEAVY else NORMAL_KEY])
        self.assertEqual(sim.stamps()[-1][0], 'hollowelite')
        self.assertEqual(sim.pitches[-1], .90)
        sim.step(.3)
        self.assertEqual(len(sim.tones), 15)

    def test_partial_queue_keeps_first_fourteen_pending(self):
        sim = self.sim
        sim.change('confirmDelay', 0)
        for target in range(1, 13): self.kill(target)
        sim.step(0)
        sim.step(.115)
        for target in range(13, 41):
            self.kill(target, 'charger' if target in (16, 18) else 'warrior_base')
        for _ in range(16): sim.step(.115)
        heavy = 'kill_heavy' if HAS_HEAVY else NORMAL_KEY
        self.assertEqual(sim.sound_keys, [NORMAL_KEY]*15 + [heavy, heavy])
        self.assertEqual(sim.pitches[-3:], [.92, 1.08, .90])
        self.assertIn('40 连杀', sim.words())

    def test_late_credit_upgrades_recapped_finale(self):
        sim = self.sim
        self.credit(20)
        sim.step(0)
        self.credit(20)
        sim.step(.01)
        for target in range(1, 19):
            self.kill(target, 'strider' if target == 17 else 'warrior_base')
        sim.step(.08)
        for _ in range(14): sim.step(.115)
        self.assertIn('40 连杀', sim.words())
        self.assertEqual(self.score(), 39*25 + 250)
        self.assertEqual(sim.stamps()[-1][0], 'hollowelite')
        self.assertEqual(sim.pitches[-1], .90)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY]*14 + ['kill_heavy' if HAS_HEAVY else NORMAL_KEY])

    def test_guard_identifiers(self):
        sim = self.sim
        for fields in (dict(type=GUARD_TYPE), dict(type='0x' + GUARD_TYPE.lower()),
                       dict(type=str(int(GUARD_TYPE, 16))), dict(semantic_id=GUARD_ID),
                       dict(name='Warrior (Spawned)'), dict(name='warrior_tier_2_guard'),
                       dict(display_name='Warrior (Spawned)', name='Warrior'),
                       dict(entity=self.table(semantic_id=GUARD_ID))):
            with self.subTest(fields=fields):
                self.reset()
                sim.emit('entity_killed', entity_id=10, enemy=True, local_killer=True, **fields)
                sim.step()
                sim.step(.2)
                self.assertIn('狂暴武斗虫', sim.words())
                self.assertIn('消灭狂暴武斗虫', sim.words())
                self.assertIn('+25分数', sim.words())
                self.assertEqual(sim.tones, [('kill', 85)])

    def test_guard_remembered_before_death(self):
        sim = self.sim
        for channel in ('entity_spawned', 'entity_zone_damaged', 'entity_damaged'):
            with self.subTest(channel=channel):
                self.reset()
                sim.emit(channel, entity_id=11, enemy=True, local_attacker=True, type=GUARD_TYPE)
                sim.step(.1)
                sim.emit('entity_died', entity_id=11, enemy=True, local_killer=True, display_name='Warrior')
                sim.step()
                sim.step(.2)
                self.assertIn('消灭狂暴武斗虫', sim.words())
                self.assertEqual(sim.tones, [('kill', 85)])
                sim.emit('entity_spawned', entity_id=11, enemy=True, name='warrior_base')
                sim.emit('entity_killed', entity_id=11, enemy=True, local_killer=True)
                sim.step()
                sim.step(.2)
                self.assertIn('消灭武斗虫', sim.words())
                self.assertIn('消灭狂暴武斗虫', sim.words())
                self.assertEqual(self.score(), 50)

    def test_guard_late_name_no_extra_feedback(self):
        sim = self.sim
        for credit_first in (False, True):
            for delay in (0, .05, .3, 1.1):
                with self.subTest(credit_first=credit_first, delay=delay):
                    self.reset()
                    if credit_first:
                        self.credit(1)
                        sim.step(.02)
                    sim.emit('entity_killed', entity_id=12, enemy=True, local_killer=True)
                    if delay:
                        sim.step()
                        sim.step(min(.1, delay))
                        if delay > .1:
                            sim.step(delay - .1)
                    sim.emit('kill_attributed', victim_id=12, victim_type=GUARD_TYPE, enemy=True, local_killer=True,
                             means=self.table(kind='sentry', confidence='owner', name=SENTRY))
                    sim.step()
                    sim.step(.22)
                    self.assertIn('狂暴武斗虫', sim.words())
                    self.assertIn('消灭狂暴武斗虫', sim.words())
                    self.assertIn('+25分数', sim.words())
                    self.assertEqual(self.sources(), ['机枪哨戒炮'])
                    self.assertFalse(any('未知' in word or '未识别' in word or '连杀' in word for word in sim.words()))
                    self.assertEqual(sim.tones, [('kill', 85)])

    def test_guard_unowned_event_refines_but_never_awards(self):
        sim = self.sim
        sim.emit('entity_died', entity_id=13, type=GUARD_TYPE, enemy=True, local_killer=False)
        sim.step(.15)
        self.assertFalse(sim.words() or sim.tones)
        sim.emit('entity_killed', entity_id=14, enemy=True, local_killer=True)
        sim.step()
        sim.emit('entity_died', entity_id=14, enemy=True, type=GUARD_TYPE, local_killer=False, killer_peer='OTHER')
        sim.step(.1)
        self.assertNotIn('狂暴武斗虫', sim.words())
        sim.emit('entity_died', entity_id=14, enemy=True, type=GUARD_TYPE, local_killer=False)
        sim.step(.15)
        self.assertIn('消灭狂暴武斗虫', sim.words())
        self.assertEqual(sim.tones, [('kill', 85)])
        self.assertNotIn('2 连杀', sim.words())

    def test_guard_cache_scope(self):
        sim = self.sim
        sim.emit('entity_spawned', entity_id=15, enemy=True, type=GUARD_TYPE)
        sim.step(8)
        sim.emit('entity_killed', entity_id=15, enemy=True, local_killer=True)
        sim.step()
        self.assertIn('狂暴武斗虫', sim.words())
        sim.emit('entity_spawned', entity_id=16, enemy=True, type=GUARD_TYPE)
        self.reset()
        sim.emit('entity_killed', entity_id=16, enemy=True, local_killer=True)
        sim.step()
        self.assertNotIn('狂暴武斗虫', sim.words())
        self.reset()
        sim.emit('entity_spawned', entity_id=17, enemy=True, type=GUARD_TYPE)
        self.credit(1)
        sim.step()
        self.assertIn('击杀确认', sim.words())
        self.assertNotIn('狂暴武斗虫', sim.words())

    def test_guard_corrects_only_matching_target(self):
        sim = self.sim
        for target in (21, 22, 23):
            sim.emit('entity_killed', entity_id=target, enemy=True, local_killer=True)
        sim.step()
        sim.step(.1)
        for target in (21, 23):
            sim.emit('kill_attributed', victim_id=target, victim_name='warrior_tier_2_guard', enemy=True, local_killer=True)
        sim.step(.12)
        self.assertIn('狂暴武斗虫 x2', sim.words())
        self.assertIn('击杀确认', sim.words())
        sim.emit('kill_attributed', victim_id=22, victim_name='warrior_base', enemy=True, local_killer=True)
        sim.step(.12)
        sim.step(.2)
        self.assertIn('消灭武斗虫', sim.words())
        self.assertIn('消灭狂暴武斗虫 x2', sim.words())
        self.assertIn('3 连杀', sim.words())
        self.assertEqual(self.score(), 75)
        self.assertEqual(sim.tones, [('kill', 85)] * 3)
        sim.step(2.5)
        self.assertIn('3 KILL STREAK   /   +75 PTS', sim.words())

    def test_badges_and_position(self):
        sim = self.sim
        for height in (660, 780, 960):
            sim.change('receiptHeight', height)
            self.reset()
            for target in range(1, 51):
                self.kill(target)
                sim.step(.02)
                if target in AWARDS:
                    self.assertEqual(set(sim.words()).intersection(AWARDS.values()), {AWARDS[target]})
                    badge = self.text(AWARDS[target])
                    self.assertLess(badge[3] + 16, self.text(f'{target} 连杀')[3] - 11)
                    self.assertGreater(abs(badge[3] - 540), 76)
            sim.step(.93)
            self.assertFalse(set(sim.words()).intersection(AWARDS.values()))
        self.reset()
        self.credit(29)
        sim.step()
        self.assertEqual(set(sim.words()).intersection(AWARDS.values()), {'EXTINCTION'})
        sim.change('milestones', False)
        sim.step()
        self.assertNotIn('EXTINCTION', sim.words())
        self.assertIn('29 连杀', sim.words())

    def test_receipt_animation(self):
        sim = self.sim
        self.kill(1)
        sim.step()
        sim.step(.09)
        amount = next(word for word in sim.words() if word.startswith('+'))
        self.assertTrue(0 < int(amount[1:-2]) < 25)
        self.kill(2)
        sim.step(.02)
        sim.step(.09)
        amount = next(word for word in sim.words() if word.startswith('+'))
        self.assertTrue(25 <= int(amount[1:-2]) < 50)
        sim.step(.09)
        self.assertIn('+50分数', sim.words())
        for key, value, default in [('flashReduction', 100, 0), ('rollXp', False, True)]:
            self.reset()
            sim.change(key, value)
            self.kill(1, 'strider')
            sim.step()
            sim.step(.09)
            self.assertIn('+250分数', sim.words())
            sim.change(key, default)

    def test_score_roll_and_summary(self):
        sim = self.sim
        for target in range(5):
            self.kill(target)
        sim.step(.01)
        values = [self.score()]
        sim.step(.07)
        values.append(self.score())
        self.kill(8, 'strider')
        sim.step(.01)
        values.append(self.score())
        for tick in range(22):
            sim.step(.01)
            values.append(self.score())
        self.assertEqual(values, sorted(values))
        self.assertTrue(0 < values[0] < values[1] < 125)
        self.assertEqual(values[-1], 375)
        for tick in range(28):
            sim.step(.1)
        self.assertEqual(sim.tones, [('kill', 85)] * 6)
        self.assertIn('6 KILL STREAK   /   +375 PTS', sim.words())
        self.assertNotIn('6 连杀', sim.words())
        self.kill(9)
        sim.step()
        self.assertFalse(any('STREAK' in word or '连杀' in word for word in sim.words()))
        sim.step(3.01)
        self.assertFalse(any('STREAK' in word for word in sim.words()))

    def test_late_elite_keeps_streak_clock_and_audio(self):
        sim = self.sim
        sim.change('streakWindow', 1)
        self.credit(3)
        sim.step()
        sim.step(.09)
        self.assertEqual(sim.stamps()[-1][0], 'hollow')
        self.kill(1, 'strider')
        sim.step(.01)
        self.assertEqual(sim.stamps()[-1][0], 'hollowelite')
        self.assertGreater(len(self.lines()), 20)
        sim.step(.105)
        sim.step(.115)
        self.assertEqual(self.score(), 300)
        self.assertIn('3 连杀', sim.words())
        sim.step(.35)
        sim.step(.26)
        self.assertNotIn('TRIPLE KILL', sim.words())
        sim.step(.08)
        self.assertIn('3 KILL STREAK   /   +300 PTS', sim.words())
        self.assertEqual(sim.tones, [('kill', 85)] * 3)

    def test_summary_lifetime_and_options(self):
        sim = self.sim
        sim.change('streakWindow', 5)
        sim.change('feed', False)
        sim.change('receipts', False)
        self.credit(3)
        sim.step()
        self.assertEqual(sim.words(), ['TRIPLE KILL'])
        sim.step(5.31)
        self.assertEqual(sim.words(), ['3 KILL STREAK   /   +75 PTS'])
        sim.step(.5)
        self.assertFalse(sim.calls)
        self.credit(2)
        sim.step()
        sim.step(5.01)
        self.reset()
        sim.change('summary', False)
        self.credit(2)
        sim.step()
        sim.step(5.01)
        self.assertFalse(sim.calls)
        sim.change('receipts', True)
        sim.change('rollXp', False)
        self.credit(4)
        sim.step()
        self.assertEqual(self.score(), 100)
        sim.change('rollXp', True)
        sim.change('flashReduction', 100)
        self.credit(2)
        sim.step()
        self.assertEqual(self.score(), 150)

    def test_source_priority_and_no_repeat(self):
        sim = self.sim
        self.kill(1)
        sim.emit('entity_died', entity_id=1, name='warrior_base', enemy=True, local_killer=True)
        self.attribute(1, EAGLE, 'explosion', 'explosion')
        sim.step()
        self.assertEqual(self.sources(), ['推定·飞鹰空袭'])
        self.attribute(1, SENTRY)
        sim.step(.1)
        self.assertEqual(self.sources(), ['机枪哨戒炮'])
        self.attribute(1, EAGLE, 'explosion', 'explosion')
        sim.step(.18)
        self.assertEqual(self.sources(), ['机枪哨戒炮'])
        self.assertEqual(sim.tones, [('kill', 85)])
        sim.change('sources', False)
        sim.step()
        self.assertFalse(self.sources())
        self.assertIn('武斗虫', sim.words())
        sim.change('sources', True)
        sim.step()
        self.assertEqual(self.sources(), ['机枪哨戒炮'])

    def test_distinct_sources_and_feed_layout(self):
        sim = self.sim
        for width in (1440, 1920, 2560):
            self.reset()
            sim.width = width
            self.attribute(1, SENTRY)
            self.attribute(2, EAGLE, 'explosion', 'explosion')
            self.attribute(3, ORBITAL, 'weapon', 'held')
            sim.step()
            sim.step(.21)
            self.assertEqual(self.sources(), ['机枪哨戒炮', '推定·飞鹰空袭'])
            self.assertEqual(sim.words().count('武斗虫'), 3)
            for source in self.sources():
                entry = self.text(source)
                target = next(call for call in sim.calls if call[:2] == ('text', '武斗虫') and call[3] == entry[3])
                self.assertLess(entry[2] + fontface(entry[4]).getlength(source), target[2])
                self.assertLess(target[2] + fontface(15).getlength(target[1]) + 22, width / 2 - 45)
        self.reset()
        self.kill(4)
        self.kill(5)
        sim.step()
        self.attribute(4, SENTRY)
        sim.step()
        self.assertFalse(self.sources())
        self.attribute(5, ORBITAL, 'entity')
        sim.step()
        self.assertFalse(self.sources())

    def squad(self):
        sim = self.sim
        me = self.table(is_local=True, peer='1010101010101010', slot=0, entity=21, player_entity=31)
        ally = self.table(is_local=False, peer='2020202020202020', slot=1, entity=22, player_entity=32)
        sim.data.player = lambda: me
        sim.data.players = lambda: self.table(me, ally)
        self.reset()
        return me, ally

    def pos(self, offset=0):
        return self.table(x=offset, y=1, z=2)

    def blast(self, local, offset=0, **fields):
        fields.setdefault('name', BOMB)
        self.sim.emit('explosion', position=self.pos(offset), local_player=local, **fields)

    def assert_silent(self):
        for delta in (.01, .15, .25):
            self.sim.step(delta)
            self.assertFalse(self.sim.calls or self.sim.tones or self.sim.sound_keys, self.sim.words())

    def assert_destruction(self, name, points=150, sound='kill_heavy'):
        sim = self.sim
        sim.step()
        sim.step(.1)
        tier = 'elite' if points == 250 else 'heavy'
        self.assertEqual(sim.stamps()[-1][0], 'hollow' + tier)
        sim.step(.25)
        self.assertIn('摧毁' + name, sim.words())
        self.assertIn(f'+{points}分数', sim.words())
        self.assertEqual(sim.sound_keys, [sound if HAS_HEAVY else NORMAL_KEY])
        self.assertFalse(any('连杀' in word or '消灭' in word for word in sim.words()))

    def test_structure_fabricator_hashes_and_aliases(self):
        for key in (FABRICATOR, '4FB8EB356AC8553E', '22CC0ED4CEB9CB68', '5158E582FBEB26BD', 'A1A7B76B29088843'):
            with self.subTest(key=key):
                self.reset()
                self.sim.emit('entity_killed', entity_id=1, kind='structure', type=key, local_killer=True)
                self.assert_destruction('构筑者')
        for alias in ('Fabricator', 'Automaton Fabricator', 'bot_fabricator', 'spawner_factory_conscript_new'):
            with self.subTest(alias=alias):
                self.reset()
                self.sim.emit('kill_attributed', victim_id=1, victim_name='enemy/v1/bots/' + alias, local_killer=True)
                self.assert_destruction('构筑者')

    @unittest.skipUnless(variant == 'Unified', 'requires selectable heavy cues')
    def test_structure_heavy_sound_choice_and_source(self):
        self.sim.change('heavySound', 2)
        self.sim.emit('entity_died', entity_id=1, type=FABRICATOR, killer_semantic_id=BOMB, local_killer=True)
        self.assert_destruction('构筑者', sound='kill_heavy_l')
        self.assertEqual(self.sources(), ['飞鹰500公斤'])

    def test_structure_bulk_fabricator(self):
        for key in ('0x4232ee48e2cfd24e', 'colony_spawner_base', 'bulk_fabricator', 'heavy_fabricator'):
            with self.subTest(key=key):
                self.reset()
                self.sim.emit('kill_attributed', victim=self.table(id=23, type=key), local_killer=True)
                self.assert_destruction('大型构筑者', 250)

    def test_structure_hole_kinds(self):
        standard = ('base', 'boomer', 'hiveguard', 'hunter', 'prowler', 'scavenger', 'scavenger_captive',
                    'spitter', 'warrior', 'warrior_captive', 'warrior_ceiling', 'warrior_tutorial', 'new_kind')
        cases = [(kind, '虫族巢穴', 150) for kind in standard]
        cases.extend([('shrieker', '尖啸虫巢', 150), ('stalker', '追踪虫巢', 150), ('bile_titan', '泰坦虫巢', 250)])
        for kind, name, points in cases:
            with self.subTest(kind=kind):
                self.reset()
                self.blast(True)
                self.sim.emit('bughole_destroyed', hole=kind, position=self.pos(4))
                self.assert_destruction(name, points)
        self.reset()
        self.blast(True)
        self.sim.emit('bughole_destroyed', hole='base', bile_titan=True, position=self.pos())
        self.assert_destruction('泰坦虫巢', 250)

    def test_structure_nest_death_channels(self):
        for key, name, points in [('095686275A113614', '尖啸虫巢', 150), ('4776A1CF3F19A13B', '追踪虫巢', 150),
                                  ('3A2CEF12ED32A088', '泰坦虫巢', 250), ('bug_spawner_shrieker', '尖啸虫巢', 150)]:
            with self.subTest(key=key):
                self.reset()
                self.sim.emit('kill_attributed', victim_id=12, victim_type=key, local_killer=True)
                self.assert_destruction(name, points)

    def test_structure_grounded_warp_ship_and_airborne_enemy(self):
        sim = self.sim
        for key in (WARP_SHIP, 'B3C9CDB79DC17937', 'enemy/v1/illuminate/mothership', 'illuminate_mothership', 'encounter_ship_landed',
                    'grounded_warp_ship', 'landed_warp_ship', 'illuminate_warp_ship', 'encampment_warp_ship', 'WarpShip'):
            with self.subTest(key=key):
                self.reset()
                sim.emit('entity_died', entity_id=1, semantic_id=key, local_killer=True)
                self.assert_destruction('光能族飞船')
        self.reset()
        self.kill(2, 'warpship', type='74E2285C01DA4F71')
        sim.step()
        sim.step(.25)
        self.assertIn('消灭增援穿梭舰', sim.words())
        self.assertIn('+75分数', sim.words())
        self.assertEqual(sim.sound_keys, [NORMAL_KEY])

    def test_structure_shields_and_friendly_exclusions(self):
        sim = self.sim
        sim.emit('entity_killed', entity_id=1, type='1449EB0752E0476E', name='mothership', enemy=True, local_killer=True)
        for target, extra in enumerate((dict(name='encounter_ship_landed_door_SHIELD'), dict(victim_name='ForceField'),
                                        dict(semantic_id='shield/warpship'), dict(display_name='ShIeLd'),
                                        dict(entity=self.table(name='door_shield')), dict(avatar=True),
                                        dict(faction='helldivers')), 2):
            sim.emit('entity_killed', type=WARP_SHIP, entity_id=target, local_killer=True, enemy=True, **extra)
        self.assert_silent()

    def test_structure_host_ownership_is_not_credit(self):
        self.squad()
        self.blast(False)
        self.sim.emit('bughole_destroyed', owned=True, hole='base', position=self.pos())
        self.assert_silent()

    def test_structure_client_blast_and_inferred_source(self):
        self.squad()
        self.blast(True)
        self.sim.emit('bughole_destroyed', owned=False, hole='warrior', position=self.pos(17))
        self.assert_destruction('虫族巢穴')
        self.assertEqual(self.sources(), ['推定·飞鹰500公斤'])

    def test_structure_conflicting_blast_orders(self):
        _, ally = self.squad()
        for order in ('foreign_first', 'foreign_last', 'peer_conflict', 'earlier_blast'):
            with self.subTest(order=order):
                self.reset()
                if order == 'earlier_blast':
                    self.blast(False)
                    self.sim.step(1.49)
                self.blast(True)
                if order == 'foreign_first':
                    self.blast(False)
                self.sim.emit('bughole_destroyed', owned=True, position=self.pos())
                if order == 'foreign_last':
                    self.blast(False)
                if order == 'peer_conflict':
                    self.blast(True, creditor_peer=ally.peer)
                self.assert_silent()

    def test_structure_foreign_death_blocks_all_channels(self):
        _, ally = self.squad()
        for key, fields in [(FABRICATOR, dict(local_killer=False)), (WARP_SHIP, dict(killer_peer=ally.peer))]:
            with self.subTest(key=key):
                self.reset()
                self.blast(True)
                self.sim.emit('entity_killed', type=key, entity_id=1, unit_id=2, position=self.pos(), **fields)
                self.sim.step()
                self.sim.emit('entity_died', type=key, entity_id=1, local_killer=True)
                self.sim.emit('kill_attributed', victim_type=key, unit_id=2, local_killer=True)
                self.sim.emit('bughole_destroyed', owned=True, entity_id=3, position=self.pos(3.5))
                self.sim.emit('entity_died', type=key, entity_id=4, position=self.pos(2))
                self.assert_silent()

    def test_structure_pending_hole_cancelled_by_foreign_death(self):
        self.squad()
        for fields in (dict(entity_id=1), dict(unit_id=10), dict(position=self.pos(3.5)),
                       dict(entity_id=1, type='095686275A113614')):
            with self.subTest(fields=fields):
                self.reset()
                self.blast(True)
                self.sim.emit('bughole_destroyed', entity_id=1, unit_id=10, position=self.pos())
                self.sim.emit('entity_died', local_killer=False, **fields)
                self.assert_silent()

    def test_structure_no_causal_evidence_even_solo(self):
        for owned in (True, False):
            self.reset()
            self.blast(None)
            self.sim.emit('bughole_destroyed', owned=owned, entity_id=1, position=self.pos())
            self.sim.emit('entity_died', owned=owned, type=FABRICATOR, entity_id=2, position=self.pos(6))
            self.assert_silent()

    def test_structure_direct_damage_via_id_or_unit(self):
        self.squad()
        for fields in (dict(entity_id=5), dict(unit_id=7)):
            with self.subTest(fields=fields):
                self.reset()
                self.sim.emit('entity_damaged', entity_id=5, unit_id=7, type=FABRICATOR, local_attacker=True, health=0)
                self.sim.step()
                self.assertFalse(self.sim.calls or self.sim.tones)
                self.sim.emit('entity_died', type=FABRICATOR, **fields)
                self.assert_destruction('构筑者')
                self.assertFalse(self.sources())

    def test_structure_competing_damage_rejected_in_either_order(self):
        self.squad()
        for first in (True, False):
            self.reset()
            for local in (first, not first):
                self.sim.emit('entity_damaged', unit_id=5, kind='structure', type=WARP_SHIP, local_attacker=local)
                self.sim.step(.1)
            self.blast(True)
            self.sim.emit('entity_died', entity_id=2, unit_id=5, type=WARP_SHIP, position=self.pos())
            self.assert_silent()

    def test_structure_hole_direct_damage_and_foreign_veto(self):
        _, ally = self.squad()
        for contested in (True, False):
            self.reset()
            self.sim.emit('entity_damaged', entity_id=2, kind='structure', local_attacker=True)
            self.sim.emit('bughole_destroyed', entity_id=2, hole='base', owned=False)
            if contested:
                self.sim.emit('entity_zone_damaged', entity_id=2, kind='structure', attacker_peer=ally.peer)
                self.assert_silent()
            else:
                self.assert_destruction('虫族巢穴')

    def test_structure_damage_links_ids_and_expires(self):
        self.squad()
        sim = self.sim
        sim.emit('entity_damaged', type=FABRICATOR, entity_id=2, unit_id=3, local_attacker=True)
        sim.emit('entity_damaged', entity_id=2, local_attacker=False)
        sim.emit('entity_died', type=FABRICATOR, unit_id=3)
        self.assert_silent()
        sim.step(2.01)
        sim.emit('entity_damaged', type=FABRICATOR, entity_id=2, local_attacker=True)
        sim.emit('entity_died', type=FABRICATOR, unit_id=3)
        self.assert_destruction('构筑者')
        self.reset()
        sim.emit('entity_damaged', type=FABRICATOR, entity_id=2, local_attacker=True)
        sim.step(2.01)
        sim.emit('entity_died', entity_id=2, type=FABRICATOR)
        self.assert_silent()

    def test_structure_foreign_and_own_record_expiry(self):
        sim = self.sim
        sim.emit('entity_died', entity_id=1, unit_id=2, type=FABRICATOR, local_killer=False, position=self.pos())
        sim.step(3.1)
        sim.emit('entity_died', entity_id=1, type=FABRICATOR, local_killer=True)
        self.assert_silent()
        sim.emit('entity_died', entity_id=3, type=FABRICATOR, local_killer=True, position=self.pos())
        self.assert_destruction('构筑者')
        sim.step(6.1)
        sim.sound_keys.clear()
        sim.emit('entity_died', entity_id=1, unit_id=2, type=FABRICATOR, local_killer=True, position=self.pos())
        self.assert_destruction('构筑者')

    def test_structure_reset_clears_pending_and_evidence(self):
        sim = self.sim
        sim.emit('entity_damaged', entity_id=1, kind='structure', local_attacker=True)
        sim.emit('entity_died', entity_id=2, type=WARP_SHIP, local_killer=False, position=self.pos(50))
        sim.emit('bughole_destroyed', entity_id=3, position=self.pos(100))
        self.blast(True)
        self.reset()
        self.blast(True, 100)
        sim.emit('bughole_destroyed', entity_id=1, position=self.pos())
        self.assert_silent()
        sim.emit('entity_died', entity_id=2, type=WARP_SHIP, local_killer=True, position=self.pos(50))
        self.assert_destruction('光能族飞船')

    def test_structure_blast_radius_does_not_expand_enemy_inference(self):
        for local, distance in [(True, 10), (False, 1), (None, 1)]:
            with self.subTest(local=local, distance=distance):
                self.reset()
                self.blast(local)
                self.sim.emit('entity_died', entity_id=7, enemy=True, name='strider', position=self.pos(distance))
                self.credit(1)
                self.sim.step()
                self.sim.step(.25)
                self.assertIn('击杀确认', self.sim.words())
                self.assertNotIn('消灭移动工厂', self.sim.words())
                self.assertEqual(self.sim.sound_keys, [NORMAL_KEY])

    def test_structure_late_blast_window(self):
        self.squad()
        for channel in ('bughole_destroyed', 'entity_died'):
            for delay in (1/60, 2/60, .151):
                with self.subTest(channel=channel, delay=delay):
                    self.reset()
                    self.sim.emit(channel, entity_id=4, type='095686275A113614', position=self.pos())
                    self.sim.step(delay)
                    self.assertFalse(self.sim.calls or self.sim.tones)
                    self.blast(True)
                    if delay > .15:
                        self.assert_silent()
                    else:
                        self.assert_destruction('尖啸虫巢')

    def test_structure_radius_and_blast_expiry(self):
        for field, value, radius in [('name', 'grenade', 10), ('source_name', 'G60_antitank_seeker', 15),
                                     ('owner_name', 'ORBITAL_GAS_STRIKE', 18), ('name', 'NUX223', 26)]:
            for offset in (radius, radius + .01):
                with self.subTest(field=field, offset=offset):
                    self.reset()
                    self.blast(True, **{'name': 'grenade', field: value})
                    self.sim.step(1.19)
                    self.sim.emit('entity_died', type=FABRICATOR, entity_id=5, position=self.pos(offset))
                    if offset > radius:
                        self.assert_silent()
                    else:
                        self.assert_destruction('构筑者')
        self.reset()
        self.blast(True)
        self.sim.step(1.21)
        self.sim.emit('bughole_destroyed', owned=True, position=self.pos())
        self.assert_silent()

    def test_structure_cross_channel_deduplication(self):
        for hole_first in (True, False):
            self.reset()
            self.blast(True)
            for hole in (hole_first, not hole_first):
                if hole:
                    self.sim.emit('bughole_destroyed', hole='shrieker', entity_id=2, position=self.pos())
                else:
                    self.sim.emit('entity_killed', type='095686275A113614', entity_id=2, unit_id=5, local_killer=True,
                                  position=self.pos())
                self.sim.step()
            self.sim.emit('kill_attributed', victim_type='095686275A113614', unit_id=5, local_killer=True)
            self.sim.emit('bughole_destroyed', hole='shrieker', entity_id=6, position=self.pos(3.5))
            self.assert_destruction('尖啸虫巢')

    def test_structure_multikill_preserves_enemy_credits(self):
        sim = self.sim
        self.blast(True)
        sim.emit('entity_killed', entity_id=1, type=FABRICATOR, position=self.pos(), local_killer=True)
        for target in (2, 3, 4):
            sim.emit('entity_died', entity_id=target, enemy=True, name='warrior_base', position=self.pos(target))
        self.credit(3, (BOMB, 3))
        sim.step()
        for tick in range(5):
            sim.step(.12)
        self.assertEqual(self.score(), 225)
        self.assertIn('4 连杀', sim.words())
        self.assertIn('摧毁构筑者', sim.words())
        self.assertIn('+150分数', sim.words())
        self.assertIn('消灭武斗虫 x3', sim.words())
        self.assertIn('+75分数', sim.words())
        self.assertEqual(sim.sound_keys, ['kill_heavy' if HAS_HEAVY else NORMAL_KEY] + [NORMAL_KEY] * 3)

    def test_structure_sparse_replays_do_not_enter_enemy_ledger(self):
        sim = self.sim
        sim.emit('entity_killed', entity_id=1, unit_id=4, type=WARP_SHIP, local_killer=True)
        sim.emit('kill_attributed', victim_id=1, local_killer=True, enemy=True)
        sim.step()
        sim.emit('entity_died', unit_id=4, local_killer=True, enemy=True, faction='illuminate')
        sim.emit('entity_damaged', entity_id=1, local_attacker=True, enemy=True, health=0)
        self.assert_destruction('光能族飞船')
        self.credit(1)
        sim.step()
        sim.step(.25)
        self.assertIn('击杀确认', sim.words())
        self.assertEqual(self.score(), 175)

    def test_structure_toggle_isolates_enemy_feedback(self):
        sim = self.sim
        sim.change('structures', False)
        self.blast(True)
        sim.emit('entity_killed', type=FABRICATOR, entity_id=2, enemy=True, local_killer=True)
        sim.emit('bughole_destroyed', owned=True, position=self.pos())
        sim.emit('kill_attributed', victim_name='warpship', victim_id=3, enemy=True, local_killer=True)
        self.assert_silent()
        self.kill(4)
        self.credit(1)
        sim.step()
        sim.step(.25)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY])
        self.assertIn('消灭武斗虫', sim.words())
        self.assertIn('+25分数', sim.words())

    def test_squad_foreign_and_missing_stat_owners(self):
        sim = self.sim
        me, ally = self.squad()
        for fields in ({}, {'local_player': False, 'player': me}, {'player': ally},
                       {'player': self.table(peer=ally.peer)}, {'local_player': True, 'player': ally},
                       {'local_player': True, 'peer': ally.peer}, {'local_player': True, 'player_peer': ally.peer},
                       {'local_player': True, 'player': self.table(peer=ally.peer, is_local=True)},
                       {'local_player': True, 'player': self.table(peer=me.peer, is_local=False)}):
            sim.emit('player_kill_credited', kills=5, total=100, frame=20, **fields)
            sim.step(.15)
            self.assertFalse(sim.calls or sim.tones, fields)
        sim.emit('player_kill_credited', player=me, kills=1, total=2, frame=1)
        sim.step(.02)
        sim.step(.24)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY])
        self.assertIn('+25分数', sim.words())

    def test_squad_owner_conflicts_and_teammate_damage(self):
        sim = self.sim
        me, ally = self.squad()
        for target, fields in enumerate(({'killer_peer': ally.peer}, {'killer': ally},
                                         {'killer': self.table(peer=ally.peer, is_local=True)},
                                         {'killer_peer': me.peer, 'killer': self.table(peer=ally.peer)},
                                         {'killer_entity': ally.entity}, {'killer_entity': ally.player_entity}), 101):
            sim.emit('entity_killed', entity_id=target, name='strider', enemy=True, local_killer=True, **fields)
        sim.emit('entity_damaged', entity_id=88, enemy=True, local_attacker=True, attacker_peer=ally.peer,
                 name='warrior_base', downed=True, health=0)
        sim.emit('entity_zone_damaged', entity_id=89, enemy=True, local_attacker=True, attacker_entity=ally.entity,
                 zones=self.table(self.table(before=40, after=0)))
        sim.step(.02)
        sim.step(.2)
        self.assertFalse(sim.calls or sim.tones)
        sim.emit('entity_killed', entity_id=113, enemy=True, name='warrior_base', killer=self.table(peer=me.peer))
        sim.step(.02)
        sim.step(.15)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY])
        self.assertIn('消灭武斗虫', sim.words())

    def test_squad_death_channel_order_and_respawn(self):
        sim = self.sim
        me, ally = self.squad()
        for order in ('ally_first', 'ally_last', 'ally_previous_frame'):
            with self.subTest(order=order):
                self.reset()
                if order == 'ally_last':
                    self.kill(71, 'strider')
                sim.emit('entity_died', entity_id=71, local_killer=False, killer_peer=ally.peer)
                if order == 'ally_previous_frame':
                    sim.step(.1)
                sim.emit('kill_attributed', victim_id=71, victim_name='strider', enemy=True, local_killer=True)
                sim.emit('entity_damaged', entity_id=71, enemy=True, local_attacker=True, health=0, name='strider')
                sim.step(.02)
                sim.step(.12)
                self.assertFalse(sim.calls or sim.tones)
                sim.emit('entity_spawned', entity_id=71, name='warrior_base', enemy=True)
                self.kill(71, killer_peer=me.peer)
                sim.step(.01)
                sim.step(.12)
                self.assertEqual(sim.tones, [('kill', 85)])
                self.assertIn('消灭武斗虫', sim.words())

    def test_squad_personal_credit_waits_for_real_victim(self):
        sim = self.sim
        me, ally = self.squad()
        origin = self.table(x=0, y=0, z=0)
        for case in ('blast', 'hit', 'zone', 'lethal', 'vanished', 'teammate_finish', 'roster_unavailable'):
            with self.subTest(case=case):
                if case == 'roster_unavailable':
                    sim.data.players = lambda: None
                self.reset()
                victim = dict(entity_id=71, name='strider', enemy=True)
                if case == 'blast':
                    sim.emit('explosion', local_player=True, creditor_peer=me.peer, position=origin,
                             name='throwable/g60_antitank_seeker/detonation')
                elif case == 'zone':
                    sim.emit('entity_zone_damaged', local_attacker=True, zones=self.table(self.table(before=30, after=5)), **victim)
                else:
                    sim.emit('entity_damaged', local_attacker=True, health=0 if case == 'lethal' else 12,
                             entity=self.table(is_valid=lambda handle: False), **victim)
                if case not in ('lethal', 'vanished'):
                    sim.emit('entity_died', local_killer=False, position=origin,
                             killer_entity=ally.entity if case == 'teammate_finish' else None, **victim)
                self.credit(1)
                sim.step(.02)
                self.assertIn('击杀确认', sim.words())
                self.assertNotIn('吐酸泰坦', sim.words())
                self.kill(72, killer_peer=me.peer)
                sim.step(.02)
                sim.step(.12)
                sim.step(.2)
                self.assertEqual(sim.tones, [('kill', 85)])
                self.assertIn('消灭武斗虫', sim.words())
                self.assertFalse(any('泰坦' in word or '连杀' in word or '击杀确认' in word for word in sim.words()))

    def test_squad_shared_strike_and_personal_multikill(self):
        sim = self.sim
        me, ally = self.squad()
        origin = self.table(x=0, y=0, z=0)
        for player in (ally, me):
            sim.emit('explosion', local_player=player.is_local, player=player, creditor_peer=player.peer,
                     position=origin, name='throwable/g60_antitank_seeker/detonation')
        for target in range(81, 86):
            sim.emit('entity_died', entity_id=target, name='hive_lord', enemy=True,
                     killer_peer=ally.peer, killer=ally, local_killer=False, position=origin)
        sim.emit('player_kill_credited', player=ally, kills=5, total=91, frame=45)
        self.credit(4, ('throwable/g60_antitank_seeker/detonation', 4))
        sim.step(.01)
        for target in range(91, 95):
            self.kill(target, killer_peer=me.peer)
            sim.emit('entity_died', entity_id=target, name='warrior_base', enemy=True, killer=me, local_killer=True)
        sim.step(.02)
        for tick in range(6):
            sim.step(.12)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY] * 4)
        self.assertEqual(self.score(), 100)
        self.assertIn('4 连杀', sim.words())
        self.assertIn('武斗虫 x4', sim.words())
        self.assertNotIn('霸王虫', sim.words())
        self.assertEqual(self.sources(), ['追踪反坦克'])

    def test_squad_join_drops_pending_weak_evidence(self):
        sim = self.sim
        sim.emit('entity_damaged', entity_id=81, enemy=True, name='strider', health=0, local_attacker=True)
        me = self.table(is_local=True, peer='1010101010101010')
        ally = self.table(is_local=False, peer='2020202020202020')
        sim.data.players = lambda: self.table(me, ally)
        self.credit(1)
        sim.step(.01)
        sim.data.players = lambda: self.table(me)
        sim.step(.2)
        self.assertIn('击杀确认', sim.words())
        self.assertNotIn('吐酸泰坦', sim.words())
        self.assertEqual(sim.sound_keys, [NORMAL_KEY])

    def test_credits_attribution(self):
        sim = self.sim
        for timing in ('stats_only', 'same_frame', 'stats_late', 'stats_first'):
            self.reset()
            if timing == 'stats_first':
                self.credit(2, (ORBITAL, 2))
                sim.step()
            if timing != 'stats_only':
                self.kill(1)
                self.kill(2)
            if timing == 'stats_late':
                sim.step()
            if timing != 'stats_first':
                self.credit(2, (ORBITAL, 2))
            sim.step()
            self.assertEqual(self.sources(), ['轨道精准打击'], timing)
            sim.step(.1)
            sim.step(.12)
            self.assertEqual(sim.tones, [('kill', 85)] * 2)
            self.assertEqual(self.score(), 50)
        self.reset()
        self.credit(2, (SENTRY, 1), (ORBITAL, 1))
        sim.step()
        self.assertFalse(self.sources())
        self.reset()
        self.credit(2, (SENTRY, 1), missing=1)
        sim.step()
        self.assertFalse(self.sources())
        self.reset()
        self.kill(1, killer_name=SENTRY)
        self.kill(2)
        self.credit(2, (ORBITAL, 2))
        sim.step()
        self.assertEqual(self.sources(), ['机枪哨戒炮'])

    def test_g60_multi_kill(self):
        sim = self.sim
        origin = self.table(x=0, y=0, z=0)
        for target in range(1, 5):
            sim.emit('entity_died', entity_id=target, enemy=True, local_killer=False, name='warrior_base',
                     position=self.table(x=target * 3, y=0, z=0))
        sim.emit('explosion', local_player=True, name='throwable/g60_antitank_seeker/detonation', position=origin)
        sim.step()
        self.assertFalse(sim.calls)
        self.credit(4, missing=4)
        sim.step()
        self.assertEqual(self.sources(), ['推定·追踪反坦克'])
        self.assertIn('武斗虫 x4', sim.words())
        for index in range(1, 5):
            sim.step(.115)
            self.assertEqual(len(sim.tones), index)
            self.assertEqual(sim.stamps()[-1][:2], ('hollow', 45))

    def test_hit_kinds(self):
        sim = self.sim
        for name, after, color in [('head', 15, (255, 255, 255)), ('right_arm_weakspot', 15, (44, 255, 205)),
                                   ('left_gun_weakspot', 0, (250, 215, 66)), ('armour', 0, (250, 215, 66))]:
            self.reset()
            zones = self.table(self.table(name=name, before=20, after=after))
            for event in ('entity_zone_damaged', 'entity_damaged'):
                sim.emit(event, local_attacker=True, enemy=True, entity_id=1, zones=zones)
            sim.step()
            self.assertEqual(sim.tones, [('hit', 26)])
            self.assertEqual({line[-1][:3] for line in self.lines()}, {color})
            self.assertFalse(sim.words() or sim.stamps())
        self.reset()
        sim.emit('entity_zone_damaged', enemy=True, local_attacker=True, zones=self.table(self.table(before=0, after=10)))
        sim.emit('entity_zone_damaged', enemy=True, local_attacker=False, zones=zones)
        sim.step()
        self.assertFalse(sim.calls or sim.tones)
        sim.emit('entity_damaged', enemy=True, local_attacker=True, damage=2, zones=self.table(self.table(name='weakpoint')))
        sim.step()
        self.assertEqual(self.lines()[-1][-1][:3], (44, 255, 205))
        sim.change('hitKinds', False)
        sim.step()
        self.assertEqual(self.lines()[-1][-1][:3], (218, 17, 60))

    def test_elite_animation(self):
        sim = self.sim
        sim.change('iconPosition', 1)
        sim.change('feed', False)
        for body, lines, amount in [('warrior_base', 0, 25), ('strider', 20, 250), ('hive_lord', 28, 1000)]:
            self.reset()
            self.kill(1, body)
            sim.step()
            self.assertFalse(sim.stamps() or sim.tones)
            sim.step(.09)
            self.assertEqual(len(self.lines()), lines)
            sim.step(.09)
            self.assertEqual(self.text(f'+{amount}分数')[4], 15 if lines else 13)
            self.assertEqual(sim.tones, [('kill', 85)])
            sim.step(.4)
            self.assertFalse(self.lines())
            sim.step(.58)
            self.assertEqual(bool(sim.stamps()), bool(lines))
            sim.step(.12)
            self.assertFalse(sim.stamps())
        for option, value, default in [('eliteFx', False, True), ('flashReduction', 100, 0)]:
            self.reset()
            sim.change(option, value)
            sim.font = False
            self.kill(1, 'hive_lord')
            sim.step()
            sim.step(.09)
            self.assertFalse(self.lines())
            self.assertTrue(sim.stamps())
            self.assertFalse(sim.words())
            self.assertEqual(sim.tones, [('kill', 85)])
            sim.change(option, default)

    def test_stat_only_no_placeholder_or_guessed_species(self):
        sim = self.sim
        for count in (1, 4):
            self.reset()
            sim.emit('entity_spawned', entity_id=11, type=GUARD_TYPE, enemy=True)
            self.credit(count, missing=count)
            label = '击杀确认' + (f' x{count}' if count > 1 else '')
            for tick in range(51):
                sim.step(.1)
                self.assertIn(label, sim.words())
                self.assertFalse(any('未识别' in word or '未知' in word or '狂暴武斗虫' in word for word in sim.words()))
                if tick == 5:
                    self.assertEqual(sim.words().count(label), 2)
                    self.assertIn(f'+{25 * count}分数', sim.words())
            self.assertEqual(sim.tones, [('kill', 85)] * count)
            sim.step(.25)
            self.assertFalse(sim.calls)

    def test_credit_followed_by_late_evidence(self):
        sim = self.sim
        guard = dict(entity_id=71, enemy=True, type=GUARD_TYPE)
        for case in ('vanish', 'lethal', 'unowned_death', 'confirmed', 'zone', 'reverse'):
            with self.subTest(case=case):
                self.reset()
                valid = [True]
                if case in ('vanish', 'unowned_death', 'confirmed'):
                    sim.emit('entity_damaged', local_attacker=True, health=20,
                             entity=self.table(is_valid=lambda handle: valid[0]), **guard)
                if case == 'zone':
                    sim.emit('entity_zone_damaged', local_attacker=True, zones=self.table(self.table(before=50, after=25)), **guard)
                if case == 'reverse':
                    sim.emit('entity_died', local_killer=False, **guard)
                self.credit(1)
                sim.step(.01)
                sim.step(.1)
                if case == 'vanish':
                    valid[0] = False
                if case in ('unowned_death', 'confirmed'):
                    sim.step(.4)
                if case in ('unowned_death', 'zone'):
                    sim.emit('entity_died', local_killer=False, **guard)
                if case == 'confirmed':
                    sim.emit('entity_killed', local_killer=True, **guard)
                if case in ('lethal', 'reverse'):
                    sim.emit('entity_damaged', local_attacker=True, health=0 if case == 'lethal' else 12, **guard)
                sim.step(.06)
                sim.step(.2)
                self.assertIn('狂暴武斗虫', sim.words())
                self.assertIn('消灭狂暴武斗虫', sim.words())
                self.assertNotIn('击杀确认', sim.words())
                sim.emit('kill_attributed', victim_id=71, victim_type=GUARD_TYPE, local_killer=True, enemy=True)
                sim.step(.15)
                self.assertNotIn('2 连杀', sim.words())
                self.assertEqual(sim.tones, [('kill', 85)])

    def test_unrelated_deaths_cannot_fill_old_credit(self):
        sim = self.sim
        for case in ('foreign', 'zone_only', 'revived_zone', 'charger', 'still_alive', 'spawn_only'):
            with self.subTest(case=case):
                self.reset()
                body = dict(entity_id=28, enemy=True, name='charger' if case == 'charger' else 'warrior_tier_2_guard')
                sim.emit('entity_spawned', **body)
                if case in ('zone_only', 'revived_zone', 'charger'):
                    sim.emit('entity_zone_damaged', local_attacker=True,
                             zones=self.table(self.table(before=0 if case == 'revived_zone' else 40, after=20)), **body)
                if case in ('foreign', 'still_alive'):
                    sim.emit('entity_damaged', local_attacker=True, health=12, entity=self.table(is_valid=lambda handle: True), **body)
                self.credit(1)
                sim.step()
                if case in ('foreign', 'revived_zone', 'charger', 'spawn_only'):
                    sim.emit('entity_died', local_killer=False, killer_peer='OTHER' if case == 'foreign' else None, **body)
                sim.step(.15)
                sim.step(.38)
                self.assertIn('击杀确认', sim.words())
                self.assertFalse(any('武斗虫' in word or '强袭虫' in word for word in sim.words()))
                self.kill(82, 'hunter_base')
                sim.step(.01)
                sim.step(.2)
                self.assertIn('2 连杀', sim.words())
                self.assertIn('追猎虫', sim.words())
                self.assertEqual(sim.tones, [('kill', 85)] * 2)

    def test_credit_corrects_only_matching_batch(self):
        sim = self.sim
        sim.emit('entity_damaged', entity_id=21, local_attacker=True, enemy=True, name='strider', health=22)
        self.credit(1, (ORBITAL, 1))
        sim.step()
        sim.step(.1)
        sim.step(.38)
        self.credit(1, (SENTRY, 1))
        sim.step(.01)
        sim.emit('entity_killed', entity_id=21, local_killer=True, enemy=True, name='strider', killer_name=ORBITAL)
        sim.step(.02)
        sim.step(.22)
        self.assertIn('2 连杀', sim.words())
        self.assertEqual(self.score(), 275)
        self.assertIn('消灭吐酸泰坦', sim.words())
        self.assertEqual(self.text('机枪哨戒炮')[3], self.text('击杀确认')[3])
        self.assertEqual(self.text('轨道精准打击')[3], self.text('吐酸泰坦')[3])
        self.assertEqual(sim.tones, [('kill', 85)] * 2)

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_sound_choices_persist_independently(self):
        for option, choices in [('normalSound', ['03 磁轨闭锁', '原生 A']), ('heavySound', ['K 荣誉勋章', 'L 赏金兑现'])]:
            spec = self.sim.options['null_trace_02.' + option]
            self.assertEqual((spec.type, spec.default, list(spec.choices.values())), ('choice', 1, choices))
        for normal, normal_key in enumerate(('kill_rail', 'kill'), 1):
            for heavy, heavy_key in enumerate(('kill_heavy', 'kill_heavy_l'), 1):
                with self.subTest(normal=normal, heavy=heavy):
                    self.sim.change('normalSound', normal)
                    self.sim.change('heavySound', heavy)
                    self.sim.change('flashReduction', 37)
                    self.sim.change('iconPosition', 3)
                    self.sim.change('resetIconPosition', True)
                    self.sim.step()
                    self.sim = sim = Sim(self.sim.saved)
                    self.assertFalse(sim.calls or sim.sound_keys)
                    self.assertEqual(sim.saved['null_trace_02.iconPosition'], 2)
                    for target, body in enumerate(('warrior_base', 'annihilator_tank', 'warrior_big',
                                                   'strider', 'shrieker', 'hive_lord'), 1):
                        self.kill(target, body)
                    sim.step(.01)
                    for index in range(6):
                        sim.step(.115 if index else .09)
                        self.assertEqual(len(self.skulls()), index + 1)
                        self.assertGreater(self.skulls()[-1][3], 780)
                        self.assertAlmostEqual(self.skulls()[-1][4], 30+15*.63)
                    sim.step(.3)
                    self.assertEqual(sim.sound_keys, [normal_key, heavy_key] * 3)

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_preview_buttons_play_selected_sound_once(self):
        sim = self.sim
        keys = [key.split('.')[-1] for key in sim.options]
        self.assertEqual(keys[:4], ['normalSound', 'previewNormal', 'heavySound', 'previewHeavy'])
        sim.change('confirmVolume', 67)
        sim.change('confirmDelay', 250)
        expected = []
        for option, button, cues in [('normalSound', 'previewNormal', ('kill_rail', 'kill')),
                                     ('heavySound', 'previewHeavy', ('kill_heavy', 'kill_heavy_l'))]:
            spec = sim.options['null_trace_02.' + button]
            self.assertEqual((spec.type, spec.default), ('toggle', False))
            for index, cue in enumerate(cues, 1):
                sim.change(option, index)
                sim.step()
                self.assertEqual(sim.previews, expected)
                for press in range(2):
                    sim.change(button, True)
                    spec.change(True)
                    sim.step(0)
                    self.assertIs(sim.saved['null_trace_02.' + button], False)
                    expected.append((cue, 67))
                    self.assertEqual(sim.previews, expected)
                    sim.step(.03)
                    self.assertEqual(sim.previews, expected)
                    self.assertFalse(sim.calls or sim.tones)
        sim.step(2)
        self.assertEqual(sim.previews, expected)
        self.assertEqual(set(sim.stopped_roles), {'preview'})
        self.assertFalse(sim.words() or sim.stamps() or sim.sound_keys)

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_preview_ignores_saved_flags_mute_and_stale_clicks(self):
        sim = Sim({'null_trace_02.previewNormal': True, 'null_trace_02.previewHeavy': True,
                   'null_trace_02.normalSound': 2, 'null_trace_02.heavySound': 2})
        for button in ('previewNormal', 'previewHeavy'):
            self.assertIs(sim.saved['null_trace_02.' + button], False)
        sim.change('confirmVolume', 0)
        sim.change('previewNormal', True)
        sim.step()
        sim.change('confirmVolume', 48)
        sim.step()
        self.assertFalse(sim.previews or sim.calls or sim.tones)
        sim.available = False
        sim.change('previewHeavy', True)
        sim.step()
        sim.change('confirmVolume', 0)
        sim.change('confirmVolume', 48)
        sim.available = True
        sim.step()
        self.assertFalse(sim.previews)
        sim.available = False
        sim.change('previewNormal', True)
        sim.step()
        sim.available = True
        sim.step(1.1)
        self.assertFalse(sim.previews)
        stale = sim.options['null_trace_02.previewNormal'].change
        sim.change('previewHeavy', True)
        sim.mod.on_disable()
        sim.mod.on_enable()
        sim.step()
        stale(True)
        sim.step()
        self.assertFalse(sim.previews)
        sim.change('previewHeavy', True)
        sim.step()
        self.assertEqual(sim.previews, [('kill_heavy_l', 48)])

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_preview_retries_without_mission_or_hud(self):
        sim = self.sim
        sim.emit('mission_ended')
        sim.env.MDL3.gui = None
        sim.online = False
        sim.available = False
        sim.change('previewNormal', True)
        sim.step()
        self.assertFalse(sim.previews)
        self.assertIs(sim.saved['null_trace_02.previewNormal'], False)
        sim.available = True
        play = sim.audio.play
        sim.audio.play = lambda *args: False
        sim.step(.1)
        sim.audio.play = play
        sim.step(.1)
        sim.step(.1)
        self.assertEqual(sim.previews, [('kill_rail', 85)])
        self.assertFalse(sim.calls or sim.tones)

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_preview_never_consumes_combat_feedback(self):
        sim = self.sim
        self.kill(1)
        self.kill(2, 'strider')
        sim.step(.01)
        sim.change('previewHeavy', True)
        sim.step(.09)
        self.assertEqual(sim.sound_keys, ['kill_rail'])
        self.assertEqual(len(self.skulls()), 1)
        sim.change('previewNormal', True)
        sim.step(.115)
        self.assertEqual(sim.sound_keys, ['kill_rail', 'kill_heavy'])
        self.assertEqual(sim.previews, [('kill_heavy', 85), ('kill_rail', 85)])
        self.assertEqual(len(self.skulls()), 2)
        self.assertIn('2 连杀', sim.words())
        sim.step(.25)
        self.assertEqual(len(sim.tones), 2)
        self.assertEqual(len(sim.previews), 2)

    @unittest.skipUnless(variant == 'Unified', 'requires the selectable sound bank')
    def test_change_sound_during_multikill(self):
        sim = self.sim
        for target, body in enumerate(('warrior_base', 'strider') * 2, 1):
            self.kill(target, body)
        sim.step(.01)
        sim.step(.09)
        sim.step(.115)
        self.assertEqual(sim.sound_keys, ['kill_rail', 'kill_heavy'])
        sim.change('normalSound', 2)
        sim.change('heavySound', 2)
        sim.step(.115)
        sim.step(.115)
        self.assertEqual(sim.sound_keys, ['kill_rail', 'kill_heavy', 'kill', 'kill_heavy_l'])
        self.assertEqual(len(self.skulls()), 4)

    @unittest.skipUnless(HAS_HEAVY, 'requires a separate heavy kill cue')
    def test_mixed_kills_use_individual_cues(self):
        sim = self.sim
        enemies = [('warrior_base', ''), ('charger_behemoth', 'heavy'), ('shrieker', 'air'),
                   ('annihilator_tank', 'heavy'), ('warrior_big', 'medium'), ('strider', 'elite'),
                   ('hive_lord', 'boss'), ('warrior_base', '')]
        for target, (body, tier) in enumerate(enemies, 1):
            self.kill(target, body)
            self.kill(target, body)
        sim.step()
        self.assertFalse(sim.sound_keys)
        for index, (body, tier) in enumerate(enemies):
            sim.step(.115 if index else .09)
            self.assertEqual(sim.stamps()[-1][:2], ('hollow' + tier, 45))
            self.assertEqual(len(sim.sound_keys), index + 1)
        sim.step(.3)
        self.assertEqual(sim.sound_keys, [NORMAL_KEY, 'kill_heavy', NORMAL_KEY, 'kill_heavy', NORMAL_KEY,
                                          'kill_heavy', 'kill_heavy', NORMAL_KEY])

    @unittest.skipUnless(HAS_HEAVY, 'requires a separate heavy kill cue')
    def test_heavy_credit_correction_and_retry(self):
        sim = self.sim
        sim.change('eliteFx', False)
        sim.change('flashReduction', 100)
        self.credit(4)
        sim.step()
        self.kill(10, 'annihilator_tank')
        sim.step(.09)
        self.assertEqual(sim.sound_keys, ['kill_heavy'])
        sim.available = False
        sim.step(.115)
        self.assertEqual(sim.sound_keys, ['kill_heavy'])
        self.kill(11, 'strider')
        sim.available = True
        sim.step(.02)
        self.assertEqual(sim.sound_keys, ['kill_heavy', 'kill_heavy'])
        sim.step(.115)
        self.kill(12, 'charger_behemoth')
        sim.step(.01)
        sim.step(.115)
        sim.step(.25)
        self.assertEqual(sim.sound_keys, ['kill_heavy', 'kill_heavy', NORMAL_KEY, NORMAL_KEY])
        self.reset()
        self.kill(13, 'hive_lord')
        sim.step()
        sim.change('confirmVolume', 0)
        sim.step(.09)
        self.assertEqual(sim.stamps()[-1][0], 'solidboss')
        self.assertFalse(sim.sound_keys)

    def test_release_assets(self):
        with ZipFile(output / package_name(variant)) as current, ZipFile(output / 'Marathon-Kill-Feedback-Mod-v0.5.3.zip') as old:
            self.assertIsNone(current.testzip())
            old_id = json.loads(old.read('manifest.json'))['Guid']
            current_id = json.loads(current.read('manifest.json'))['Guid']
            if variant in HEAVY:
                self.assertNotEqual(old_id, current_id)
                self.assertEqual(len({VARIANTS[key][0] for key in HEAVY}), len(HEAVY))
            else:
                self.assertEqual(old_id, current_id)
            self.assertEqual(set(current.namelist()), set(old.namelist()))
            for path in current.namelist():
                if path not in ('manifest.json', prefix):
                    self.assertEqual(old.read(path), current.read(path), path)
            for key in ('hit', 'down', 'kill'):
                self.assertIn(base64.b64encode(clips[key]), old.read(prefix))


class ShowcaseTests(unittest.TestCase):
    def start(self, sim):
        sim.change('demoShowcase', True)
        sim.step(0)
        self.assertIs(sim.saved['null_trace_02.demoShowcase'], False)

    def test_palette_preview_and_live_feed(self):
        sim = Sim()
        option = sim.options['null_trace_02.theme']
        self.assertEqual((option.label, option.default), ('配色主题', 1))
        self.assertEqual(list(option.choices.values()), ['马拉松洋红','酸绿终端','超级地球金','冷青护眼'])
        primary = [(255,22,91), (198,255,0), (255,232,0), (86,216,255)]
        players = [(222,255,22), (240,248,255), (255,255,255), (218,236,245)]
        sources = [(96,247,216), (112,255,214), (255,218,92), (148,242,228)]
        for theme in (2,3,4,1):
            sim.change('theme', theme)
            sim.step(.01)
            self.assertEqual(len(sim.icon_images()), 3)
            self.assertEqual(sim.icon_images()[0][-1][:3], primary[theme-1] if theme != 1 else sources[0])
            sim.step(2)
            self.assertFalse(sim.calls or sim.tones)
        self.start(sim)
        for delta in (.72,.33,.37,.25):
            sim.step(delta)
        for theme in (1,2,3,4,1):
            sim.change('theme', theme)
            sim.step(.01)
            colors = {call[1]:call[-1][:3] for call in sim.calls if call[0]=='text'}
            self.assertEqual(colors['武斗虫'], primary[theme-1])
            self.assertEqual(colors['绝地潜兵'], players[theme-1])
            self.assertEqual(colors['飞鹰空袭'], sources[theme-1])
        self.assertEqual(colors['TRIPLE KILL'], (255,84,141))
        self.assertEqual(colors['+250分数'], (255,104,156))
        self.assertTrue({(12,24,34),(14,15,27),(16,17,26),(21,23,34)} <=
                        {call[-1][:3] for call in sim.calls if call[0]=='rect'})

    def test_flash_keys_and_hit_color_independence(self):
        keys = [(255,255,251),(255,251,249),(255,239,247),(255,213,237),
                (255,49,122),(255,38,110),(255,30,107),(255,24,94)]
        for theme, primary in enumerate(((255,22,91),(198,255,0),(255,232,0),(86,216,255)), 1):
            sim = Sim({'null_trace_02.theme':theme,'null_trace_02.iconPosition':1})
            self.start(sim)
            for delta, color in ((0,(255,255,255)),(.22,(44,255,205)),(.22,(250,215,66))):
                sim.step(delta)
                self.assertEqual([call[-1][:3] for call in sim.calls], [color]*4)
            sim.step(.28)
            for frame, color in enumerate(keys):
                if frame: sim.step(1/30)
                actual = sim.icon_images()[-1][-1][:3]
                if theme == 1: self.assertEqual(actual, color)
                elif frame == 0: self.assertEqual(actual, (255,255,255))
                elif frame == 7: self.assertEqual(actual, primary)
            sim.step(1/30)
            self.assertEqual(sim.icon_images()[-1][-1][:3], primary)

    def test_ship_timeline_and_audio(self):
        sim = Sim()
        sim.emit('mission_ended')
        self.start(sim)
        for delta in (0,.22,.22):
            sim.step(delta)
            self.assertEqual([cmd[0] for cmd in sim.calls], ['line']*4)
        sim.step(.28)
        self.assertIn('武斗虫', sim.words())
        sim.step(.18)
        self.assertIn('+25分数', sim.words())
        sim.step(.15)
        self.assertTrue({'2 连杀','强袭虫','飞鹰空袭'} <= set(sim.words()))
        sim.step(.37)
        self.assertTrue({'3 连杀','吐酸泰坦','TRIPLE KILL'} <= set(sim.words()))
        self.assertGreaterEqual(sum(cmd[0]=='line' for cmd in sim.canvases[-1].calls), 20)
        sim.step(.2)
        self.assertEqual([stamp[0] for stamp in sim.stamps()], ['solid','solidheavy','solidelite'])
        self.assertIn('累计 +375分数', sim.words())
        sim.step(.93)
        self.assertIn('3 KILL STREAK   /   +375 PTS', sim.words())
        self.assertFalse(sim.stamps())
        sim.step(.9)
        self.assertFalse(sim.calls)
        heavy = 'kill_heavy' if HAS_HEAVY else NORMAL_KEY
        self.assertEqual(sim.sound_keys, ['hit']*3+[NORMAL_KEY,heavy,heavy])
        self.assertEqual(sim.tones, [('hit',26)]*3+[('kill',85)]*3)
        self.assertEqual(sim.pitches[:4], [None]*3 + [1.0])
        self.assertAlmostEqual(sim.pitches[4], 1 + .08/11)
        self.assertAlmostEqual(sim.pitches[5], 1 + .16/11)
        sim.kill(1)
        sim.step(.3)
        self.assertFalse(sim.calls)

    def test_offline_mute_and_live_controls(self):
        for audio in ('muted','absent','not_ready'):
            sim = Sim()
            sim.online = False
            if audio == 'absent': sim.env.MDL3.audio = None
            if audio == 'not_ready': sim.available = False
            if audio == 'muted':
                sim.change('confirmVolume',0)
                sim.change('hitVolume',0)
            self.start(sim)
            self.assertEqual(len(sim.calls),4)
            sim.change('markScale',1.5)
            sim.change('cornerScale',1)
            sim.step(.22)
            self.assertEqual(abs(sim.calls[0][1]-960),15)
            for delta in (.5,.33,.37,.2): sim.step(delta)
            self.assertIn('TRIPLE KILL',sim.words())
            sim.change('feedHeight',550)
            sim.change('receiptHeight',850)
            sim.change('stackIcons',False)
            sim.change('flashReduction',100)
            sim.step(.01)
            self.assertEqual(len(sim.stamps()),1)
            positions = {cmd[1]:cmd[3] for cmd in sim.calls if cmd[0]=='text'}
            self.assertEqual((positions['吐酸泰坦'],positions['+25分数']), (550,850))
            sim.change('summary',False)
            sim.step(1)
            self.assertFalse(any('STREAK' in word for word in sim.words()))
            sim.step(1)
            self.assertFalse(sim.calls or sim.tones)

    @unittest.skipUnless(variant == 'Unified', 'requires sound choices')
    def test_live_demo_sound_choices_and_volumes(self):
        sim = Sim()
        sim.change('hits',False)
        self.start(sim)
        self.assertFalse(sim.calls or sim.tones)
        sim.change('hits',True)
        sim.change('hitVolume',13)
        sim.step(.22)
        sim.change('normalSound',2)
        sim.change('confirmVolume',42)
        sim.step(.5)
        sim.change('heavySound',2)
        sim.change('confirmVolume',65)
        sim.step(.33)
        sim.change('confirmVolume',0)
        sim.step(.37)
        self.assertEqual(sim.sound_keys,['hit','hit','kill','kill_heavy_l'])
        self.assertEqual(sim.tones,[('hit',13),('hit',13),('kill',42),('kill',65)])
        self.assertFalse(sim.previews)
        self.assertIn('TRIPLE KILL',sim.words())

    def test_all_interrupts_and_real_kill_isolation(self):
        for event in ('entity_killed','entity_damaged','entity_zone_damaged','player_kill_credited',
                      'mission_started','mission_ended'):
            sim = Sim()
            self.start(sim)
            sim.step(.72)
            sim.emit(event)
            sim.step(.01)
            self.assertFalse(sim.calls,event)
            sim.step(1)
            self.assertFalse(sim.calls,event)
            self.assertEqual(len(sim.tones),4)
        sim = Sim()
        self.start(sim)
        sim.step(.72)
        sim.step(.33)
        sim.kill(1)
        sim.step(.01)
        sim.step(.2)
        self.assertNotIn('强袭虫',sim.words())
        self.assertNotIn('2 连杀',sim.words())
        self.assertEqual([name for name, size, alpha in sim.stamps() if not name.startswith('flare')], ['hollow'])
        sim.step(.2)
        self.assertEqual([name for name, size, alpha in sim.stamps()], ['solid'])


class LayerTests(unittest.TestCase):
    def test_reticle_in_place_and_clear_once(self):
        sim = Sim()
        sim.hit()
        sim.step()
        self.assertEqual([canvas.layer for canvas in sim.canvases], [76,78,80])
        reticle, feed, effects = sim.canvases
        before = reticle.calls
        counts = [canvas.stats['rebuilds'] for canvas in sim.canvases]
        self.assertEqual(counts, [1,0,0])
        sim.step(.04)
        self.assertNotEqual(before,reticle.calls)
        self.assertEqual([canvas.stats['rebuilds'] for canvas in sim.canvases],counts)
        sim.step(.4)
        sim.step(.4)
        self.assertEqual(reticle.stats['clear'],1)
        self.assertFalse(feed.drawn or reticle.drawn or effects.drawn)

    def test_feed_retention_cache_and_top_layer(self):
        sim = Sim({'null_trace_02.iconPosition':1})
        sim.kill(1)
        sim.step(.01)
        sim.step(.1)
        sim.step(.13)
        reticle, feed, effects = sim.canvases
        stable = feed.stats.copy(),reticle.stats.copy()
        rebuilds = effects.stats['rebuilds']
        measures = effects.stats['measure']
        for frame in range(180): sim.step(1/60)
        self.assertEqual(stable,(feed.stats,reticle.stats))
        self.assertGreater(effects.stats['rebuilds'],rebuilds)
        self.assertEqual(effects.stats['measure'],measures)
        self.assertLessEqual(measures+feed.stats['measure'],4)
        sim.width = 2560
        sim.step()
        self.assertGreater(feed.stats['rebuilds'], stable[0]['rebuilds'])
        self.assertEqual(reticle.stats, stable[1])
        sim.font = False
        sim.step()
        self.assertFalse(sim.calls)
        sim.font = True
        sim.step()
        self.assertGreater(effects.stats['measure'],measures)
        sim.step(2.1)
        self.assertFalse(sim.calls)

    def test_receipt_plateau_skips_and_invalidates(self):
        sim = Sim({'null_trace_02.iconPosition':1})
        sim.kill(1)
        sim.step(.01)
        sim.step(.1)
        for frame in range(12): sim.step(.1)
        effects = sim.canvases[2]
        retained = effects.calls
        self.assertIn('+25分数', sim.words())
        stable = effects.stats.copy()
        for frame in range(180): sim.step(1/60)
        self.assertEqual(effects.stats, stable)
        self.assertIs(effects.calls, retained)
        for key, value in (('receiptHeight',850),('rollXp',False),('eliteFx',False),('flashReduction',50)):
            before = effects.stats['finish']
            sim.change(key,value)
            sim.step()
            sim.step()
            self.assertEqual(effects.stats['finish'],before+1)
        self.assertEqual(next(cmd[3] for cmd in effects.calls if cmd[0]=='text'),850)
        sim.change('receipts',False)
        sim.step()
        self.assertFalse(effects.calls)
        sim.change('receipts',True)
        sim.step()
        self.assertTrue(effects.calls)
        before = effects.stats['finish']
        sim.step(.4)
        sim.step(.05)
        self.assertEqual(effects.stats['finish'],before+2)
        sim.step(.5)
        self.assertFalse(effects.calls)

    def test_rebuilds_once_per_nonempty_layer_per_frame(self):
        sim = Sim({'null_trace_02.confirmDelay':0})
        sim.kill(1)
        sim.step(.01)
        reticle, feed, effects = sim.canvases
        self.assertFalse(reticle.drawn)
        self.assertTrue(feed.drawn and effects.drawn)
        for expected in range(1,5):
            self.assertEqual([canvas.stats['rebuilds'] for canvas in sim.canvases], [0,expected,expected])
            sim.step(.03)
        sim.emit('mission_ended')
        sim.step()
        self.assertFalse(sim.calls)
        self.assertEqual([canvas.stats['rebuilds'] for canvas in sim.canvases], [0,5,5])

    def test_measure_cache_capacity(self):
        sim = Sim()
        for target in range(132):
            sim.emit('mission_started')
            sim.emit('entity_killed', entity_id=target+1, enemy=True, local_killer=True,
                     display_name='目标' + str(target))
            sim.step(.01)
            sim.step(.25)
        feed = sim.canvases[1]
        self.assertGreaterEqual(feed.stats['measure'],134)
        self.assertLess(feed.stats['measure'],140)

    def test_gui_swap_and_cleanup(self):
        sim = Sim()
        sim.kill(1)
        sim.step(.01)
        sim.step(.3)
        original = list(sim.canvases)
        sim.env.MDL3.gui = sim.runtime.table(api=1,canvas=sim.env.MDL3.gui.canvas)
        sim.step()
        self.assertTrue(all(canvas.destroyed for canvas in original))
        self.assertEqual(len(sim.canvases),6)
        self.assertTrue(all(canvas.stats['measure'] for canvas in sim.canvases
                            if canvas.layer != 76 and not canvas.destroyed))
        sim.mod.on_disable()
        self.assertTrue(all(canvas.destroyed for canvas in sim.canvases))
        self.assertFalse(sim.calls)


if __name__ == '__main__':
    unittest.main(verbosity=2)
