-- HD2-Addon: mods/vectorlab/null_trace
local mod = {name = '@MOD_NAME@', version = '@VERSION@'}
local menuName = '@MENU_NAME@'
local owner = 'mods/vectorlab/null_trace'
local images = owner .. '/img/'
local bank = require('sounds')
local config = {
    theme = 1, demoShowcase = false,
    hits = true, down = true, structures = true, feed = true, receipts = true,
    milestones = true, sources = true, hitKinds = true, rollXp = true, summary = true, eliteFx = true,
    hitVolume = 26, killVolume = 61, confirmVolume = 85, confirmDelay = 90,
    streakPitch = true, burstCadence = true,
    normalSound = 1, heavySound = 1, markScale = 1, cornerScale = 0.8, flashReduction = 0,
    feedHeight = 732, receiptHeight = 780, stackIcons = true, streakWindow = 3,
    resetIconPosition = false, previewNormal = false, previewHeavy = false
}
local positionDefaults = {iconPosition = 2, iconX = 50, iconY = 50}
for key, value in pairs(positionDefaults) do config[key] = value end
local iconPreviewUntil = 0
local receiptSpacing = 25
local iconRow, rowLimit = {}, 10
local function stacking()
    return config.iconPosition == 2 and config.stackIcons
end

local function flashScale()
    return (100 - config.flashReduction) / 100
end

local options = {
    {'theme', '配色主题', '切换击杀反馈配色方案。不影响命中分色逻辑。',
        choices = {'马拉松洋红', '酸绿终端', '超级地球金', '冷青护眼'}},
    {'demoShowcase', '一键试演反馈', '按一下在当前画面（含驱逐舰）完整演示命中、连杀、击杀栏、分数、精英边框与结算，随后自动复位。随时可用，不影响战局。'},
    {'hits', '命中标记', '显示准心四角命中提示。'},
    {'hitKinds', '命中分色', '普通命中白色、明确弱点青绿、破甲或部位摧毁黄色。关闭恢复旧版配色。'},
    {'down', '击倒反馈', '敌人倒地时播放。强袭虫濒死只显示命中，等待本体死亡确认。'},
    {'structures', '破坏巢穴与据点', '摧毁构筑者、虫族巢穴与光能族飞船时触发重甲音效与加分反馈。严格区分归属，避免误计队友破坏。'},
    {'feed', '左侧击杀栏', '击杀标随每次击杀音闪动，连杀越高闪光越弱，断连后恢复。'},
    {'sources', '战备击杀来源', '显示已识别的战备来源；附近爆炸推断标为推定。无法确认时保持原样。'},
    {'receipts', '模拟分数提示', '显示分级击杀分数和连杀合计。仅用于反馈，不产生实际分数或经验。'},
    {'milestones', '连杀里程碑', '3、5、10、15、25、50 连杀提示；同帧跨过多档只显示最高档。'},
    {'rollXp', '分数数字滚动', '短暂滚动至真实的模拟得分。闪光减弱为 100% 时直接显示。'},
    {'summary', '连杀结束结算', '连杀结束后显示 0.8 秒总结。新一轮击杀开始时立即收起。'},
    {'eliteFx', '精英击杀动画', '精英和首领增加扩展边框、刻度及得分强调。闪光减弱为 100% 时不播放。'},
    {'streakWindow', '连杀间隔（秒）', '每次击杀重新计时，第二次起显示合计。击倒不计入连杀。', 1, 5, 0.5},
    {'flashReduction', '闪光减弱（%）', '0% 保持原效果，数值越大闪光越弱。100% 关闭爆闪、侧栏闪光和精英闪光，保留击杀图标。', 0, 100, 1},
    {'iconPosition', '击杀图标位置', '默认在分数下方。命中和击倒仍在准心。调整时静音预览 2 秒。',
        choices = {'准心居中', '分数下方', '自由定位'}},
    {'stackIcons', '横向堆叠击杀图标', '仅在分数下方生效。每次击杀向右追加一个图标，居中显示最近 10 个，断连后清空。关闭后只显示当前击杀。'},
    {'iconX', '自由定位 X（%）', '仅自由定位时生效。从左往右，50 居中。靠近屏幕边缘时自动留出动画空间。', 0, 100, .5},
    {'iconY', '自由定位 Y（%）', '仅自由定位时生效。从上往下，50 居中。靠近屏幕边缘时自动留出动画空间。', 0, 100, .5},
    {'resetIconPosition', '复位击杀图标位置', '打开一次即可恢复至分数下方，自由定位 X、Y 均恢复 50%。不改变其他设置，复位后自动关闭。'},
    {'markScale', '标记大小', '1.0 对应 1080p 录像的比例。', 0.4, 1.8, 0.1},
    {'cornerScale', '准心四角大小', '单独调整四角命中线和击杀光效，不改变骷髅大小。1.0 恢复原尺寸。', 0.5, 1.2, 0.05},
    {'hitVolume', '命中音量', '0 为静音。', 0, 100, 1},
    {'killVolume', '击倒音量', '敌人倒地时的提示音，0 为静音。', 0, 100, 1},
    {'confirmVolume', '击杀音量', '调到 0 静音并清空待播音效。', 0, 100, 1},
    {'streakPitch', '连杀音高爬升', '连杀时击杀音随连杀数平滑升调（1~12 杀），达成 5/10/15/25/50 连杀里程碑时给予稳重收尾音。需要 MDL3 Audio API 2。'},
    {'burstCadence', '大波次加速与合并', '待播击杀队列越长节奏越快（115ms→60ms），超过 15 声时自动合并为收尾重音并保留最高等级敌人音效，避免超大波次拖尾过长。'},
    {'confirmDelay', '击杀音画延迟（毫秒）', '击杀图标随击杀音逐次跳动。默认 90，侧栏和计分不延迟。', 0, 250, 10},
    {'feedHeight', '击杀栏纵坐标', '以 1080 高度为基准，从屏幕顶部算起。', 140, 980, 2},
    {'receiptHeight', '分数提示纵坐标', '以 1080 高度为基准，从屏幕顶部算起。', 660, 960, 2}
}
if bank.sounds.kill_rail and bank.sounds.kill_heavy_l then
    local previewHint = '按一下试听当前选中的音效，随后自动复位。使用击杀音量，音量为 0 时静音。'
    table.insert(options, 1, {'normalSound', '普通击杀音效', '轻型、中型和空中单位。默认 03 磁轨闭锁。',
        choices = {'03 磁轨闭锁', '原生 A'}})
    table.insert(options, 2, {'previewNormal', '试听普通击杀音效', previewHint, preview = 'normal'})
    table.insert(options, 3, {'heavySound', '重甲击杀音效', '重型、精英和首领。默认 K 荣誉勋章。',
        choices = {'K 荣誉勋章', 'L 赏金兑现'}})
    table.insert(options, 4, {'previewHeavy', '试听重甲击杀音效', previewHint, preview = 'heavy'})
end
local clock, nextAudioTry, nextSweep, nextMenuCheck = 0, 0, 0, 0
local menu, hostGui, surface, hostAudio, registered, hub
local menuBindings = {}
local soundPreview
local active, ended = true, false
local demo, demoRequested
local subscriptions, records, downed, killed = {}, {}, {}, {}
local pending, hit, flash, lastHit, lastSound = {}, nil, nil, -10, -10
local white = {255,255,255}
local themes = {
    {primary={255,22,91}, secondary={218,17,60}, soft={255,84,141}, emph={255,104,156},
     player={222,255,22}, source={96,247,216}, badge={12,24,34}, panel={14,15,27},
     body={16,17,26}, receipt={21,23,34}, down={255,50,65}, preview={96,247,216}},
    {primary={198,255,0}, secondary={132,220,0}, soft={224,255,102}, emph={214,255,76},
     player={240,248,255}, source={112,255,214}, badge={9,36,30}, panel={10,23,19},
     body={14,28,24}, receipt={18,32,29}, down={255,146,58}},
    {primary={255,232,0}, secondary={230,176,0}, soft={255,242,118}, emph={255,224,64},
     player=white, source={255,218,92}, badge={40,30,14}, panel={24,21,18},
     body={28,25,21}, receipt={34,31,27}, down={255,112,54}},
    {primary={86,216,255}, secondary={42,158,214}, soft={152,234,255}, emph={128,226,255},
     player={218,236,245}, source={148,242,228}, badge={10,32,44}, panel={9,18,32},
     body={12,23,38}, receipt={16,29,44}, down={255,115,133}}
}
local palette = themes[1]
local lastPlayer = '绝地潜兵'
local streak, settlement
local confirmations = {}
local toneInterval = .115
local burstCap = 15
local lastBeat = -10
local ledger
local light = {icon = '', points = 25}
local armored = {heavy = true, elite = true, boss = true}
local tiers = {}
local function registerTier(icon, points, names)
    local tier = {icon = icon, points = points}
    for name in names:gmatch('%S+') do tiers[name] = tier end
end
registerTier('medium', 50, [[
    侦察纵步者 喷气蹂躏者 崇高监视者 强化侦察纵步者 惑乱者 抚育喷涌虫 掠食追踪虫 新月监视者
    毒瘴喷涌虫 激进先锋 火箭蹂躏者 烈火蹂躏者 燃烧机枪蹂躏者 燃烧火箭蹂躏者 燃烧蹂躏者 监视者
    监视者幻象 粉碎者 肉瘤体 腐蚀喷涌虫 虫族指挥官 蹂躏者 追踪虫 重型蹂躏者 钻地喷涌虫 阿尔法指挥官
]])
registerTier('air', 75, '尖啸虫 孢子尖啸虫 守望者 刺魟 增援穿梭舰 炮舰 穿梭舰 运输船')
registerTier('heavy', 100, [[
    喷气巨型炙焰者 喷气巨型碾压者 巨兽级强袭虫 巨型抹煞者 巨型炙焰者 巨型烈焰轰炸者 巨型碾压者
    巨型者 强袭虫 御门者 战争纵步者 湮灭坦克 碎裂坦克 穿刺虫 腐蚀强袭虫 证真者 钻地强袭虫 铁幕坦克
]])
registerTier('elite', 250, '吐酸泰坦 孢子泰坦 移动工厂 噪轰引擎 猎杀器 利维坦 蟑龙')
registerTier('heavy', 150, '构筑者 虫族巢穴 尖啸虫巢 追踪虫巢 光能族飞船')
registerTier('elite', 250, '大型构筑者 泰坦虫巢')
registerTier('boss', 1000, '霸王虫')
local enemyTypes = {
    ['0002BA767DF856F3'] = '劫掠者',
    ['089833D2880D9E06'] = '燃烧机枪奇袭者',
    ['08E6FFC2474287BD'] = '监视者',
    ['09DFB04B2E578BC3'] = '燃烧火箭奇袭者',
    ['09FE0BE51A23396C'] = '惑乱者',
    ['09FE0BE51A2339F8'] = '惑乱者',
    ['0AB7B92B131C228C'] = '钻地强袭虫',
    ['0ADC9F9173AD8E1D'] = '无票者',
    ['10081ACEF6163EF6'] = '腐蚀武斗虫',
    ['137988CEA16458E2'] = '巨型碾压者',
    ['137988CEA16458F7'] = '巨型碾压者',
    ['1897BDD32105D2DC'] = '巨型炙焰者',
    ['19E18B46EC55D94A'] = '刺魟',
    ['19E18B46EC55D988'] = '刺魟',
    ['1A7FCDFF98C664B0'] = '强袭虫',
    ['1B5B9AC4F96B36E5'] = '燃烧机械统帅',
    ['1E66EE1F6F7FD00E'] = '巨型抹煞者',
    ['1F0A91729C0004E0'] = '孢子追猎虫',
    ['20B9C7734DAEAD65'] = '证真者',
    ['215CE160A17BE4CD'] = '喷气机械统帅',
    ['257D805CAA7E0FC4'] = '霰弹枪步兵',
    ['257D805CAA7E10C0'] = '霰弹枪步兵',
    ['282EB766C1FFA600'] = '炮舰',
    ['282EB766C1FFA6A1'] = '炮舰',
    ['2A12104F2853AE16'] = '火箭奇袭者',
    ['30CF04B2EC8C9BD4'] = '侦察奇袭者',
    ['30F2DEE2333F227A'] = '移动工厂',
    ['31BAE74D2F064D8D'] = '湮灭坦克',
    ['32541FC4EC7C9CDC'] = '武斗虫',
    ['32CDEADA234FB8DF'] = '喷气巨型碾压者',
    ['34DFD23365472DD8'] = '突入者',
    ['34DFD23365472E9E'] = '突入者',
    ['36AA99CCE5E60146'] = '腐蚀喷涌虫',
    ['3AFF5FD7D5450B99'] = '巨兽级强袭虫',
    ['3D0E03E2D574E1CA'] = '追猎虫',
    ['3E0537D606438FEA'] = '巨型炙焰者',
    ['4019623142351CB6'] = '装甲兵',
    ['44458A2C52B002FB'] = '无票者',
    ['453FE22C634EB30F'] = '御门者',
    ['4E97FB073BDC7A4B'] = '武斗虫',
    ['51EEA86BF6997E4E'] = '食腐虫',
    ['53D8919D7B8ABD67'] = '湮灭坦克',
    ['54E107DACF6929CB'] = '狂暴者',
    ['57EED0EAC346CD9D'] = '燃烧蹂躏者',
    ['58B2B86C11369241'] = '燃烧机枪蹂躏者',
    ['5CA832447445C0BA'] = '追猎虫',
    ['6021E22338333D88'] = '抚育喷涌虫',
    ['604A794EC45BB820'] = '崇高监视者',
    ['63DF3D07B7424588'] = '铁幕坦克',
    ['64090088502435DD'] = '尖啸虫',
    ['64BA5F030B114EC1'] = '奇袭者',
    ['662A7907531B45E5'] = '毒瘴喷涌虫',
    ['67DC32DCA4F02D33'] = '肉瘤体',
    ['6B202392F4AB605E'] = '腐蚀强袭虫',
    ['6DAB2EADF5D8B692'] = '巨型烈焰轰炸者',
    ['728421351D440EBC'] = '孢子武斗虫',
    ['72A83E49CED6DB3D'] = '腐蚀吐沫虫',
    ['746A7F3BEDA32699'] = '激进先锋',
    ['746A7F3BEDA32B98'] = '激进先锋',
    ['74E2285C01DA4F71'] = '增援穿梭舰',
    ['74E2285C01DA58AC'] = '穿梭舰',
    ['78E1497571012C47'] = '无票者',
    ['7B48CACDBACB3881'] = '装甲兵',
    ['7ECE5304F868F6B3'] = '装甲兵',
    ['82A87AD8D595B2BA'] = '炙焰装甲兵',
    ['856E9710E45E760F'] = '特攻奇袭者',
    ['883401AF2A98A5F6'] = '掠食追猎虫',
    ['8AB62629DB3D6AC8'] = '毒瘴食腐虫',
    ['8FF0A839830A7692'] = '食腐虫',
    ['905809A4C28D8A45'] = '粉碎者',
    ['9076EEED17FCEE35'] = '强化侦察纵步者',
    ['91EBD77931110AFC'] = '重型蹂躏者',
    ['960B48A421A3FAAA'] = '蟑龙',
    ['9647B00CC3A9D36F'] = '火箭蹂躏者',
    ['965EAE5A51ACDD4A'] = '猎杀器',
    ['96BA14C9EBB49CE1'] = '巨型者',
    ['98152772A72F7838'] = '运输船',
    ['9A8A3AAE287B230C'] = '食腐虫',
    ['9D8827FED763650E'] = '惑乱者',
    ['9D8827FED7636904'] = '惑乱者',
    ['9E2E17F2CCCCAFDD'] = '吐酸泰坦',
    ['9F57782F00E6ED20'] = '燃烧装甲兵',
    ['A05BD1EC67B3AC4C'] = '巨兽级强袭虫',
    ['A1F37BF2A40FBDE4'] = '虫巢守卫',
    ['A35207C6F2150806'] = '钻地武斗虫',
    ['A381A11C07D3EB94'] = '钻地喷涌虫',
    ['A4552F97033392F4'] = '喷气机枪奇袭者',
    ['A6A68D8AF177F3A1'] = '狂暴者',
    ['A71AAFD82C6EBC92'] = '机械统帅',
    ['AAB438596F5E8FD9'] = '猛扑虫',
    ['AC60E78435098C9D'] = '守望者',
    ['AC60E784350990BE'] = '守望者',
    ['AE57FCDB49F74E98'] = '装甲兵',
    ['AE63E525853D7044'] = '蹂躏者',
    ['AF0F9B3A163787A5'] = '喷气装甲兵',
    ['B056F8FC74AB9D94'] = '火箭筒奇袭者',
    ['B2A6FA1E4284C7E6'] = '狂暴武斗虫',
    ['12873251592757102566'] = '狂暴武斗虫',
    ['B4ED319B39F5457B'] = '机枪奇袭者',
    ['B5DBC0C240C921AD'] = '燃烧狂暴者',
    ['B92435FBF60F0748'] = '重型蹂躏者',
    ['BC242702FB46B7E7'] = '噪轰引擎',
    ['BC242702FB46BD78'] = '噪轰引擎',
    ['BE39E313A1E46BB9'] = '武斗虫',
    ['BE743B2FAA3A6E26'] = '喷气蹂躏者',
    ['C626D2BB495A202D'] = '蹂躏者',
    ['C6449FFD9EA3779C'] = '碎裂坦克',
    ['C9BCCCB0A54A82A4'] = '燃烧火箭蹂躏者',
    ['CBB1BA3366009C3A'] = '激进先锋',
    ['CBB1BA336600A118'] = '激进先锋',
    ['CC188F0C80505C6C'] = '悲怜体',
    ['CC7022FDD172089B'] = '抚育喷涌虫',
    ['CCAE5264ACD591B7'] = '腐蚀喷涌虫',
    ['D1E990BAF22D5A52'] = '掠食追踪虫',
    ['D37E8D120D2836E3'] = '移动工厂',
    ['D465D9C7F77A07CB'] = '霸王虫',
    ['D522FD4748D443A5'] = '虫族指挥官',
    ['D5792F6856B06BA4'] = '喷气狂暴者',
    ['D63FCBFF0851B7AF'] = '猎杀器',
    ['D8CBC4A807A6D035'] = '乱斗者',
    ['D9511E9F6BD62E3F'] = '追猎虫',
    ['DA40BB347C7447F2'] = '监视者',
    ['DB90077E76FA48AC'] = '运输船',
    ['DB90077E76FAA025'] = '运输船',
    ['DB964631BE1CF501'] = '孢子食腐虫',
    ['DCF8E74212FBEE3B'] = '穿刺虫',
    ['DFBACBD977A948DC'] = '食腐虫',
    ['E0353177F1329573'] = '烈火蹂躏者',
    ['E44EC9F9B3FE1D2A'] = '喷气巨型炙焰者',
    ['E683D2CA5618D74A'] = '燃烧奇袭者',
    ['E8F19A0AA958E46D'] = '新月监视者',
    ['EACEE39FA017B495'] = '武斗虫',
    ['EF04CB84D097A497'] = '孢子泰坦',
    ['EF570293245A17C2'] = '战争纵步者',
    ['F0B26FA9258128D3'] = '孢子尖啸虫',
    ['F0B26FA925812D00'] = '尖啸虫',
    ['F1610AC48CDC5240'] = '监视者幻象',
    ['F22D027B37BEEBAA'] = '利维坦',
    ['F22D027B37BEF107'] = '利维坦',
    ['F540CA9D9D4A422E'] = '追踪虫',
    ['F66D0BAD8693779A'] = '火箭蹂躏者',
    ['F79CD8BB654397DF'] = '阿尔法指挥官',
    ['F8131632AA867107'] = '侦察纵步者',
    ['F8B5A81A86D5D4EB'] = '重型蹂躏者',
    ['FB9937035D652C43'] = '装甲兵',
    ['FC8DEC78BE8AB47D'] = '蹂躏者',
    ['FD5247653C897724'] = '巨兽级强袭虫',
    ['FD5247653C897803'] = '巨兽级强袭虫',
}
local knownNames = {}
for _, name in pairs(enemyTypes) do knownNames[name] = true end
local enemyAliases = {
    ['agitator'] = '惑乱者',
    ['alphacommander'] = '阿尔法指挥官',
    ['annihilatortank'] = '湮灭坦克',
    ['assaultwalker'] = '战争纵步者',
    ['barragertank'] = '铁幕坦克',
    ['beamerchampion'] = '新月监视者',
    ['berserker'] = '狂暴者',
    ['berserkerironfleet'] = '狂暴者',
    ['berserkerivorylegion'] = '燃烧狂暴者',
    ['berserkerjumppack'] = '喷气狂暴者',
    ['bilespewer'] = '腐蚀喷涌虫',
    ['bilespitter'] = '腐蚀吐沫虫',
    ['biletitan'] = '吐酸泰坦',
    ['bilewarrior'] = '腐蚀武斗虫',
    ['bodyhorrorbladed'] = '悲怜体',
    ['bodyhorrorhelmetguy'] = '粉碎者',
    ['boomer'] = '腐蚀喷涌虫',
    ['boomerburrower'] = '钻地喷涌虫',
    ['boomernurser'] = '抚育喷涌虫',
    ['boomernursermission'] = '抚育喷涌虫',
    ['boomertier2'] = '腐蚀喷涌虫',
    ['brawler'] = '乱斗者',
    ['broodcommander'] = '虫族指挥官',
    ['charger'] = '强袭虫',
    ['chargeracid'] = '腐蚀强袭虫',
    ['chargerbehemoth'] = '巨兽级强袭虫',
    ['chargerbull'] = '巨兽级强袭虫',
    ['chargerburrower'] = '钻地强袭虫',
    ['chargertier2'] = '巨兽级强袭虫',
    ['chasoldierchasoldierjumppack'] = '喷气蹂躏者',
    ['commissar'] = '机械统帅',
    ['conflagrationdevastator'] = '烈火蹂躏者',
    ['conscriptbase'] = '装甲兵',
    ['conscriptcommander'] = '机械统帅',
    ['conscriptcommanderjump'] = '喷气机械统帅',
    ['conscriptelite'] = '装甲兵',
    ['conscriptflamer'] = '炙焰装甲兵',
    ['conscriptivorylegion'] = '燃烧装甲兵',
    ['conscriptivorylegiontier2'] = '燃烧奇袭者',
    ['conscriptjump'] = '喷气装甲兵',
    ['conscriptjumpmelee'] = '特攻奇袭者',
    ['conscriptmelee'] = '乱斗者',
    ['conscriptscout'] = '侦察奇袭者',
    ['conscriptscoutwalkerrider'] = '装甲兵',
    ['conscriptshotgun'] = '霰弹枪步兵',
    ['conscripttier1'] = '装甲兵',
    ['conscripttier2'] = '奇袭者',
    ['conscripttier3'] = '劫掠者',
    ['corrupted'] = '无票者',
    ['corruptedv2'] = '无票者',
    ['corruptedv3'] = '无票者',
    ['crescentoverseer'] = '新月监视者',
    ['crusher'] = '粉碎者',
    ['cyborgelite'] = '惑乱者',
    ['cyborgelitefemale'] = '惑乱者',
    ['cyborgeliterusher'] = '激进先锋',
    ['cyborgeliterusherfemale'] = '激进先锋',
    ['devastator'] = '蹂躏者',
    ['dragon'] = '蟑龙',
    ['dragonroach'] = '蟑龙',
    ['dropship'] = '运输船',
    ['elevatedoverseer'] = '崇高监视者',
    ['exomechmelee'] = '证真者',
    ['exomechranged'] = '御门者',
    ['factorystrider'] = '移动工厂',
    ['fleshmob'] = '肉瘤体',
    ['gatekeeper'] = '御门者',
    ['gunship'] = '炮舰',
    ['harvester'] = '猎杀器',
    ['heavydevastator'] = '重型蹂躏者',
    ['hiveguard'] = '虫巢守卫',
    ['hivelord'] = '霸王虫',
    ['hulk'] = '巨型者',
    ['hulkbruiser'] = '巨型碾压者',
    ['hulkfirebomber'] = '巨型烈焰轰炸者',
    ['hulkobliterator'] = '巨型抹煞者',
    ['hulkscorcher'] = '巨型炙焰者',
    ['hunter'] = '追猎虫',
    ['hunterbase'] = '追猎虫',
    ['huntergloom'] = '孢子追猎虫',
    ['huntertier1'] = '追猎虫',
    ['huntertier2'] = '追猎虫',
    ['huntertier3'] = '掠食追猎虫',
    ['illuminateattackship'] = '刺魟',
    ['illuminatedropship'] = '增援穿梭舰',
    ['illuminateguystaff'] = '监视者',
    ['illuminateguystafffake'] = '监视者幻象',
    ['illuminateguystafftier2'] = '监视者',
    ['illuminatewarmachine'] = '利维坦',
    ['impaler'] = '穿刺虫',
    ['incendiaryberserker'] = '燃烧狂暴者',
    ['incendiarycommissar'] = '燃烧机械统帅',
    ['incendiarydevastator'] = '燃烧蹂躏者',
    ['incendiarymgdevastator'] = '燃烧机枪蹂躏者',
    ['incendiarymgraider'] = '燃烧机枪奇袭者',
    ['incendiaryraider'] = '燃烧奇袭者',
    ['incendiaryrocketdevastator'] = '燃烧火箭蹂躏者',
    ['incendiaryrocketraider'] = '燃烧火箭奇袭者',
    ['incendiaryrockettrooper'] = '燃烧火箭奇袭者',
    ['incendiarytrooper'] = '燃烧装甲兵',
    ['jammerfactorystrider'] = '移动工厂',
    ['jetbrigadeberserker'] = '喷气狂暴者',
    ['jetbrigadecommissar'] = '喷气机械统帅',
    ['jetbrigadedevastator'] = '喷气蹂躏者',
    ['jetbrigadehulkbruiser'] = '喷气巨型碾压者',
    ['jetbrigadehulkscorcher'] = '喷气巨型炙焰者',
    ['jetbrigademgraider'] = '喷气机枪奇袭者',
    ['jetbrigaderaider'] = '特攻奇袭者',
    ['jetbrigadetrooper'] = '喷气装甲兵',
    ['jetchampion'] = '崇高监视者',
    ['leviathan'] = '利维坦',
    ['lieutenantartillery'] = '巨型抹煞者',
    ['lieutenantassault'] = '巨型炙焰者',
    ['lieutenantbase'] = '巨型者',
    ['lieutenantivorylegion'] = '巨型烈焰轰炸者',
    ['lieutenantivorylegionassault'] = '巨型炙焰者',
    ['lieutenantsuppressor'] = '巨型碾压者',
    ['marauder'] = '劫掠者',
    ['meatglue'] = '肉瘤体',
    ['mgraider'] = '机枪奇袭者',
    ['noxiousscavenger'] = '毒瘴食腐虫',
    ['noxiousspewer'] = '毒瘴喷涌虫',
    ['nursingspewer'] = '抚育喷涌虫',
    ['observer'] = '守望者',
    ['obtruder'] = '突入者',
    ['overseer'] = '监视者',
    ['pouncer'] = '猛扑虫',
    ['predatorhunter'] = '掠食追猎虫',
    ['predatorstalker'] = '掠食追踪虫',
    ['pyrotrooper'] = '炙焰装甲兵',
    ['radical'] = '激进先锋',
    ['raider'] = '奇袭者',
    ['reinforcedscoutstrider'] = '强化侦察纵步者',
    ['rocketdevastator'] = '火箭蹂躏者',
    ['rocketraider'] = '火箭奇袭者',
    ['rockettrooper'] = '火箭筒奇袭者',
    ['rupturecharger'] = '钻地强袭虫',
    ['rupturespewer'] = '钻地喷涌虫',
    ['rupturewarrior'] = '钻地武斗虫',
    ['scavenger'] = '食腐虫',
    ['scavengerbase'] = '食腐虫',
    ['scavengergloom'] = '孢子食腐虫',
    ['scavengerpredator'] = '猛扑虫',
    ['scavengerspitter'] = '腐蚀吐沫虫',
    ['scavengertier1'] = '食腐虫',
    ['scavengertier1captive'] = '食腐虫',
    ['scavengertier2'] = '食腐虫',
    ['scoutraider'] = '侦察奇袭者',
    ['scoutstrider'] = '侦察纵步者',
    ['shotguntrooper'] = '霰弹枪步兵',
    ['shreddertank'] = '碎裂坦克',
    ['shrieker'] = '尖啸虫',
    ['shriekergloom'] = '孢子尖啸虫',
    ['siegeengine'] = '噪轰引擎',
    ['soldier'] = '蹂躏者',
    ['soldierironfleet'] = '蹂躏者',
    ['soldierivorylegion'] = '燃烧蹂躏者',
    ['soldiermg'] = '重型蹂躏者',
    ['soldiermgassassinate'] = '重型蹂躏者',
    ['soldiermgivorylegion'] = '燃烧机枪蹂躏者',
    ['soldierrpg'] = '火箭蹂躏者',
    ['soldierrpgassassinate'] = '火箭蹂躏者',
    ['soldierrpgivorylegion'] = '燃烧火箭蹂躏者',
    ['soldiershotgunivorylegion'] = '烈火蹂躏者',
    ['spawner'] = '移动工厂',
    ['spawnerjammer'] = '移动工厂',
    ['sporeburstbiletitan'] = '孢子泰坦',
    ['sporebursthunter'] = '孢子追猎虫',
    ['sporeburstscavenger'] = '孢子食腐虫',
    ['sporeburstwarrior'] = '孢子武斗虫',
    ['sporecharger'] = '腐蚀强袭虫',
    ['stalker'] = '追踪虫',
    ['stingray'] = '刺魟',
    ['strider'] = '吐酸泰坦',
    ['stridergloom'] = '孢子泰坦',
    ['tankautocannons'] = '碎裂坦克',
    ['tankbase'] = '湮灭坦克',
    ['tankheavycannon'] = '湮灭坦克',
    ['tankrocketlauncher'] = '铁幕坦克',
    ['tripod'] = '猎杀器',
    ['tripodtier2'] = '猎杀器',
    ['trooper'] = '装甲兵',
    ['veracitor'] = '证真者',
    ['voteless'] = '无票者',
    ['votelessheavy'] = '无票者',
    ['votelesslight'] = '无票者',
    ['votelessmedium'] = '无票者',
    ['voxengine'] = '噪轰引擎',
    ['walkerscout'] = '侦察纵步者',
    ['warpship'] = '增援穿梭舰',
    ['warrior'] = '武斗虫',
    ['warrioracid'] = '腐蚀武斗虫',
    ['warriorbase'] = '武斗虫',
    ['warriorbig'] = '虫族指挥官',
    ['warriorbigtier2'] = '阿尔法指挥官',
    ['warriorburrower'] = '钻地武斗虫',
    ['warriorgloom'] = '孢子武斗虫',
    ['warriorplus'] = '虫巢守卫',
    ['warriorspawned'] = '狂暴武斗虫',
    ['spawnedwarrior'] = '狂暴武斗虫',
    ['alphawarrior'] = '狂暴武斗虫',
    ['warriortier1'] = '武斗虫',
    ['warriortier1captive'] = '武斗虫',
    ['warriortier2'] = '武斗虫',
    ['warriortier2guard'] = '狂暴武斗虫',
    ['warstrider'] = '战争纵步者',
    ['watcher'] = '守望者',
    ['wretch'] = '悲怜体',
}

local function killSound(heavy)
    if heavy and bank.sounds.kill_heavy then
        return config.heavySound == 2 and 'kill_heavy_l' or 'kill_heavy'
    end
    return config.normalSound == 1 and bank.sounds.kill_rail and 'kill_rail' or 'kill'
end

local function bindOption(api, entry, state)
    local key, label, description = entry[1], entry[2], entry[3]
    local low, high, step = entry[4], entry[5], entry[6]
    local id = 'null_trace_02.' .. key
    if not state.registered then
        local default = positionDefaults[key] or config[key]
        if entry.preview then default = false end
        if key == 'confirmVolume' and config.killVolume == 0 then default = 0 end
        local spec = {
            mod = menuBindings.title or menuName, mod_id = 'vectorlab.null_trace', label = label, description = description,
            type = entry.choices and 'choice' or (low and 'slider' or 'toggle'), choices = entry.choices,
            default = default, min = low, max = high, step = step
        }
        local accepted, reason = api.register_option(id, spec)
        if not accepted and reason == 'invalid mod name' and not menuBindings.title then
            spec.mod = menuName:gsub(' Kill Feedback', '')
            accepted, reason = api.register_option(id, spec)
        end
        if not accepted then return false, reason end
        menuBindings.title = spec.mod
        state.registered = true
    end
    local function change(value)
        if menuBindings[entry] ~= state or value == nil then return end
        local before = config[key]
        if entry.choices then
            local index = tonumber(value)
            if index and entry.choices[index] then config[key] = index end
        elseif low then
            local number = tonumber(value)
            if number and number == number then config[key] = math.min(high, math.max(low, number)) end
            if key == 'confirmVolume' and config[key] == 0 then
                soundPreview = nil
                for _, batch in ipairs(confirmations) do batch.audible = false end
            end
        else
            config[key] = value == true or value == 1 or value == 'true'
            if entry.preview and state.ready and config[key] and not before and config.confirmVolume > 0 then
                soundPreview = {key = killSound(entry.preview == 'heavy'), expires = clock + 1}
            end
        end
        if key == 'theme' then palette = themes[config.theme] end
        if key == 'demoShowcase' and state.ready and config[key] and not before then demoRequested = true end
        if state.ready and before ~= config[key] and (key == 'theme' or key == 'iconPosition'
            or ((key == 'iconX' or key == 'iconY') and config.iconPosition == 3)
            or ((key == 'receiptHeight' or key == 'stackIcons') and config.iconPosition == 2)) then
            iconPreviewUntil = clock + 2
        end
    end
    if not state.bound then
        local bound, reason = api.on_change(id, change)
        if bound == false then return false, reason end
        state.bound = true
    end
    local value, reason = api.get(id)
    if value == nil or (value == false and reason) then return false, reason or 'value not ready' end
    change(value)
    state.ready = true
    return true
end

local function menuApi(api)
    if type(api) == 'table' and tonumber(api.api) == 1 and api.register_option and api.on_change and api.get then
        return api
    end
end

local function checkMenu(host, ctx)
    if clock < nextMenuCheck then return end
    nextMenuCheck = clock + 2
    local api = menuApi(rawget(_G, 'ModOptionsMenu')) or (host and (menuApi(host.mod_options_menu) or menuApi(host.mod_options)))
    if api ~= menu then menu, menuBindings, soundPreview = api, {}, nil end
    if not api or menuBindings.complete then return end
    local complete = true
    for _, entry in ipairs(options) do
        local state = menuBindings[entry] or {}
        menuBindings[entry] = state
        if not state.ready then
            local ok, done, reason = pcall(bindOption, api, entry, state)
            if not ok or not done then
                complete = false
                if not menuBindings.reported and type(ctx) == 'table' and ctx.log then
                    menuBindings.reported = true
                    pcall(ctx.log, menuName .. ': retrying ' .. entry[1] .. ': ' .. tostring(ok and reason or done))
                end
            end
        end
    end
    menuBindings.complete = complete
end

local function releaseButton(key)
    config[key] = false
    if menu and menu.set then pcall(menu.set, 'null_trace_02.' .. key, false) end
end

local function resetIconPosition()
    if not config.resetIconPosition then return end
    for key, value in pairs(positionDefaults) do
        config[key] = value
        if menu and menu.set then pcall(menu.set, 'null_trace_02.' .. key, value) end
    end
    releaseButton('resetIconPosition')
    iconPreviewUntil = clock + 2
end

local function prepareAudio(audio)
    if audio ~= hostAudio then
        if hostAudio then hostAudio.release(owner) end
        hostAudio, registered, nextAudioTry = audio, false, 0
        for _, batch in ipairs(confirmations) do batch.audible = false end
    end
    if not audio or registered or clock < nextAudioTry then return end
    nextAudioTry = clock + 2
    if not audio.define_format(owner, bank.format) then return end
    local voices = {kill = bank.sounds.kill_heavy and 7 or 5, hit = 2}
    if bank.sounds.kill_rail then voices.preview = 2 end
    if not audio.pool(owner, voices) then return end
    for key, sound in pairs(bank.sounds) do
        if not audio.upload(owner, key, sound) then return end
    end
    registered = true
end

local function play(key, role, volume, pitch)
    if registered and volume > 0 and hostAudio.ready(owner, key) then
        local opts = {role = role, volume = volume}
        if pitch ~= nil and (hostAudio.api or 0) >= 2 then
            opts.pitch = math.max(.5, math.min(2, pitch))
        end
        return hostAudio.play(owner, key, opts)
    end
end

local function updateSoundPreview()
    if config.previewNormal then releaseButton('previewNormal') end
    if config.previewHeavy then releaseButton('previewHeavy') end
    if not soundPreview then return end
    if clock >= soundPreview.expires then soundPreview = nil; return end
    if not registered then return end
    if not soundPreview.started then
        if hostAudio.stop then hostAudio.stop(owner, 'preview') end
        soundPreview.started = true
    end
    if play(soundPreview.key, 'preview', config.confirmVolume) then soundPreview = nil end
end

local function label(value, fallback)
    if type(value) ~= 'string' or value == '' or #value > 48 or value:find('%c') then return fallback end
    return value
end

local function peerId(peer)
    if peer and peer ~= 0 and peer ~= '' and peer ~= '0' and peer ~= '0000000000000000' then return peer end
end

local function refreshPlayers()
    local player = hub and hub.player and hub.player()
    if player then
        lastPlayer = label(player.name, '绝地潜兵')
        ledger.peer = peerId(player.peer) or ledger.peer
    end
    local squad = hub and hub.players and hub.players()
    ledger.squad = squad
    if squad and #squad > 1 then ledger.coop = true end
    ledger.solo = not ledger.coop and squad and #squad == 1 and squad[1].is_local == true
end

local function reset(finished, mission)
    iconPreviewUntil = 0
    iconRow = {}
    ended, records, downed, killed = finished, {}, {}, {}
    ledger = {mission = mission, direct = {}, unknown = {}, names = {}, targets = {}, blasts = {},
        structureHits = {}, destroyedStructures = {}, foreignStructures = {}, ownStructures = {}, pendingHoles = {}}
    nextSweep = clock
    streak, settlement = nil, nil
    pending, hit, flash, lastHit, lastSound = {}, nil, nil, -10, -10
    lastBeat = lastSound
    confirmations = {}
    lastPlayer = '绝地潜兵'
    refreshPlayers()
end

local factions = {terminids = '虫族单位', automatons = '机器人单位', illuminate = '光能族单位'}
local statOnly, unnamed = '@credit', '@unnamed'
local creditWindow, evidenceWindow = .42, 1.2

local function typeName(value)
    if type(value) ~= 'string' then return end
    local key = value:upper():gsub('^0X', '')
    return enemyTypes[key]
end

local function alias(value)
    if type(value) ~= 'string' then return end
    local leaf = value:match('([^/]+)$')
    if not leaf then return end
    if leaf == '狂暴武斗' or leaf == '狂暴武鬥蟲' then return '狂暴武斗虫' end
    if knownNames[leaf] then return leaf end
    return typeName(leaf) or enemyAliases[leaf:lower():gsub('[^a-z0-9]', '')]
end

local function chineseName(value)
    local text = label(value)
    if text and text ~= '敌人' and text ~= '敵人' and not text:find('未知',1,true)
        and not text:find('未识别',1,true) and text:find('[\228-\233][\128-\191][\128-\191]') then
        return text
    end
end

local function current(event)
    return not ended and type(event) == 'table'
        and (not ledger.mission or not event.mission or event.mission == ledger.mission)
end

local function targetOf(event)
    local entity = event.entity or event.victim
    if type(entity) ~= 'table' then entity = {} end
    local target = event.entity_id or event.victim_id or entity.id
    if target and target ~= 0 then return target, entity end
    local network = event.network_id or entity.network_id
    if network and network ~= 0 then return 'net:' .. network, entity end
    local unit = event.unit_id or entity.unit
    if unit and unit ~= 0 then return 'unit:' .. unit, entity end
    return nil, entity
end

local function moreSpecific(currentName, candidate)
    return knownNames[candidate] and (not knownNames[currentName]
        or (currentName == '武斗虫' and candidate == '狂暴武斗虫'))
end

local structureName
do
    local hashes = {
        F0B98FB953B13960 = '构筑者', ['4FB8EB356AC8553E'] = '构筑者', ['22CC0ED4CEB9CB68'] = '构筑者',
        ['5158E582FBEB26BD'] = '构筑者', A1A7B76B29088843 = '构筑者', ['4232EE48E2CFD24E'] = '大型构筑者',
        ['095686275A113614'] = '尖啸虫巢', AFC719AF96F10DC3 = '尖啸虫巢',
        ['3A2CEF12ED32A088'] = '泰坦虫巢', ['4776A1CF3F19A13B'] = '追踪虫巢',
        ['97DD3178E9F0AB70'] = '虫族巢穴', ['9D8632A79C2D9789'] = '虫族巢穴',
        BC2AF8548C6D5E06 = '虫族巢穴', D666AA61D804D311 = '虫族巢穴',
        ['9B58C95349D051F9'] = '虫族巢穴', ['36CC8EAD2BB18D78'] = '虫族巢穴',
        ['8901F188DB366B4B'] = '虫族巢穴', ['8C31B749759CBD61'] = '虫族巢穴',
        F78BF0FF5C62140D = '虫族巢穴', B6A181ADCF547AEB = '虫族巢穴',
        ['0DF874E208040D2F'] = '虫族巢穴', ['7E4C6B45BCC45C3F'] = '虫族巢穴',
        DC901B71A3A73B9A = '虫族巢穴',
        BAF9DBD86B22270A = '光能族飞船', B3C9CDB79DC17937 = '光能族飞船'
    }
    local aliases = {
        fabricator='构筑者', automatonfabricator='构筑者', botfabricator='构筑者',
        colonyspawnerbase='大型构筑者', bulkfabricator='大型构筑者', heavyfabricator='大型构筑者',
        mothership='光能族飞船', illuminatemothership='光能族飞船', encountershiplanded='光能族飞船',
        groundedwarpship='光能族飞船', landedwarpship='光能族飞船', illuminatewarpship='光能族飞船',
        encampmentwarpship='光能族飞船', warpship='光能族飞船', bughole='虫族巢穴', bugnest='虫族巢穴'
    }
    local nests = {shrieker='尖啸虫巢', biletitan='泰坦虫巢', stalker='追踪虫巢'}
    local fields = {'type', 'victim_type', 'semantic_id', 'name', 'display_name', 'victim_name'}

    local function bugholeName(event, mapped)
        if event.bile_titan == true then return '泰坦虫巢' end
        local hole = type(event.hole) == 'string' and event.hole:lower():gsub('[^a-z0-9]', '')
        return nests[hole] or mapped or '虫族巢穴'
    end

    function structureName(event, entity, isHole)
        if event.avatar or entity.avatar or event.faction == 'helldivers' or entity.faction == 'helldivers' then return false end
        local mapped, name
        for pass = 1, 2 do
            local data = pass == 1 and event or entity
            for _, field in ipairs(fields) do
                local value = data[field]
                if type(value) == 'string' then
                    local lower = value:lower()
                    local leaf = lower:match('([^/]+)$') or lower
                    local hash = leaf:upper():gsub('^0X', '')
                    if hash == '1449EB0752E0476E' or lower:find('shield', 1, true) or lower:find('force[%W_]*field') then
                        return false
                    end
                    if enemyTypes[hash] then return nil end
                    mapped = mapped or hashes[hash]
                    local key = leaf:gsub('[^a-z0-9]', '')
                    if key == 'illuminatedropship' then return nil end
                    if key:match('^spawnerfactoryconscript') then name = '构筑者'
                    elseif key:match('^bugspawner') then name = nests[key:sub(11)] or '虫族巢穴'
                    else name = name or aliases[key] end
                end
            end
        end
        if isHole or event.hole or event.bile_titan == true then
            return bugholeName(event, mapped or name)
        end
        return mapped or name, (event.kind or entity.kind) == 'structure'
    end
end

local function enemyName(event, entity, previous)
    local kind = event.kind or entity.kind
    local faction = event.faction or entity.faction
    if event.avatar or entity.avatar or faction == 'helldivers' then return end
    local mapped = typeName(event.type) or typeName(event.victim_type) or typeName(entity.type)
    if kind == 'structure' and mapped ~= '增援穿梭舰' then return end
    mapped = mapped or alias(event.semantic_id) or alias(entity.semantic_id)
    if mapped then return mapped end
    local name = alias(event.name) or alias(entity.name)
    local display = alias(event.display_name) or alias(event.victim_name) or alias(entity.display_name)
    if not name or moreSpecific(name, display) then name = display end
    if moreSpecific(name, previous) then return previous end
    if name then return name end
    if previous and previous ~= unnamed then return previous end
    if not (event.enemy or entity.enemy) then return end
    return chineseName(event.display_name or event.victim_name) or chineseName(entity.display_name)
        or chineseName(event.name) or chineseName(entity.name)
        or factions[faction] or unnamed
end

local sourceNames = {
    eagleairstrike='飞鹰空袭', eagle500kgbomb='飞鹰500公斤', eagleclusterbomb='飞鹰集束弹',
    eagle110mmrocketpods='飞鹰火箭巢', eaglenapalm='飞鹰凝固汽油', eaglenapalmairstrike='飞鹰凝固汽油',
    eaglegasairstrike='飞鹰毒气', eaglegasstrike='飞鹰毒气', eaglestrafingrun='飞鹰扫射',
    eaglefaststrike='飞鹰快速打击', eagleairtoairmissiles='飞鹰空空导弹', eaglesmokestrike='飞鹰烟雾',
    orbitallaser='轨道激光', orbitalprecisionstrike='轨道精准打击', orbitalrailcannonstrike='轨道炮',
    orbital120mmhebarrage='轨道120', orbital380mmhebarrage='轨道380', orbitalgatlingbarrage='轨道加特林',
    orbitalairburststrike='轨道空爆', orbitalgasstrike='轨道毒气', orbitalnapalmbarrage='轨道凝固汽油',
    orbitalwalkingbarrage='轨道游走弹幕', orbitalrailcannon='轨道炮', orbitalemsstrike='轨道电磁',
    am23emsmortarsentry='电磁迫击炮', m102gunnerfrv='机枪侦察车', m104incineratorfrv='喷火侦察车',
    g60antitankseeker='追踪反坦克', aac8autocannonsentry='机炮哨戒炮', am12mortarsentry='迫击哨戒炮',
    agm17gasmortarsentry='毒气迫击炮', amls4xrocketsentry='火箭哨戒炮', amg43machinegunsentry='机枪哨戒炮',
    ag16gatlingsentry='加特林哨戒炮', alas98lasersentry='激光哨戒炮', aflam40flamesentry='喷火哨戒炮',
    gatlingturret='加特林哨戒炮', turretmachinegungpmg='机枪哨戒炮', mortarturret='迫击哨戒炮',
    rocketturret='火箭哨戒炮', teslaturret='电磁哨塔', eat12antitankemplacement='反坦克炮台',
    emg101hmgemplacement='重机枪阵地', exo45patriotexosuit='爱国者机甲', exo49emancipatorexosuit='解放者机甲',
    md17antitankmines='反坦克雷', md6antipersonnelminefield='反步兵雷', md8gasmines='毒气雷',
    mdi4incendiarymines='燃烧雷', nux223hellbomb='地狱火炸弹'
}
local sourceKinds = {sentry='哨戒炮', drone='无人机', emplacement='固定炮台', vehicle='载具'}

local function sourceName(value)
    if type(value) ~= 'string' then return end
    local key = value:lower()
    key = key:match('^stratagem/([^/]+)') or key:match('^throwable/([^/]+)')
        or key:match('^entity/v1/helldivers/([^/]+)') or key
    return sourceNames[key:gsub('%s+mk%d+.*$', ''):gsub('[^a-z0-9]', '')]
end

local function deathSource(event)
    local means = type(event.means) == 'table' and event.means or {}
    local ownerName = sourceName(event.killer_semantic_id) or sourceName(event.killer_name)
    if ownerName then return ownerName, 3 end
    if means.confidence == 'owner' then
        local direct = sourceName(means.name)
        if direct then return direct, 3 end
        if sourceKinds[means.kind] then return sourceKinds[means.kind], 2 end
    elseif means.confidence == 'explosion' and means.kind == 'explosion' then
        local blast = sourceName(means.name) or sourceName(means.owner_name)
        if blast then return '推定·' .. blast, 1 end
    end
    return nil, 0
end

local function creditSource(event, count)
    if type(event.sources) ~= 'table' or (tonumber(event.unattributed) or 0) > 0 then return end
    local total, label = 0, nil
    for _, source in ipairs(event.sources) do
        if type(source) ~= 'table' then return end
        local currentName = sourceName(source.name)
        local amount = tonumber(source.kills)
        if not currentName or not amount or amount <= 0 or (label and currentName ~= label) then return end
        total, label = total + amount, currentName
    end
    if total == count then return label end
end

local function queue(kind, name, count, ownerInfo)
    local group = pending[kind] or {kind = kind, byName = {}, best = light, count = 0, points = 0}
    pending[kind] = group
    local key = name .. ':' .. (ownerInfo and ownerInfo.source or '')
    local item = group.byName[key]
    if not item then
        item = {kind = kind, count = 0, target = name, tier = tiers[name] or light, key = key, owners = {}}
        group.byName[key] = item
        group[#group + 1] = item
        if item.tier.points > group.best.points then group.best = item.tier end
    end
    if ownerInfo then item.owners[#item.owners+1] = ownerInfo end
    item.count = item.count + count
    group.count = group.count + count
    group.points = group.points + item.tier.points * count
    return item
end

local function onSpawn(event)
    if not current(event) then return end
    local target, entity = targetOf(event)
    if not target then return end
    local structure, generic = structureName(event, entity)
    if structure ~= nil or generic then return end
    killed[target], downed[target], ledger.targets[target] = nil, nil, nil
    local name = enemyName(event, entity)
    ledger.names[target] = knownNames[name] and name or nil
end

local function ownership(flag, player, peer, entity, strict)
    if strict and flag == false then return false end
    local direct, nested = peerId(peer), peerId(player and player.peer)
    if player and player.is_local == false then return false end
    if direct and nested and direct ~= nested then return false end
    local id = direct or nested
    if id and ledger.peer and id ~= ledger.peer then return false end
    if ledger.squad and (id or entity) then
        for _, member in ipairs(ledger.squad) do
            if member.is_local == false and ((id and id == member.peer)
                or (entity and entity ~= 0 and (entity == member.entity or entity == member.player_entity))) then
                return false
            end
        end
    end
    if id and id == ledger.peer then return true end
    if flag == true or (flag == nil and player and player.is_local == true) then return true end
    if id then return false end
    return nil
end

local function isCharger(name)
    return name:sub(-#'强袭虫') == '强袭虫'
end

local function refineName(entry, name)
    if not moreSpecific(entry.name, name) then return end
    if entry.pending then entry.name = name; return end
    if (tiers[entry.name] or light) ~= (tiers[name] or light) then return end
    local key = name .. ':' .. (entry.source or '')
    for index, row in ipairs(records) do
        if row.kind == 'kill' and row.target == entry.name then
            for slot, ownerInfo in ipairs(row.owners) do
                if ownerInfo == entry then
                    entry.name = name
                    for _, other in ipairs(records) do
                        if other.kind == 'kill' and other.key == key and math.abs(other.born-row.born) < .16 then
                            other.owners[#other.owners+1] = entry
                            other.count = other.count + 1
                            table.remove(row.owners, slot)
                            row.count = row.count - 1
                            if row.count == 0 then table.remove(records, index) end
                            return
                        end
                    end
                    if row.count == 1 then
                        row.target, row.key = name, key
                    else
                        table.remove(row.owners, slot)
                        row.count = row.count - 1
                        table.insert(records, index+1, {kind = 'kill', count = 1, target = name, tier = row.tier,
                            key = key, owners = {entry}, born = row.born, player = row.player})
                        if #records > 3 then table.remove(records, 1) end
                    end
                    return
                end
            end
        end
    end
end

local function excludeDeath(target, old)
    if not target then return end
    ledger.targets[target], ledger.names[target], downed[target] = nil, nil, nil
    if old and old.pending then
        for index, entry in ipairs(pending.direct) do
            if entry == old then table.remove(pending.direct, index); break end
        end
        if #pending.direct == 0 then pending.direct = nil end
    elseif old and old.expires > clock then
        return
    end
    killed[target] = {foreign = true, expires = clock + 4}
end

local function within(pos, origin, radius)
    return pos and origin and pos.x and pos.y and pos.z and origin.x and origin.y and origin.z
        and (pos.x-origin.x)^2 + (pos.y-origin.y)^2 + (pos.z-origin.z)^2 <= radius^2
end

local function unitKey(event, entity)
    local unit = event.unit_id or entity.unit_id or entity.unit
    if unit and unit ~= 0 then return 'unit:' .. unit end
end

local function structureHit(target, unit, mine)
    if (not target and not unit) or mine == nil then return end
    local hits = ledger.structureHits
    local info = hits[target] or hits[unit] or {}
    local other = hits[unit]
    if other and other ~= info then
        if other.localAt then info.localAt = math.max(info.localAt or 0, other.localAt) end
        if other.foreignAt then info.foreignAt = math.max(info.foreignAt or 0, other.foreignAt) end
    end
    info[mine and 'localAt' or 'foreignAt'] = clock
    info.expires = clock + 4
    if target then hits[target] = info end
    if unit then hits[unit] = info end
end

local function markStructure(hole, foreign, record)
    record = record or {foreign = foreign, done = not foreign, expires = clock + 6}
    if hole.target then ledger.destroyedStructures[hole.target] = record end
    if hole.unit then ledger.destroyedStructures[hole.unit] = record end
    if hole.pos and not record.pos then
        record.pos = hole.pos
        local list = foreign and ledger.foreignStructures or ledger.ownStructures
        list[#list+1] = {pos = hole.pos, at = clock, expires = clock + (foreign and 3 or 4), record = record}
    end
end

local function spatialMatch(list, pos)
    if not pos then return end
    for _, entry in ipairs(list) do
        if entry.expires > clock and within(pos, entry.pos, 3.5) then return entry.record end
    end
end

local function alreadyDestroyed(hole)
    local target, unit = ledger.destroyedStructures[hole.target], ledger.destroyedStructures[hole.unit]
    local record = (target and target.expires > clock and target) or (unit and unit.expires > clock and unit)
        or spatialMatch(ledger.foreignStructures, hole.pos) or spatialMatch(ledger.ownStructures, hole.pos)
    if record then
        markStructure(hole, record.foreign, record)
        return true
    end
    return false
end

local function sameStructure(left, right)
    return (left.target and left.target == right.target) or (left.unit and left.unit == right.unit)
        or within(left.pos, right.pos, 3.5)
end

local function linkedStructure(event, entity, target, unit)
    local function known(key)
        local record = ledger.destroyedStructures[key] or ledger.structureHits[key]
        return record and record.expires > clock
    end
    local linked = known(target) or known(unit)
    for _, hole in ipairs(ledger.pendingHoles) do
        if (target and target == hole.target) or (unit and unit == hole.unit) then
            linked = true
            break
        end
    end
    if not linked then return false end
    local name = enemyName(event, entity)
    return not name or name == unnamed or name == factions[event.faction or entity.faction]
end

local function onStructure(event, entity, target, name, mine)
    local hole = {name = name, target = target, unit = unitKey(event, entity), at = clock,
        pos = event.position or entity.position, mine = mine}
    local waiting = ledger.pendingHoles
    if mine == false then
        markStructure(hole, true)
        for index = #waiting, 1, -1 do
            if sameStructure(waiting[index], hole) then
                markStructure(waiting[index], true)
                table.remove(waiting, index)
            end
        end
        return
    end
    if not config.structures or alreadyDestroyed(hole) or not name then return end
    hole.source = deathSource(event)
    for _, other in ipairs(waiting) do
        if sameStructure(other, hole) then
            if not other.target or other.target == other.unit then other.target = target or other.target end
            other.unit = other.unit or hole.unit
            other.pos = other.pos or hole.pos
            if mine or other.name == '虫族巢穴' then other.name = name end
            other.mine = other.mine or mine
            other.source = other.source or hole.source
            return
        end
    end
    waiting[#waiting+1] = hole
end

local function evaluateHole(hole)
    if alreadyDestroyed(hole) then return 'reject' end
    local function recent(key, field)
        local info = ledger.structureHits[key]
        return info and info[field] and math.abs(hole.at - info[field]) <= 2
    end
    if not hole.mine and (recent(hole.target, 'foreignAt') or recent(hole.unit, 'foreignAt')) then return 'reject' end
    local direct = recent(hole.target, 'localAt') or recent(hole.unit, 'localAt')
    local localBlast
    for index = #ledger.blasts, 1, -1 do
        local blast = ledger.blasts[index]
        local delta = hole.at - blast.at
        if math.abs(delta) <= 1.5 and within(hole.pos, blast.pos, blast.radius) then
            if not hole.mine and blast.mine == false then return 'reject' end
            if blast.mine == true and delta >= -.15-1e-9 and delta <= 1.2+1e-9 then
                localBlast = localBlast or blast
            end
        end
    end
    if hole.mine or direct or localBlast then
        local inferred = localBlast and localBlast.source and (hole.mine or not direct) and '推定·' .. localBlast.source
        return 'accept', hole.source or inferred or nil
    end
    return 'wait'
end

local function onHole(event)
    if not current(event) then return end
    local target, entity = targetOf(event)
    local name = structureName(event, entity, true)
    if not name then return end
    local mine = ownership(event.local_killer, event.killer, event.killer_peer, event.killer_entity, true)
    if mine ~= false then mine = nil end
    onStructure(event, entity, target, name, mine)
end

local function onDeath(event)
    if not current(event) then return end
    local target, entity = targetOf(event)
    local structure, generic = structureName(event, entity)
    if structure == false then return end
    if structure or generic or linkedStructure(event, entity, target, unitKey(event, entity)) then
        local mine = ownership(event.local_killer, event.killer, event.killer_peer, event.killer_entity, true)
        return onStructure(event, entity, target, structure, mine)
    end
    local mine = ownership(event.local_killer, event.killer, event.killer_peer, event.killer_entity)
    if (mine == false or event.local_killer == false) and not (event.enemy or entity.enemy)
        and not enemyName(event, entity) then
        onStructure(event, entity, target, nil, false)
    end
    if not target and (event.event == 'kill_attributed' or event.event == 'entity_died') then return end
    local old = killed[target]
    if mine == false then return excludeDeath(target, old) end
    if old and old.foreign and old.expires > clock then return end
    if not mine and not ledger.solo then return end
    local prior = ledger.targets[target]
    local name = enemyName(event, entity, ledger.names[target] or (prior and prior.name))
    if not name then return end
    if isCharger(name) and (event.downed or event.alive or entity.alive) then return end
    if target then ledger.names[target] = nil end
    local source, confidence = deathSource(event)
    if not mine then
        if not target then return end
        if old and old.expires > clock then
            refineName(old, name)
            return
        end
        prior = prior or {}
        prior.name, prior.at, prior.death, prior.frame = name, clock, clock, event.frame
        if confidence > (prior.confidence or 0) then prior.source, prior.confidence = source, confidence end
        prior.position = event.position or prior.position
        ledger.targets[target] = prior
        pending.recheck = true
        return
    end
    if old and old.expires > clock then
        if confidence > (old.confidence or 0) then old.source, old.confidence = source, confidence end
        refineName(old, name)
        return
    end
    local entry = {name = name, expires = clock + 4, pending = true, source = source, confidence = confidence,
        frame = event.frame, witness = prior and not prior.needsDeath and (prior.hit or prior.zone)}
    if target then
        killed[target], downed[target], ledger.targets[target] = entry, nil, nil
    end
    pending.direct = pending.direct or {}
    pending.direct[#pending.direct + 1] = entry
end

local function onCredit(event)
    if not current(event) or event.local_player == false then return end
    if not ownership(event.local_player, event.player, event.player_peer or event.peer) then return end
    local count, total, frame = tonumber(event.kills), tonumber(event.total), tonumber(event.frame)
    if not count or count <= 0 or count >= math.huge or count ~= math.floor(count) then return end
    if frame and ledger.frame and frame < ledger.frame then return end
    if total and total == ledger.total then return end
    if not total and frame and frame == ledger.frame then return end
    if total and ledger.total and frame and ledger.frame and frame > ledger.frame and total > ledger.total then
        count = math.max(count, total - ledger.total)
    end
    ledger.total, ledger.frame = total, frame
    local source = creditSource(event, count)
    if not pending.credits or pending.source == source then pending.source = source else pending.source = nil end
    pending.credits = (pending.credits or 0) + count
end

local heavyBlasts = {'500kg', 'railcannon', '380', '120', 'airstrike', 'orbital', 'barrage', 'napalm', 'precision', 'gasstrike', 'walking'}
local function blastRadius(event)
    local key = (tostring(event.name) .. ' ' .. tostring(event.source_name) .. ' ' .. tostring(event.owner_name)):lower():gsub('[^a-z0-9]', '')
    if key:find('hellbomb', 1, true) or key:find('nux223', 1, true) then return 26 end
    for _, token in ipairs(heavyBlasts) do
        if key:find(token, 1, true) then return 18 end
    end
    return key:find('seeker', 1, true) and 15 or 10
end

local function onBlast(event)
    if not current(event) or not event.position then return end
    local mine = ownership(event.local_player, event.player, event.creditor_peer, nil, true)
    local blasts = ledger.blasts
    if #blasts == 96 then table.remove(blasts, 1) end
    local seeker = type(event.name) == 'string' and event.name:lower():find('g60_antitank_seeker', 1, true)
    local source = sourceName(event.name) or sourceName(event.source_name) or sourceName(event.owner_name)
    blasts[#blasts + 1] = {at = clock, pos = event.position, mine = mine, radius = blastRadius(event),
        enemyRadius = seeker and 15 or 9, source = source}
    if ledger.solo and mine then pending.recheck = true end
end

local function markHit(event)
    local damage = (tonumber(event.damage) or 0) > 0
    local mainDamage = damage
    local weak = event.is_weakpoint == true
    local broken = false
    if type(event.zones) == 'table' then
        for _, zone in ipairs(event.zones) do
            local before, after = tonumber(zone.before), tonumber(zone.after)
            local lost = (tonumber(zone.damage) or 0) > 0 or (before and after and before > after and before > 0)
            if zone.destroyed == true or (lost and after and after <= 0) then broken = true end
            if lost or (mainDamage and not before and not after and zone.damage == nil) then
                damage = true
                local key = type(zone.name) == 'string' and zone.name:lower():gsub('[%s_-]', '') or ''
                if key:match('weakspot$') or key:match('weakpoint$') or zone.is_weakpoint == true then weak = true end
            end
        end
    end
    if not damage and not broken then return end
    if config.hits then
        pending.hit = true
        pending.broken = pending.broken or broken
        pending.weak = pending.weak or weak
    end
    return true
end

local function onDamage(event)
    if not current(event) then return end
    local target, entity = targetOf(event)
    local structure, generic = structureName(event, entity)
    if structure == false then return end
    local unit = unitKey(event, entity)
    if structure or generic or linkedStructure(event, entity, target, unit) then
        local mine = ownership(event.local_attacker, event.attacker, event.attacker_peer, event.attacker_entity, true)
        structureHit(target, unit, mine)
        return
    end
    local prior = ledger.targets[target]
    local mine = ownership(event.local_attacker, event.attacker, event.attacker_peer, event.attacker_entity)
    if not mine then
        if prior and mine == false then ledger.targets[target] = nil end
        return
    end
    local name = enemyName(event, entity, ledger.names[target] or (prior and prior.name))
    if not name then return end
    if target and killed[target] and killed[target].expires > clock then
        if not killed[target].foreign then refineName(killed[target], name) end
        return
    end
    if target and knownNames[name] then ledger.names[target] = name end
    local charger = isCharger(name)
    if event.event == 'entity_zone_damaged' then
        if event.downed and not charger then return end
        if markHit(event) and target and not charger then
            prior = prior or {}
            prior.name, prior.at, prior.zone = name, clock, clock
            ledger.targets[target] = prior
            pending.recheck = true
        end
        return
    end
    if target then
        prior = prior or {}
        prior.name, prior.at, prior.hit, prior.entity = name, clock, clock, entity
        prior.lethal, prior.needsDeath = event.health == 0, charger or event.downed
        ledger.targets[target] = prior
        pending.recheck = true
    end
    if event.downed and not charger then
        if config.down and (not target or (downed[target] or 0) <= clock) then
            if target then downed[target] = clock + 15 end
            queue('down', name, 1)
        end
        return
    end
    markHit(event)
end

local function disconnect()
    for _, sub in pairs(subscriptions) do sub:unsubscribe() end
    subscriptions, hub = {}, nil
    reset(false)
end

local function connect()
    local data = rawget(_G, 'HD2Data')
    if type(data) ~= 'table' or type(data.ready) ~= 'function' or not data.ready() then data = nil end
    if hub == data then return end
    disconnect()
    if not data then return end
    local function listen(name, callback)
        subscriptions[name] = data.on(name, function(event)
            if name ~= 'entity_spawned' and name ~= 'explosion' then
                demo, demoRequested = nil, nil
            end
            return callback(event)
        end, {owner = owner, id = name})
    end
    listen('mission_started', function(event) reset(false, event and event.mission) end)
    listen('mission_ended', function(event) if not event or current(event) then reset(true) end end)
    listen('entity_spawned', onSpawn)
    listen('entity_killed', onDeath)
    listen('entity_died', onDeath)
    listen('kill_attributed', onDeath)
    listen('bughole_destroyed', onHole)
    listen('player_kill_credited', onCredit)
    listen('explosion', onBlast)
    listen('entity_damaged', onDamage)
    listen('entity_zone_damaged', onDamage)
    hub = data
end

local function nearbyBlast(info)
    local pos = info.position
    if not pos or not pos.x or not pos.y or not pos.z then return false end
    local matched, source = false, nil
    for index = #ledger.blasts, 1, -1 do
        local blast = ledger.blasts[index]
        if blast.mine == true and math.abs(info.death - blast.at) <= .42 and within(pos, blast.pos, blast.enemyRadius) then
            if matched and source ~= blast.source then return true end
            matched, source = true, blast.source
        end
    end
    return matched, source
end

local function candidates()
    local result = {}
    for target, info in pairs(ledger.targets) do
        local rank, inferred
        local witness = info.hit or info.zone
        if info.death and clock - info.death <= .6 then
            if witness and math.abs(info.death - witness) <= 1.5 then rank = 3
            else
                local found, blast = nearbyBlast(info)
                if found then rank, inferred = 2, blast end
            end
        elseif not info.death and info.hit and not info.needsDeath and clock - info.hit <= .85 then
            if info.lethal then
                rank = 1
            elseif info.entity.is_valid then
                local ok, valid = pcall(info.entity.is_valid, info.entity)
                if ok and valid == false then rank = 1 end
            end
        end
        if rank then
            result[#result+1] = {target = target, name = info.name, rank = rank, at = info.at,
                witness = not info.needsDeath and witness, frame = info.frame,
                source = info.source or (inferred and '推定·' .. inferred), confidence = info.confidence or (inferred and 1 or 0)}
        end
    end
    table.sort(result, function(left, right)
        if left.rank ~= right.rank then return left.rank > right.rank end
        return left.at > right.at
    end)
    return result
end

local function expireBatches(batches, limit)
    while batches[1] and clock - batches[1].at > limit do table.remove(batches, 1) end
end

local function queueKill(name, count, entry)
    local row = queue('kill', name, count, entry)
    local audible = registered and config.confirmVolume > 0
    local priorKills = (streak and streak.count or 0) + pending.kill.count - count
    local batch = {tier = row.tier, count = count, played = 0, audible = audible,
        feedOwner = entry, priorKills = priorKills,
        due = clock + (audible and config.confirmDelay / 1000 or 0)}
    confirmations[#confirmations + 1] = batch
    return row, batch
end

local function matchingCredit(entry)
    local selected, best = nil, 0
    for index, batch in ipairs(ledger.unknown) do
        local age = clock - batch.at
        local sameFrame = entry.frame and entry.frame == batch.frame
        local witnessed = entry.witness and entry.witness <= batch.at and batch.at - entry.witness <= .85
        local conflicting = entry.source and batch.source and entry.confidence >= 2 and entry.source ~= batch.source
        if not conflicting and (sameFrame or witnessed or age <= creditWindow) then
            local rank = sameFrame and 4 or (witnessed and 2 or 1)
            if batch.source and entry.source == batch.source then rank = rank + 1 end
            if rank > best then selected, best = index, rank end
        end
    end
    return selected
end

local function identifyCredit(entry, slot)
    local name = entry.name
    local batch = ledger.unknown[slot]
    local row = batch.row
    local sequence = batch.sequence
    local index = sequence.count - batch.count + 1
    local tier = tiers[name] or light
    if sequence.limit and index > sequence.limit then
        local finale = sequence.collapsed
        while finale and finale.collapsed do finale = finale.collapsed end
        if finale and finale.played == 0 and tier.points >= finale.tier.points then
            finale.tier, finale.feedOwner = tier, entry
        end
    elseif index > sequence.played then
        sequence.corrected = sequence.corrected or {}
        sequence.corrected[index] = {tier = tier, feedOwner = entry}
    elseif flash and flash.sequence == sequence and flash.index == index then
        flash.tier, flash.feedOwner = tier, entry
    else
        for _, icon in ipairs(iconRow) do
            if icon.sequence == sequence and icon.index == index then
                icon.tier, icon.feedOwner = tier, entry
                break
            end
        end
    end
    row.count, batch.count = row.count - 1, batch.count - 1
    if row.count == 0 then
        for index, entry in ipairs(records) do
            if entry == row then table.remove(records, index); break end
        end
    end
    if batch.count == 0 then table.remove(ledger.unknown, slot) end
    if not entry.source then entry.source = batch.source end
    queue('kill', name, 1, entry)
    pending.kill.count = pending.kill.count - 1
    pending.kill.points = pending.kill.points - light.points
end

local function assignSource(entries, source)
    if not source or not entries then return end
    for _, entry in ipairs(entries) do
        if entry.source and entry.source ~= source then return end
    end
    for _, entry in ipairs(entries) do
        if not entry.source then entry.source, entry.confidence = source, 2 end
    end
end

local function reconcileStructures()
    local waiting = ledger.pendingHoles
    local index = 1
    while index <= #waiting do
        local hole = waiting[index]
        local result, source = evaluateHole(hole)
        if config.structures and result == 'accept' then
            markStructure(hole, false)
            local item = queueKill(hole.name, 1, {source = source})
            item.structure = true
        end
        if result == 'wait' and config.structures and clock - hole.at <= .15+1e-9 then
            index = index + 1
        else
            table.remove(waiting, index)
        end
    end
end

local function reconcile()
    local direct, unknown = ledger.direct, ledger.unknown
    expireBatches(direct, 1.5)
    expireBatches(unknown, evidenceWindow)
    expireBatches(ledger.blasts, 2)
    if ledger.pendingHoles[1] then reconcileStructures() end
    local credits, unmatched = pending.credits or 0, 0
    if pending.direct then
        if not direct[1] and not unknown[1] and credits == #pending.direct then
            assignSource(pending.direct, pending.source)
        end
        for _, entry in ipairs(pending.direct) do
            entry.pending = nil
            local slot = credits == 0 and matchingCredit(entry)
            if slot then
                identifyCredit(entry, slot)
            else
                queueKill(entry.name, 1, entry)
                if credits > 0 then credits = credits - 1 else unmatched = unmatched + 1 end
            end
        end
    end
    if not pending.direct and not unknown[1] and #direct == 1 and credits == direct[1].count then
        assignSource(direct[1].entries, pending.source)
    end
    while credits > 0 and direct[1] do
        local batch = direct[1]
        local paired = math.min(batch.count, credits)
        batch.entries = nil
        batch.count, credits = batch.count - paired, credits - paired
        if batch.count == 0 then table.remove(direct, 1) end
    end
    if unmatched > 0 then
        direct[#direct+1] = {count = unmatched, at = clock, entries = unmatched == #pending.direct and pending.direct or nil}
    end
    local retry = unknown[1] and next(ledger.targets) and (pending.recheck or clock >= (ledger.nextCheck or 0))
    if ledger.solo and (credits > 0 or retry) then
        ledger.nextCheck = clock + .05
        for _, info in ipairs(candidates()) do
            if credits == 0 and not unknown[1] then break end
            local slot = credits == 0 and matchingCredit(info)
            if credits > 0 or slot then
                if slot then
                    identifyCredit(info, slot)
                else
                    if not info.source then info.source = pending.source end
                    queueKill(info.name, 1, info)
                    credits = credits - 1
                end
                info.expires = clock + 4
                killed[info.target] = info
                ledger.targets[info.target], downed[info.target], ledger.names[info.target] = nil, nil, nil
            end
        end
    end
    if credits > 0 then
        local row, sequence = queueKill(statOnly, credits, {source = pending.source})
        unknown[#unknown+1] = {count = credits, at = clock, frame = ledger.frame, row = row, sequence = sequence, source = pending.source}
    end
    pending.direct, pending.credits, pending.recheck, pending.source = nil, nil, nil, nil
end

local function record(group)
    if #group > 3 then
        table.sort(group, function(left, right) return left.tier.points < right.tier.points end)
    end
    for _, item in ipairs(group) do
        item.born, item.player = clock, lastPlayer
        for index = #records, 1, -1 do
            local last = records[index]
            if clock - last.born >= 0.16 then break end
            if last.kind == item.kind and last.key == item.key then
                for _, info in ipairs(last.owners) do item.owners[#item.owners+1] = info end
                item.from = last.count * last.tier.points
                item.count = item.count + last.count
                for _, batch in ipairs(ledger.unknown) do
                    if batch.row == last then batch.row = item end
                end
                table.remove(records, index)
                break
            end
        end
        if #records == 3 then table.remove(records, 1) end
        records[#records + 1] = item
    end
end

local thresholds = {
    {3, 'TRIPLE KILL'}, {5, 'OVERLOAD'}, {10, 'SYSTEM BREACH'},
    {15, 'TOTAL WIPE'}, {25, 'EXTINCTION'}, {50, 'NULL EVENT'}
}

local function killPitch(tier, killNum, finale)
    if not config.streakPitch then return nil end
    if finale then return .90 end
    for index = 2, #thresholds do
        if killNum == thresholds[index][1] then return .92 end
    end
    local rise = armored[tier.icon] and .08 or .22
    return 1 + rise * math.min(1, math.max(0, killNum - 1) / 11)
end

local function capBurst()
    local keep, retained = burstCap - 1, 0
    local finale = {finale = true, played = 0, count = 1}
    for _, batch in ipairs(confirmations) do
        local last = batch.limit or batch.count
        local limit = math.min(last, batch.played + keep)
        if limit > batch.played then retained = retained + 1 end
        keep = keep - (limit - batch.played)
        if limit < last then
            finale.due = finale.due or batch.due
            finale.priorKills = finale.priorKills or (batch.priorKills + limit)
            finale.finalKillNum = batch.finalKillNum or (batch.priorKills + last)
            finale.audible = finale.audible or batch.audible
            local first = batch.corrected and limit + 1 or last
            for index = first, last do
                local pulse = batch.corrected and batch.corrected[index] or batch
                if not finale.tier or pulse.tier.points >= finale.tier.points then
                    finale.tier, finale.feedOwner = pulse.tier, pulse.feedOwner
                end
            end
            batch.limit, batch.collapsed = limit, finale
        end
    end
    for index = #confirmations, retained + 1, -1 do confirmations[index] = nil end
    confirmations[retained + 1] = finale
end

local function cadenceInterval()
    if not config.burstCadence then return toneInterval end
    local remaining = 0
    for _, batch in ipairs(confirmations) do
        remaining = remaining + (batch.limit or batch.count) - batch.played
    end
    if remaining > burstCap then capBurst() end
    if remaining <= 3 then return toneInterval end
    return toneInterval - .055 * math.min(1, (remaining - 3) / 12)
end

local function playFeedback(event)
    local interval = cadenceInterval()
    local due = lastSound + interval
    if interval < toneInterval then due = math.max(lastSound + .060, lastBeat + interval) end
    if clock + 1e-9 < due then return end
    local batch = confirmations[1]
    if batch then
        if clock + 1e-9 < batch.due then return end
        local index = batch.played + 1
        local pulse = batch.corrected and batch.corrected[index] or batch
        local sound = killSound(armored[pulse.tier.icon])
        local killNum = pulse.finalKillNum or (batch.priorKills + index)
        local pitch = killPitch(pulse.tier, killNum, pulse.finale)
        if batch.audible and not play(sound, 'kill', config.confirmVolume, pitch) then
            batch.retryUntil = batch.retryUntil or clock + .25
            if clock < batch.retryUntil then return end
            batch.audible = false
        end
        lastBeat = clock
        if interval < toneInterval and not batch.retryUntil then
            lastBeat = math.max(due, batch.due, clock - 1/30)
        end
        lastSound = clock
        batch.retryUntil = nil
        batch.played = index
        local strength = .18 + .82 * .74 ^ (killNum - 1)
        if batch.played == (batch.limit or batch.count) then table.remove(confirmations, 1) end
        flash, hit = {kind = 'kill', born = clock, tier = pulse.tier, sequence = batch, index = index,
            feedOwner = pulse.feedOwner, strength = strength}, nil
        if stacking() then
            if batch.priorKills == 0 and index == 1 then iconRow = {} end
            if #iconRow == rowLimit then table.remove(iconRow, 1) end
            iconRow[#iconRow+1] = flash
        end
    elseif event and event.kind == 'down' and play('down', 'kill', config.killVolume) then
        lastSound, lastBeat = clock, clock
    end
end

local function rollingScore(initial, points, elapsed, duration)
    duration = duration * flashScale()
    if not config.rollXp or duration <= 0 or elapsed >= duration then return points end
    local phase = math.max(0, elapsed / duration)
    return math.floor(points - (points - math.min(initial,points)) * (1-phase)^3 + .5)
end

local function scoreAt(chain)
    if not chain.changed then return chain.points end
    return rollingScore(chain.from, chain.points, clock - chain.changed, .19)
end

local function updateStreak(kills)
    settlement = nil
    streak = streak or {count = 0, points = 0, last = clock}
    local previous = streak.count
    if kills.points > 0 then
        streak.from = previous == 0 and math.min(light.points, kills.points) or scoreAt(streak)
        streak.changed = clock
        streak.points = streak.points + kills.points
    end
    if kills.count <= 0 then return end
    streak.last = clock
    streak.count = previous + kills.count
    if config.milestones then
        for index = #thresholds, 1, -1 do
            local threshold = thresholds[index]
            if previous < threshold[1] and streak.count >= threshold[1] then
                streak.badge, streak.awarded = threshold[2], clock
                break
            end
        end
    end
end

local function special(tier)
    return config.eliteFx and config.flashReduction < 100 and (tier.icon == 'elite' or tier.icon == 'boss')
end

local function advance()
    if streak and clock - streak.last >= config.streakWindow then
        if config.summary and streak.count >= 2 then
            settlement = {count = streak.count, points = streak.points, born = streak.last + config.streakWindow}
        end
        streak, ledger.unknown = nil, {}
    end
    if settlement and (clock - settlement.born >= .8 or not config.summary) then settlement = nil end
    if clock >= nextSweep then
        for target, entry in pairs(killed) do if clock >= entry.expires then killed[target] = nil end end
        for target, expiry in pairs(downed) do if clock >= expiry then downed[target] = nil end end
        for target, info in pairs(ledger.targets) do
            if clock - info.at > (info.hit and 3 or 6) then ledger.targets[target] = nil end
        end
        for target, info in pairs(ledger.structureHits) do
            if clock >= info.expires then ledger.structureHits[target] = nil end
        end
        for target, info in pairs(ledger.destroyedStructures) do
            if clock >= info.expires then ledger.destroyedStructures[target] = nil end
        end
        expireBatches(ledger.foreignStructures, 3)
        expireBatches(ledger.ownStructures, 4)
        nextSweep = clock + 1
    end
    while records[1] and clock - records[1].born >= 5.2 do table.remove(records, 1) end
    if flash and clock - flash.born >= (flash.kind == 'down' and .56 or (special(flash.tier) and 1.18 or 1)) then flash = nil end
    if hit and (not config.hits or clock - hit.born >= 0.4) then hit = nil end
    refreshPlayers()
    reconcile()
    local event = pending.kill or pending.down
    playFeedback(event)
    if event then
        if pending.down then record(pending.down) end
        if pending.kill then
            updateStreak(pending.kill)
            record(pending.kill)
        end
        if event.kind == 'down' and not confirmations[1] then
            if not flash or clock - flash.born >= .18 then
                flash, hit = {kind = 'down', born = clock, tier = event.best}, nil
            elseif flash.kind == 'down' and event.best.points > flash.tier.points then
                flash.tier = event.best
            end
        end
    elseif pending.hit and clock - lastHit >= .075 and (not flash or clock - flash.born > .24) then
        hit, lastHit = {born = clock, broken = pending.broken, weak = pending.weak}, clock
        play('hit', 'hit', config.hitVolume)
    elseif pending.hit and hit and (pending.broken or pending.weak) then
        hit.broken = hit.broken or pending.broken
        hit.weak = hit.weak or pending.weak
    else
        if not pending.hit then return end
    end
    pending = {}
end

local function tint(rgb, alpha)
    return {rgb[1], rgb[2], rgb[3], math.floor(255 * math.min(1, math.max(0, alpha)) + .5)}
end

local function drawHit(centerX, centerY)
    local frame = (clock - hit.born) * 30
    local reach = {10, 29, 21, 16, 13, 11}
    local inner = reach[math.floor(frame)+1] or 10
    local outer = inner + (frame >= 1 and frame < 4 and 11 or 7)
    local scale = config.markScale * config.cornerScale
    local ink = config.hitKinds and (hit.weak and {44,255,205} or white) or themes[1].secondary
    if hit.broken then ink = {250,215,66} end
    local color = tint(ink, .94 * math.min(1,(12-frame)/8))
    for horizontal = -1, 1, 2 do
        for vertical = -1, 1, 2 do
            local stepX, stepY = horizontal*scale, vertical*scale
            surface:line(centerX+stepX*inner, centerY+stepY*inner, centerX+stepX*outer,
                centerY+stepY*outer, 1.65*scale, color)
        end
    end
end

local flashKeys = {
    {'hollow',120,{255,255,251},0,{255,209,220}},
    {'hollow',120,{255,251,249},1,{255,79,150}},
    {'solid',120,{255,239,247},2,{255,60,149}},
    {'solid',120,{255,213,237},3,{255,52,128}},
    {'hollow',60,{255,49,122},4,{255,41,108}},
    {'hollow',60,{255,38,110},4,{255,33,99}},
    {'solid',49,{255,30,107},5,palette.primary},
    {'solid',34,{255,24,94},5,palette.primary}
}

local function blend(base, rgb, intensity)
    local result = {}
    for channel = 1, 3 do
        result[channel] = math.floor(base[channel] + (rgb[channel]-base[channel])*intensity + .5)
    end
    return result
end

themes[1].keys = flashKeys
for index = 2, #themes do
    local theme = themes[index]
    theme.keys = {}
    for frame, key in ipairs(flashKeys) do
        theme.keys[frame] = {key[1],key[2],blend(white,theme.primary,(frame-1)/7),key[4],
            blend(theme.soft,theme.secondary,(frame-1)/7)}
    end
end

local function flashColor(rgb)
    if config.flashReduction == 0 or rgb == palette.primary then return rgb end
    return blend(palette.primary, rgb, flashScale())
end

local function eliteFrame(centerX, centerY, age, boss, scale)
    local phase = math.min(1, age / (boss and .48 or .36))
    if phase >= 1 then return end
    local extent = (42 + (boss and 36 or 25) * (1-(1-phase)^3)) * scale
    local intensity = (1-phase)*flashScale()
    local color = tint(palette.primary, intensity*.94)
    local accent = tint(white, intensity*.82)
    for horizontal = -1,1,2 do
        local edge = centerX + horizontal*extent
        for vertical = -1,1,2 do
            local top = centerY + vertical*extent*.72
            surface:line(edge,top,edge-horizontal*15*scale,top,2*scale,color)
            surface:line(edge,top,edge,top-vertical*10*scale,2*scale,color)
            for index = 1,(boss and 4 or 2) do
                local height = centerY+vertical*index*5*scale
                surface:line(edge,height,edge-horizontal*(index==1 and 9 or 4)*scale,height,1.5*scale,accent)
            end
            local shard = extent*(1+phase*.42)
            surface:line(centerX+horizontal*shard,centerY+vertical*shard*.44,
                centerX+horizontal*(shard+5*scale),centerY+vertical*(shard*.44+2*scale),2*scale,color)
        end
    end
end

local function belowReceipts(screen)
    local extraRows = config.receipts and math.max(0, #records-1) or 0
    return math.min(screen.h - 52, config.receiptHeight + extraRows*receiptSpacing + 18)
end

local function iconLayout(screen, down)
    local centerX, centerY = screen.w/2, screen.h/2
    local scale, corners = config.markScale, config.markScale * config.cornerScale
    if down or config.iconPosition == 1 then return centerX, centerY, scale, corners end
    local radius = math.max(60*scale, 120*corners)
    if config.iconPosition == 2 then
        local top = belowReceipts(screen)
        local fit = math.min(1, (screen.h - top - 6)/(2*radius))
        return centerX, top+radius*fit, scale*fit, corners*fit
    end
    local function coordinate(span, percent)
        return math.max(radius, math.min(span-radius, span*percent/100))
    end
    return coordinate(screen.w, config.iconX), coordinate(screen.h, config.iconY), scale, corners
end

local function drawFlash(screen)
    local down = flash.kind == 'down'
    local intensity = flashScale()
    local centerX, centerY, scale, corners = iconLayout(screen, down)
    local elite = not down and special(flash.tier)
    if elite then eliteFrame(centerX, centerY, clock-flash.born, flash.tier.icon == 'boss', corners) end
    local frame = math.floor((clock-flash.born)*30 + .0001) - (down and 1 or 0)
    if not down and confirmations[1] then
        frame = math.max(frame, math.min(8, math.floor((clock-flash.born)*80 + .0001)))
    end
    local function stamp(texture, span, rgb, opacity)
        local size = span * scale
        if texture:sub(1,5) == 'flare' then
            if intensity == 0 then return end
            opacity = opacity * intensity
            size = span * corners
        else
            if intensity < 1 then
                local base = 30 + 25 * math.max(0,1-math.max(0,frame)/6)
                size = (base + (span-base)*intensity) * scale
                rgb = flashColor(rgb)
                if intensity < .5 then texture = down and 'hollow' or 'solid' end
                local steady = math.min(.88, math.max(0, (down and 16-frame or 30-frame)/18))
                opacity = steady + (opacity-steady)*intensity
            end
            if scale < config.markScale then size = math.max(size, math.min(16, 30*config.markScale)) end
            texture = texture .. flash.tier.icon
        end
        surface:image(images .. texture, centerX - size/2, centerY - size/2, size, size, {color = tint(rgb, opacity)})
    end
    local opacity = down and math.min(1,(16-frame)/6) or math.min(1,((elite and 36 or 30)-frame)/19)
    if frame == -1 then
        stamp('solid',120,white,.98)
        stamp('flare2',60,palette.primary,.72)
        return
    end
    local key = palette.keys[frame+1]
    if key then
        stamp('flare' .. key[4],240,key[5],1)
        stamp(key[1],key[2],key[3],1)
    else
        if frame < 19 then stamp('flare5',240,palette.secondary,(19-frame)/13) end
        if not down and frame == 10 then
            if intensity == 1 then return end
            opacity = 0
        end
        if not down and frame == 11 then opacity = .4 end
        stamp('solid',30,down and palette.down or palette.primary,opacity)
    end
end

local function rowOpacity()
    local last = iconRow[#iconRow]
    if not last then return 0 end
    if not stacking() then
        if not demo then iconRow = {} end
        return 0
    end
    if confirmations[1] then return 1 end
    local deadline = math.max(last.born + .75, streak and streak.last + config.streakWindow or 0)
    if demo then deadline = demo.start + 2.55 end
    if clock >= deadline then
        if flash == last then flash = nil end
        iconRow = {}
        return 0
    end
    return math.min(1, (deadline-clock)/.25)
end

local previewTiers = {'', 'medium', 'heavy'}
local function drawIconRow(screen, preview, opacity)
    local count = preview and #previewTiers or #iconRow
    local top = belowReceipts(screen)
    local available = screen.h - top - 6
    local size = math.min(30*config.markScale, available/1.5, (screen.w-24)/(rowLimit*1.6+2))
    local span = math.min(available, size*3*config.cornerScale)
    local centerY = top + math.max(size*1.5, span)/2
    local spacing = size*1.6
    for index = 1, count do
        local centerX = screen.w/2 + (index-(count+1)/2)*spacing
        local tier = preview and previewTiers[index] or iconRow[index].tier.icon
        local newest = not preview and index == count
        local age = newest and clock-iconRow[index].born or 0
        local pop = newest and flashScale()*math.max(0, 1-age/.15)^2 or 0
        if newest and special(iconRow[index].tier) then
            eliteFrame(centerX, centerY, age, tier == 'boss', math.min(span/240, size/100))
        end
        if pop > 0 then
            surface:image(images .. 'flare0', centerX-span/2, centerY-span/2, span, span, {color=tint(palette.primary,pop)})
        end
        local width = size*(1+.5*pop)
        local form = pop > .4 and 'hollow' or 'solid'
        local color = preview and (palette.preview or palette.primary) or (pop > .4 and flashColor(white) or palette.primary)
        local strength = 1-.55*(count-index)/math.max(1,count-1)
        surface:image(images .. form .. tier, centerX-width/2, centerY-width/2, width, width,
            {color=tint(color,opacity*strength)})
    end
end

local widths, widthCount, lastFont = {}, 0, nil
local function measure(value, size)
    local bucket = widths[size]
    if bucket and bucket[value] then return bucket[value] end
    if widthCount >= 256 then widths, widthCount, bucket = {}, 0, nil end
    bucket = bucket or {}
    widths[size] = bucket
    bucket[value] = surface:measure(value, size)
    widthCount = widthCount + 1
    return bucket[value]
end

local function text(value, posX, posY, size, color, align)
    surface:text(value,posX,posY,{size=size,color=color,align=align or 'left',valign='middle'})
end

local function drawAward(screen)
    local center = screen.w/2
    local top = config.receiptHeight - 68
    local settled = settlement and config.summary
    local title, born, duration
    if settled then
        title = settlement.count .. ' KILL STREAK   /   +' .. settlement.points .. ' PTS'
        born, duration = settlement.born, .8
        top = config.receiptHeight - 36
    elseif streak and config.milestones and streak.badge then
        title, born, duration = streak.badge, streak.awarded, .92
    else
        return
    end
    local age = clock - born
    if age >= duration then return end
    local fade = math.min(1, (duration-age)/.2)
    local motion = 1 - flashScale()*math.max(0,1-age/.14)
    local clearance = math.max(74, 60*config.markScale+18)
    if top < screen.h/2+clearance then top = screen.h/2-clearance-6 end
    top = top + (1-motion)*6
    local size = settled and 16 or 18
    local half = math.max(85,measure(title,size)/2+25)
    local accent = tint(palette.primary,fade)
    surface:rect(center-half,top-14,2*half,28,tint(palette.panel,.88*fade))
    surface:rect(center-half,top+14,math.max(1,2*half*(1-age/duration)),2,accent)
    for side = -1,1,2 do
        local edge = center+side*(half+8*(1-motion))
        surface:rect(edge-1,top-14,3,28,accent)
        for index = 1,2 do
            local notch = edge+side*index*6
            surface:line(notch-side*2,top+6,notch+side*2,top-6,2,accent)
        end
    end
    text(title,center,top,size,tint(settled and white or palette.soft,fade),'center')
end

local function drawStreak(screen)
    if not config.receipts or not streak or streak.count < 2 then return end
    local age = clock - streak.last
    local window = demo and (demo.start + 2.55 - streak.last) or config.streakWindow
    local remaining = window - age
    local fade = math.min(1, remaining / .25)
    local title = streak.count .. ' 连杀'
    local total = '累计 +' .. scoreAt(streak) .. '分数'
    local pop = config.rollXp and streak.changed and flashScale()*math.max(0,1-(clock-streak.changed)/.22) or 0
    local size = 15 + math.floor(3*pop+.5)
    local badge = math.max(68, measure(title,15) + 18)
    local body = math.max(122, measure('累计 +' .. streak.points .. '分数',18) + 22)
    local width = badge + body
    local left, top = (screen.w - width) / 2, config.receiptHeight - 31
    surface:rect(left,top-11,badge,22,tint(palette.primary,fade*.95))
    surface:rect(left+badge,top-11,body,22,tint(palette.body,fade*.88))
    surface:rect(left,top+12,math.max(1,width*remaining/window),2,tint(palette.primary,fade))
    text(title,left+badge/2,top,15,tint(config.theme == 1 and white or palette.panel,fade),'center')
    text(total,left+badge+body/2,top,size,tint(white,fade),'center')
end

local function rowSource(item)
    if not config.sources or not item.owners[1] then return end
    local source = item.owners[1].source
    if not source then return end
    for index = 2,#item.owners do
        if item.owners[index].source ~= source then return end
    end
    return source
end

local function feedPulse(item)
    if config.flashReduction == 100 or not flash or not flash.feedOwner then return 0 end
    local elapsed = clock - flash.born
    if elapsed >= .105 then return 0 end
    for _, entry in ipairs(item.owners) do
        if entry == flash.feedOwner then return flashScale() * flash.strength * (1 - elapsed / .105)^2 end
    end
    return 0
end

local function feedIcon(item, source, left, top, opacity)
    local center = left+10
    local pulse = feedPulse(item)
    local color = tint({222,232,239},opacity*(.84+.16*pulse))
    if pulse > 0 then
        for side = -1,1,2 do
            surface:rect(center+side*9-1, top-1-2*pulse, 2, 2+4*pulse, tint(palette.primary,opacity*pulse))
        end
    end
    if source and source:find('飞鹰',1,true) then
        surface:line(left+2,top+4,center,top-5,2,color)
        surface:line(center,top-5,left+18,top+4,2,color)
        surface:line(center,top-5,center,top+6,2,color)
    elseif source and source:find('轨道',1,true) then
        for side = -1,1,2 do
            surface:line(center+side*7,top,center,top-6,1.5,color)
            surface:line(center+side*7,top,center,top+6,1.5,color)
        end
        surface:rect(center-1.5,top-1.5,3,3,color)
    elseif source and (source:find('哨',1,true) or source:find('炮台',1,true)) then
        surface:rect(left+4,top-5,8,7,color)
        surface:rect(left+12,top-4,6,2,color)
        for side = -1,1,2 do surface:line(left+8,top+1,left+8+side*5,top+7,2,color) end
    else
        local extent = 5.5 + 1.5*pulse
        for horizontal = -1,1,2 do
            for vertical = -1,1,2 do
                surface:line(center+horizontal*2.2,top+vertical*2.2,
                    center+horizontal*extent,top+vertical*extent,2+.6*pulse,color)
            end
        end
        surface:rect(center-1.5,top-1.5,3,3,tint(palette.primary,opacity))
    end
    if pulse > 0 then
        surface:line(center-6,top,center+6,top,1.8,tint(white,opacity*pulse))
    end
end

local function drawLog(screen, feed)
    if not feed then
        drawAward(screen)
        drawStreak(screen)
        if not config.receipts then return end
    end
    for index, item in ipairs(records) do
        local age = clock - item.born
        local opacity = math.min(1,(5.2-age)/.48)
        local down = item.kind == 'down'
        local combo = item.count > 1 and (' x' .. item.count) or ''
        local anonymous = item.target == statOnly or item.target == unnamed
        local tag = (anonymous and (down and '击倒确认' or '击杀确认') or item.target) .. combo
        if feed then
            local left = screen.w*.08 - math.max(0, 19 - age*90)
            local top = config.feedHeight - (#records-index)*19
            local width = measure(item.player,15)
            local marker = left + width + 24
            local target = marker + 26
            local source = rowSource(item)
            local extra = source and measure(source,13)+14 or 0
            if target+extra+measure(tag,15)+28 > screen.w/2-45 then source = nil end
            if source then target = target + extra end
            local dim = tint({204,215,223},opacity*.92)
            local function arrow(posX, posY, endX, endY)
                surface:line(posX,posY,endX,endY,1.6,dim)
            end
            local back = flashScale()*math.max(0,1-age/.19)
            local tagEnd = target + measure(tag,15)
            if back > 0 then surface:rect(left+11,top-9,tagEnd-left-6+(down and 0 or 22),18,tint(palette.panel,back*.55)) end
            arrow(left,top,left+10,top)
            arrow(left+5,top-5,left+10,top)
            arrow(left+5,top+5,left+10,top)
            text(item.player,left+18,top,15,tint(palette.player,opacity))
            if down then
                local middle = marker + 10
                arrow(middle,top-6,middle,top+3)
                arrow(middle-5,top-2,middle,top+3)
                arrow(middle+5,top-2,middle,top+3)
                arrow(middle-6,top+6,middle+6,top+6)
            else
                feedIcon(item,source,marker,top,opacity)
                if source then
                    surface:rect(marker+24,top-8,extra-4,16,tint(palette.badge,.8*opacity))
                    text(source,marker+29,top,13,tint(palette.source,opacity))
                end
            end
            text(tag,target,top,15,tint(palette.primary,opacity))
            if not down then
                surface:image(images..'solid'..item.tier.icon,tagEnd+4,top-9,18,18,{color=tint(palette.primary,opacity)})
            end
        end
        if not feed and age > .08 then
            local center = screen.w/2 - 6
            local top = config.receiptHeight + (index-1)*receiptSpacing
            local points = item.count * (down and 10 or item.tier.points)
            local shown = down and points or rollingScore(item.from or 1, points, age-.08, .09)
            local amount = '+' .. shown .. '分数'
            local action = anonymous and tag or (item.structure and '摧毁' or down and '击倒' or '消灭') .. tag
            local fade = opacity * math.min(1,(age-.08)/.27)
            local panel = tint(palette.receipt, .55*fade)
            local lettering = tint({220,225,233},.85*fade)
            local span = math.max(86, measure(action,15)+14)
            local emphasize = not down and special(item.tier)
            local amountSize = emphasize and 15 or 13
            local right = math.max(74,measure('+' .. points .. '分数',amountSize)+12)
            surface:rect(center-18-span,top-9,span,19,panel)
            surface:rect(center+12,top-9,right,19,panel)
            surface:rect(center,top-9,1,19,tint(white,.43*fade))
            text(action,center-18-span/2,top,15,lettering,'center')
            text(amount,center+12+right/2,top,amountSize,emphasize and tint(palette.emph,fade) or lettering,'center')
        end
    end
end

local feedSurface, reticleSurface, fxSurface
local feedDrawn, reticleDrawn, fxDrawn, signature, fxSignature

local function destroySurfaces()
    if feedSurface then feedSurface:destroy() end
    if reticleSurface then reticleSurface:destroy() end
    if fxSurface then fxSurface:destroy() end
    feedSurface, reticleSurface, fxSurface, surface = nil, nil, nil, nil
    feedDrawn, reticleDrawn, fxDrawn = false, false, false
    signature, fxSignature = nil, nil
    widths, widthCount, lastFont = {}, 0, nil
end

local function feedChanged(width)
    local dirty = not signature or signature.width ~= width or signature.height ~= config.feedHeight
        or signature.theme ~= palette or signature.reduction ~= config.flashReduction
        or signature.sources ~= config.sources or #signature ~= #records
    for index, item in ipairs(records) do
        local age = clock - item.born
        if age < .22 or age > 4.70 or feedPulse(item) > 0 then
            signature = nil
            return true
        end
        local prior = signature and signature[index]
        if not prior or prior.item ~= item or prior.count ~= item.count or prior.target ~= item.target
            or prior.tier ~= item.tier or prior.source ~= rowSource(item) then dirty = true end
    end
    if dirty then
        signature = {width=width, height=config.feedHeight, theme=palette,
            reduction=config.flashReduction, sources=config.sources}
        for index, item in ipairs(records) do
            signature[index] = {item=item, count=item.count, target=item.target, tier=item.tier, source=rowSource(item)}
        end
    end
    return dirty
end

local function fxChanged(screen, log, effects, rowAlpha, preview)
    if not log or effects or preview or rowAlpha > 0 or settlement or (streak and streak.count >= 2) then
        fxSignature = nil
        return true
    end
    local prior = fxSignature
    local dirty = not prior or prior.width ~= screen.w or prior.height ~= config.receiptHeight
        or prior.reduction ~= config.flashReduction or prior.rollXp ~= config.rollXp
        or prior.eliteFx ~= config.eliteFx or prior.theme ~= palette or #prior ~= #records
    for index, item in ipairs(records) do
        local age = clock - item.born
        if age < .36 or age > 4.70 then
            fxSignature = nil
            return true
        end
        local row = prior and prior[index]
        if not row or row.item ~= item or row.count ~= item.count or row.target ~= item.target
            or row.tier ~= item.tier or row.kind ~= item.kind then dirty = true end
    end
    if dirty then
        fxSignature = {width=screen.w, height=config.receiptHeight, reduction=config.flashReduction,
            rollXp=config.rollXp, eliteFx=config.eliteFx, theme=palette}
        for index, item in ipairs(records) do
            fxSignature[index] = {item=item, count=item.count, target=item.target, tier=item.tier, kind=item.kind}
        end
    end
    return dirty
end

local function draw(gui)
    if hostGui ~= gui then
        destroySurfaces()
        hostGui = gui
    end
    if not gui then return end
    local rowAlpha = rowOpacity()
    local feed = #records > 0 and config.feed
    local log = (#records > 0 and config.receipts) or settlement
        or (streak and ((config.receipts and streak.count >= 2)
            or (config.milestones and streak.badge and clock-streak.awarded < .92)))
    if demo or flash or hit or confirmations[1] or rowAlpha > 0 then iconPreviewUntil = 0 end
    local preview = clock < iconPreviewUntil
    local effects = flash or preview or rowAlpha > 0
    if not feedSurface then
        if not (feed or log or hit or effects) then return end
        reticleSurface = gui.canvas({layer=76})
        feedSurface = gui.canvas({layer=78})
        fxSurface = gui.canvas({layer=80})
    end
    local screen
    if feed or log or hit or effects then screen = fxSurface:screen() end
    if feed or log then
        local font = fxSurface:status().font
        if font ~= lastFont then
            widths, widthCount, lastFont = {}, 0, font
            signature, fxSignature = nil, nil
        end
        if not font then feed, log = false, false end
    end
    if feed then
        if feedChanged(screen.w) then
            surface = feedSurface
            surface:begin()
            drawLog(screen, true)
            surface:finish()
            feedDrawn = true
        end
    elseif feedDrawn then
        feedSurface:clear()
        feedDrawn, signature = false, nil
    end
    if hit then
        surface = reticleSurface
        surface:begin()
        drawHit(screen.w/2, screen.h/2)
        surface:finish()
        reticleDrawn = true
    elseif reticleDrawn then
        reticleSurface:clear()
        reticleDrawn = false
    end
    if not (effects or log) then
        if fxDrawn then
            fxSurface:clear()
            fxDrawn, fxSignature = false, nil
        end
        return
    end
    if not fxChanged(screen, log, effects, rowAlpha, preview) then return end
    surface = fxSurface
    surface:begin()
    if flash and (flash.kind == 'down' or rowAlpha == 0) then drawFlash(screen) end
    if rowAlpha > 0 then
        drawIconRow(screen, false, rowAlpha)
    elseif preview and stacking() then
        drawIconRow(screen, true, 1)
    elseif preview then
        local posX, posY, scale = iconLayout(screen)
        local size = 60*scale
        surface:image(images .. 'hollow', posX-size/2, posY-size/2, size, size, {color = tint((palette.preview or palette.primary), .9)})
    end
    if log then drawLog(screen, false) end
    surface:finish()
    fxDrawn = true
end

local timeline = {{0}, {.22}, {.44}, {.72,'武斗虫'}, {1.05,'强袭虫','飞鹰空袭'}, {1.42,'吐酸泰坦'}}

local function drawDemo(gui)
    local age = clock - demo.start + 1e-9
    while timeline[demo.next] and age >= timeline[demo.next][1] do
        local index = demo.next
        local cue = timeline[index]
        local born = demo.start + cue[1]
        demo.next = index + 1
        if index <= 3 then
            demo.hit = {born=born, weak=index == 2, broken=index == 3}
            if config.hits then play('hit', 'hit', config.hitVolume) end
        else
            local target = cue[2]
            local tier, info = tiers[target] or light, {source=cue[3]}
            local count = index - 3
            demo.records[count] = {born=born, kind='kill', target=target, tier=tier, count=1,
                player=lastPlayer, owners={info}}
            demo.icons[count] = {kind='kill', born=born, tier=tier, feedOwner=info, strength=.18+.82*.74^(count-1)}
            local previous = demo.streak and demo.streak.points or 0
            demo.streak = {last=born, changed=born, count=count, points=previous+tier.points,
                from=previous, badge=count == 3 and thresholds[1][2] or nil, awarded=born}
            demo.hit = nil
            play(killSound(armored[tier.icon]), 'kill', config.confirmVolume, killPitch(tier, count))
        end
    end
    local realRecords, realIcons, realHit, realFlash = records, iconRow, hit, flash
    local realStreak, realSettlement, realQueue = streak, settlement, confirmations
    records, iconRow, confirmations = demo.records, demo.icons, demo.queue
    hit, flash = config.hits and demo.hit or nil, iconRow[#iconRow]
    streak, settlement = demo.streak, nil
    if flash and clock-flash.born >= (special(flash.tier) and 1.18 or 1) then flash = nil end
    if age >= 2.55 then
        if config.summary and age < 3.35 then
            settlement = {born=demo.start+2.55, count=streak.count, points=streak.points}
        end
        streak, flash, iconRow = nil, nil, demo.queue
    end
    local ok, problem = pcall(draw, gui)
    records, iconRow, hit, flash = realRecords, realIcons, realHit, realFlash
    streak, settlement, confirmations = realStreak, realSettlement, realQueue
    if not ok then error(problem) end
end

function mod.on_enable()
    active = true
    reset(false)
end

function mod.on_update(ctx, dt)
    if not active then return end
    local elapsed = math.max(0, tonumber(dt) or tonumber(ctx) or 0)
    if elapsed > .5 then confirmations = {} end
    clock = clock + elapsed
    local host = rawget(_G, 'MDL3') or rawget(_G, 'MDL')
    local audio, gui = host and host.audio, host and host.gui
    checkMenu(host, ctx)
    resetIconPosition()
    prepareAudio(audio and (audio.api or 0) >= 1 and audio or nil)
    updateSoundPreview()
    connect()
    advance()
    gui = gui and (gui.api or 0) >= 1 and gui or nil
    if config.demoShowcase then releaseButton('demoShowcase') end
    if demoRequested then
        demo = {start=clock, next=1, records={}, icons={}, queue={}}
        demoRequested = nil
    end
    if demo and clock-demo.start >= 3.45-1e-9 then demo = nil end
    if demo then drawDemo(gui) else draw(gui) end
end

function mod.on_disable()
    active = false
    disconnect()
    destroySurfaces()
    demo, demoRequested = nil, nil
    if hostAudio then hostAudio.release(owner) end
    hostGui, hostAudio, registered = nil, nil, false
    menu, menuBindings, nextMenuCheck, soundPreview = nil, {}, 0, nil
end

return mod
