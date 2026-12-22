# HD2Data API 使用说明 / HD2Data API Usage Guide

> 适用于 HD2 Data Hub 0.7.5（接口与 0.7.0 相同）/ For HD2 Data Hub 0.7.5 (same API as 0.7.0)

---

## 目录 / Contents

1. [快速开始 / Quick start](#1-快速开始--quick-start)
2. [通用约定 / Conventions](#2-通用约定--conventions)
3. [函数一览 / Function list](#3-函数一览--function-list)
4. [本地玩家 / Local player](#4-本地玩家--local-player)
5. [小队 / Squad](#5-小队--squad)
6. [事件 / Events](#6-事件--events)
7. [战略配备 / Stratagems](#7-战略配备--stratagems)
8. [瞄准 / Aim](#8-瞄准--aim)
9. [打击范围 / Strikes](#9-打击范围--strikes)
10. [敌人池预测 / Enemy pool](#10-敌人池预测--enemy-pool)
11. [增强剂与状态效果 / Boosters and status effects](#11-增强剂与状态效果--boosters-and-status-effects)
12. [大厅 / Lobby](#12-大厅--lobby)
13. [背包 / Backpacks](#13-背包--backpacks)
14. [部位、标记、场上实体、击杀归因 / Zones, marks, field entities, kill attribution](#14-部位标记场上实体击杀归因--zones-marks-field-entities-kill-attribution)
15. [状态、刷新率与诊断 / State, refresh rates, diagnostics](#15-状态刷新率与诊断--state-refresh-rates-diagnostics)
16. [对象类型 / Object types](#16-对象类型--object-types)
17. [完整示例 / Full example](#17-完整示例--full-example)

---

## 1. 快速开始 / Quick start

**中文**
你的 MOD 只需要读全局表 `HD2Data`。玩家需要安装并启用 **HD2 Data Hub**。
加载顺序不固定，所以**不要在文件顶层缓存** `HD2Data`，每次用的时候再取：

**English**
Your mod only reads the global table `HD2Data`. Players need **HD2 Data Hub** installed and enabled.
Load order is not fixed, so **do not cache** `HD2Data` at file top level; fetch it every time you use it:

```lua
local function hub()
    local D = rawget(_G, 'HD2Data')
    if D and D.ready() then return D end
    return nil
end

-- 每帧 / every frame
local D = hub()
local me = D and D.player()
if me then print(me.name, me.health, me.health_max) end
```

**中文**
- 大多数“取数据”的函数需要**持续调用**（例如每帧一次）。调用后约 3 秒内数据会一直更新；停止调用后自动停止，不产生开销。
- **第一次调用的那一帧通常返回 `nil`**，下一帧开始有值。
- 事件用 `D.on(...)` 订阅，只有被订阅的事件才会产生。

**English**
- Most data functions must be **called continuously** (e.g. once per frame). Data keeps updating for about 3 seconds after each call; when you stop calling, it stops by itself at no cost.
- **The first call usually returns `nil`** on that frame; values arrive from the next frame on.
- Subscribe to events with `D.on(...)`; only subscribed events are produced.

---

## 2. 通用约定 / Conventions

| 中文 | English |
|---|---|
| 任何字段都可能是 `nil`（这一帧读不到或数值不合理），使用前先判空。 | Any field may be `nil` (not available this frame or not plausible). Always check before use. |
| 血量、弹药、数量都是游戏内整数。 | Health, ammo and counts are in-game integers. |
| 坐标单位为米，时间单位为秒（另有说明除外）。 | Positions are in metres, times in seconds (unless stated otherwise). |
| `peer` 是 16 位十六进制字符串。 | `peer` is a 16-digit hexadecimal string. |
| 实体 id 是整数，只在当前任务内有效。 | Entity ids are integers, valid only within the current mission. |
| 返回的表是只读的，不要修改；下一帧会被替换。 | Returned tables are read-only; do not modify them. They are replaced next frame. |
| `D.api`（API 级别）只增不改：新增字段不会破坏旧用法。 | `D.api` (API level) only grows: new fields never break existing usage. |

---

## 3. 函数一览 / Function list

| 函数 / Function | 返回 / Returns | 调用方式 / How to call |
|---|---|---|
| `D.version` / `D.api` | Hub 版本字符串 / API 级别 · Hub version string / API level | 字段 · field |
| `D.ready()` | `true` 表示可用 · `true` when usable | 任意 · any time |
| `D.state()` | `state, reason` | 任意 · any time |
| `D.build()` | 游戏版本匹配信息 · game version match info | 任意 · any time |
| `D.player()` | 本地玩家，第二返回值为数据年龄（秒）· local player; 2nd value = data age (s) | 持续调用 · keep calling |
| `D.player_ammo()` | 本地玩家 + 弹药 · local player + ammo | 持续调用 · keep calling |
| `D.players(detail)` | 小队数组 · squad array | 持续调用 · keep calling |
| `D.stratagems()` | 每个玩家的战略配备 · stratagems of every player | 持续调用 · keep calling |
| `D.stratagem_catalog(t)` | 战略配备目录 · stratagem catalogue | 缓存，首次 `nil` · cached, first call `nil` |
| `D.aim()` | 本地瞄准 · local aim | 持续调用 · keep calling |
| `D.strikes()` | 正在进行的打击 · active strikes | 持续调用 · keep calling |
| `D.strike_catalog(key)` | 打击目录 · strike catalogue | 缓存，首次 `nil` · cached, first call `nil` |
| `D.enemy_pool(refresh)` | 敌人池预测 · predicted enemy pool | 请求一次算一次 · computed on request |
| `D.buffs()` | 增强剂与状态效果 · boosters and status effects | 持续调用 · keep calling |
| `D.lobby()` | 当前房间 · current lobby | 持续调用 · keep calling |
| `D.lobby_search()` | 大厅浏览结果 · lobby browser results | 持续调用 · keep calling |
| `D.backpacks()` | 每个玩家的背包 · every player's backpack | 持续调用 · keep calling |
| `D.zones(entity)` | 实体的部位血量 · damage zones of an entity | 持续调用，最多 16 个实体 · keep calling, max 16 entities |
| `D.marks()` | 被标记的实体 · marked entities | 持续调用 · keep calling |
| `D.entities(filter)` | 场上实体（哨戒炮、载具等）· field entities (sentries, vehicles…) | 持续调用 · keep calling |
| `D.mission()` | `{in_mission, epoch, now}` | 任意 · any time |
| `D.on(name, cb, opts)` | 订阅对象 · subscription object | 订阅 · subscribe |
| `D.events()` | 全部事件名 · all event names | 任意 · any time |
| `D.event_status()` | 每个事件的状态 · status per event | 任意 · any time |
| `D.subscriptions()` | 全部订阅的说明 · all subscriptions | 任意 · any time |
| `D.set_option(key, value)` | `true` / `false` | 任意 · any time |
| `D.set_rate(feature, hz, owner)` | `true` / `false`, 原因 · reason | 任意 · any time |
| `D.diagnostics()` | 诊断信息 · diagnostics | 任意 · any time |

---

## 4. 本地玩家 / Local player

```lua
local me = D.player()          -- 只要血量、位置等 / health, position, etc.
local me2 = D.player_ammo()    -- 另外带弹药 / also with ammo
```

**中文**：不在任务中或没有化身时返回 `nil`。`D.player()` 的第二个返回值是数据年龄（秒）；`D.player_ammo()` 只有一个返回值。
**English**: Returns `nil` outside a mission or without an avatar. `D.player()` returns the data age (s) as a second value; `D.player_ammo()` returns one value only.

| 字段 / Field | 中文 | English |
|---|---|---|
| `name` | 玩家名 | Player name |
| `peer` / `slot` | peer / 玩家槽 0..3 | peer / player slot 0..3 |
| `is_local` | 恒为 `true` | Always `true` |
| `entity` / `player_entity` | 化身实体 id / 玩家实体 id | Avatar entity id / player entity id |
| `health` / `health_max` / `health_frac` | 当前血量 / 最大血量 / 比例 | Current / max health / fraction |
| `life` | `'alive'` / `'downed'` / `'dead'` | `'alive'` / `'downed'` / `'dead'` |
| `alive` | 未死亡（倒地也算 `true`） | Not dead (downed counts as `true`) |
| `position` | 位置（见 [Position](#16-对象类型--object-types)） | Position (see [Position](#16-对象类型--object-types)) |
| `weapons` | `{primary, secondary, support}` 武器实体 id | Weapon entity ids |
| `weapon` | 手持物（见下） | Held item (below) |
| `loadout` | `primary` / `secondary` / `support` 各一项 | One entry each for primary / secondary / support |
| `grenades` / `stims` | 当前手雷数 / 针剂数 | Current grenades / stims |
| `grenades_max` / `stims_max` | 上限（仅 `player_ammo()`） | Maximums (`player_ammo()` only) |
| `backpack` | `{entity, count, max}` 背包里剩余的弹药或补给（仅 `player_ammo()`） | `{entity, count, max}` remaining ammo/supplies in the backpack (`player_ammo()` only) |

**`weapon`（手持物 / held item）**

| 字段 / Field | 中文 | English |
|---|---|---|
| `slot` | `'primary'` / `'secondary'` / `'support'` / `'held_item'`（手里的投掷物等）/ `'slot_0c'` / `'slot_1c'` / `'slot_20'` | `'primary'` / `'secondary'` / `'support'` / `'held_item'` (thrown item in hand, etc.) / `'slot_0c'` / `'slot_1c'` / `'slot_20'` |
| `category` | 游戏的手持类别编号 | Game's held category number |
| `entity` | 手持物实体 id | Held item entity id |

**弹药字段（仅 `player_ammo()`，`weapon` 和 `loadout` 的每一项）/ Ammo fields (`player_ammo()` only, on `weapon` and each `loadout` entry)**

| 字段 / Field | 中文 | English |
|---|---|---|
| `rounds` / `capacity` | 弹匣当前弹数 / 弹匣容量 | Rounds in magazine / magazine capacity |
| `mags` / `mags_max` | 备用弹匣 / 上限（背包供弹武器含背包里的量） | Spare magazines / max (backpack-fed weapons include the backpack) |
| `mags_backpack` | 背包里的部分 | Part held in the backpack |
| `chambered` | 武器有膛内一发 | Weapon keeps a round in the chamber |
| `shared_pool` | 两种弹种共用一个弹池 | Two ammo types share one pool |
| `ammo_type` | `'magazine'` / `'heat'` / `'rounds'`；其它为 `nil` | `'magazine'` / `'heat'` / `'rounds'`; others `nil` |
| `heat` | 热量武器：`{value, max, frac, overheat, warn, unlock, temperature, sinks, locked, charge, charging}` | Heat weapons: see list |
| `reload` | `{active, elapsed, speed, phase}`：是否装弹中、已装几秒、速度系数 | Reloading?, seconds elapsed, speed factor |
| `charge` | 蓄力值 | Charge value |
| `backpack_fed` | 由背包供弹 | Fed from the backpack |
| `held` | （`loadout` 项）是否是手上这把 | (`loadout` entry) currently held |

**中文**：热量武器（`ammo_type == 'heat'`）的 `rounds` 表示当前热量、`mags` 表示散热片，建议直接用 `heat`。
**English**: For heat weapons (`ammo_type == 'heat'`) `rounds` is the current heat and `mags` the heat sinks; prefer the `heat` table.

```lua
local me = D.player_ammo()
local w = me and me.weapon
if w and w.rounds then
    print(w.slot, w.rounds .. '/' .. (w.capacity or '?'), 'mags', w.mags)
end
if w and w.heat then print('heat', w.heat.value, '/', w.heat.max, w.heat.locked and 'LOCKED' or '') end
```

---

## 5. 小队 / Squad

```lua
for _, p in ipairs(D.players() or {}) do          -- D.players(true): 带武器 / with weapons
    print(p.name, p.health, p.health_max, p.life, p.is_local)
end
```

**中文**
- 每项字段：`peer, slot, is_local, name, entity, player_entity, health, health_max, health_frac, life, alive, position`。
- `D.players(true)` 还会带 `weapons`、`weapon`、`loadout`、`grenades`、`stims`，以及队友武器的弹药 `rounds, capacity, mags, mags_max, ammo_type`（热量武器另有 `heat = {value, max, locked, sinks, sinks_max}`）。
- 队友的弹药会比队友本机稍慢更新。

**English**
- Fields per entry: `peer, slot, is_local, name, entity, player_entity, health, health_max, health_frac, life, alive, position`.
- `D.players(true)` also adds `weapons`, `weapon`, `loadout`, `grenades`, `stims`, and teammates' weapon ammo `rounds, capacity, mags, mags_max, ammo_type` (heat weapons also `heat = {value, max, locked, sinks, sinks_max}`).
- Teammates' ammo updates slightly later than on their own machine.

---

## 6. 事件 / Events

```lua
local sub = D.on('entity_killed', function(e)
    if e.local_killer and e.enemy then
        print('killed', e.display_name or e.name)
    end
end, {owner = 'mods/<you>/<mod>', id = 'kills'})

-- sub:disable()  sub:enable()  sub:unsubscribe()  sub:active()  sub:describe()
```

**`opts`**

| 键 / Key | 中文 | English |
|---|---|---|
| `owner` | 你的 MOD 标识（建议用 MOD 路径） | Your mod's identifier (mod path recommended) |
| `id` | 同一 `owner` 下 `id` 相同时，重复调用只替换回调 | Same `owner` + `id` → calling again only replaces the callback |
| `priority` | 越大越先调用 | Higher runs first |

**中文**：回调连续出错 25 次会被停用（`D.subscriptions()` 可看原因）。回调里只做轻量的事。
**English**: A callback that errors 25 times in a row is disabled (see `D.subscriptions()`). Keep callbacks light.

**每个事件都有 / Every event has**：`event`（事件名 / name）, `time`（秒 / seconds）, `frame`, `mission`（任务序号 / mission number）。

| 事件 / Event | 中文 | English | 主要字段 / Main fields |
|---|---|---|---|
| `mission_started` | 任务开始 | Mission started | `mission, host, mode, game_state` |
| `mission_ended` | 任务结束 | Mission ended | `mission, duration, game_state` |
| `entity_spawned` | 实体出现 | Entity spawned | `entity, entity_id, type, semantic_id, name, display_name, enemy, faction, kind, avatar` |
| `entity_damaged` | 实体受伤 | Entity damaged | 上一行 + `damage, health, max_health, attacker, local_attacker, attacker_peer, downed, attacker_entity, attacker_type, attacker_name, zones` |
| `entity_zone_damaged` | 只打掉部位血（装甲、肢体），主血量不变 | Only a damage zone was hit (armour, limb); main health unchanged | 同 `entity_damaged` / same as `entity_damaged` |
| `entity_died` | 实体死亡 | Entity died | spawned 字段 + `killer, local_killer, killer_peer, position, max_health, killer_entity, killer_type, killer_name, killer_self, killer_from_down, downed_by_entity…` |
| `entity_killed` | 被玩家击杀（有得分者） | Killed by a player (someone scored) | 同 `entity_died` / same as `entity_died` |
| `kill_attributed` | 击杀归因（谁用什么杀的）| Kill attribution (who killed with what) | 见 §14 / see §14 |
| `player_fired` | 本地玩家开火 | Local player fired | `shots, total, sources` |
| `player_hit` | 本地玩家命中 | Local player hit | `hits, total, sources` |
| `player_damage_dealt` | 本地玩家造成伤害 | Local player dealt damage | `damage, total, sources` |
| `player_kill_credited` | 本地玩家获得击杀 | Local player credited a kill | `kills, total, sources` |
| `explosion` | 爆炸 | Explosion | `name, position, source_type, source_name, owner_type, owner_name, creditor_peer, player, local_player` |
| `bughole_destroyed` | 虫洞被摧毁 | Bug hole destroyed | `hole, name, level, position, owned` |
| `stratagem_called` | 呼叫战略配备 | Stratagem called | `stratagem, name, caller, caller_source, target, local_player, owned` |
| `stratagem_used` | 战略配备次数消耗 | Stratagem use consumed | `stratagem, name, player, peer, local_player, uses_left, caller_exact` |
| `strike_started` | 打击开始（完整打击对象） | Strike started (full strike object) | 见 §9 / see §9 |
| `strike_ended` | 打击结束 | Strike ended | `id, kind, name, stratagem, duration` |

**中文补充**
- `player_*` 事件的 `sources` 是数组 `{type, name, <计数>}`，按来源（武器、战备等）列出本次增量。
- `stratagem_called`：自己的呼叫是精确的；别人的取离信标最近的玩家（`caller_source == 'nearest'`）。
- `mode` 取值：`None, Mission, Horde, Opportunity, Tutorial, Blitz, Gloom, Infiltration`。
- `hole` 取值：`base, bile_titan, boomer, hiveguard, hunter, prowler, scavenger, scavenger_captive, shrieker, spitter, stalker, warrior, warrior_captive, warrior_ceiling, warrior_tutorial`。
- 不提供伤害元素类型（火、电、毒等）。

**English notes**
- `sources` in `player_*` events is an array of `{type, name, <count>}`, the increment per source (weapon, stratagem…).
- `stratagem_called`: your own calls are exact; others' use the player nearest to the beacon (`caller_source == 'nearest'`).
- `mode` values: `None, Mission, Horde, Opportunity, Tutorial, Blitz, Gloom, Infiltration`.
- `hole` values: `base, bile_titan, boomer, hiveguard, hunter, prowler, scavenger, scavenger_captive, shrieker, spitter, stalker, warrior, warrior_captive, warrior_ceiling, warrior_tutorial`.
- Damage element types (fire, electric, gas…) are not provided.

---

## 7. 战略配备 / Stratagems

```lua
for _, p in ipairs(D.stratagems() or {}) do
    for _, s in ipairs(p.stratagems or {}) do
        print(p.name, s.name, s.ready and 'READY' or string.format('%.0fs', s.cooldown_left or 0), s.uses)
    end
end
local cat = D.stratagem_catalog()             -- 整张表 / whole table
local one = D.stratagem_catalog('EagleAirstrike')
```

**`D.stratagems()`**：每个玩家 `{peer, slot, is_local, entity, name, stratagems}`；`stratagems` 每项：
**`D.stratagems()`**: per player `{peer, slot, is_local, entity, name, stratagems}`; each `stratagems` entry:

| 字段 / Field | 中文 | English |
|---|---|---|
| `type` / `name` / `id` | 类型号 / 内部名 / 游戏 id | Type number / internal name / game id |
| `granted` / `loadout` | 任务中获得 / 装备栏自带 | Granted in mission / from loadout |
| `unlimited` / `uses` / `uses_base` | 不限次 / 剩余次数 / 基础次数 | Unlimited / uses left / base uses |
| `shared` | 与全队共享冷却 | Shares cooldown with the team |
| `cooldown_left` / `ready` | 冷却剩余秒数 / 可用 | Cooldown seconds left / ready |
| `cooldown_base` / `call_in_base` | 基础冷却 / 基础呼叫时间（秒） | Base cooldown / base call-in (s) |
| `last_cooldown` / `last_call_in` | 上一次实际冷却 / 呼叫时间 | Last actual cooldown / call-in |

**`D.stratagem_catalog(t)`**：`t` 省略返回整张表；数字按类型号查，字符串按内部名查。每项：`type, name, id, uses, unlimited, call_in, cooldown, shared, category, selectable, code, area`。`code` 是指令序列，如 `{'up','right','down'}`；`area` 是对应的打击目录项。第一次调用返回 `nil`。
**`D.stratagem_catalog(t)`**: omit `t` for the whole table; a number looks up by type, a string by internal name. Fields: `type, name, id, uses, unlimited, call_in, cooldown, shared, category, selectable, code, area`. `code` is the input sequence, e.g. `{'up','right','down'}`; `area` lists the related strike catalogue entries. The first call returns `nil`.

---

## 8. 瞄准 / Aim

```lua
local a = D.aim()
if a and a.aiming then print('distance', a.distance, 'screen', a.screen and a.screen.x, a.screen and a.screen.y) end
```

| 字段 / Field | 中文 | English |
|---|---|---|
| `aiming` | 正在举镜瞄准 | Aiming down sights |
| `frozen` | 输入被冻结 | Input frozen |
| `weapon` | 当前武器实体 id | Current weapon entity id |
| `impact` | 武器真实落点（Position） | Weapon's actual impact point |
| `target` | 带摆动的瞄准点 | Aim point including sway |
| `distance` | 摄像机到落点的距离 | Camera-to-impact distance |
| `camera` / `forward` | 摄像机位置 / 朝向 `{x,y,z}` | Camera position / forward `{x,y,z}` |
| `camera_point` / `camera_distance` / `camera_hit` | 摄像机射线命中点 / 距离 / 是否命中 | Camera ray hit point / distance / hit? |
| `screen` | 准星屏幕坐标 `{x, y, depth}`（像素） | Reticle screen position `{x, y, depth}` (pixels) |

---

## 9. 打击范围 / Strikes

```lua
local me = D.player()
for _, s in ipairs(D.strikes() or {}) do
    if me and me.position and s:contains(me.position, 5) then
        print('DANGER', s.kind, s.name, s.time_left)
    end
end
local cat = D.strike_catalog('Orbital 380MM HE Barrage')
```

**中文**：包括玩家的轨道齐射、飞鹰、轨道激光 / 电磁炮，以及同类的环境危害和敌方轰炸。没有打击时返回空数组。
**English**: Includes player orbital barrages, eagles, orbital laser / railcannon, and hazards or enemy bombardments of the same kind. Returns an empty array when there are none.

**共有字段 / Common fields**

| 字段 / Field | 中文 | English |
|---|---|---|
| `kind` | `'barrage'` / `'eagle'` / `'orbital'` | `'barrage'` / `'eagle'` / `'orbital'` |
| `id` / `name` / `settings` | 打击 id / 名称 / 设置标识 | Strike id / name / settings id |
| `source` | `'stratagem'` / `'hazard'` / `'enemy'` / `'unknown'` | Origin |
| `stratagem` | 对应战略配备类型号 | Related stratagem type |
| `caller` / `caller_source` | 呼叫者（Player）/ 判定方式 | Caller (Player) / how it was determined |
| `owned` / `upgraded` | 本机拥有 / 带舰船升级 | Owned locally / ship-upgraded |
| `started` | 首次看到的时间（秒） | Time first seen (s) |
| `shape` | `'square'`, `'walking'`, `'strafe'`, `'pattern'`, `'point'`, `'beam'`, `'rail'` | Shape |
| `envelope` | 外包络 `{shape='circle', center, radius}` 或 `{shape='capsule', a, b, radius}` | Outer envelope |
| `blast` / `danger` | 爆炸半径 `{inner, outer, stagger}` / 危险半径 | Blast radii / danger radius |
| `:contains(pos, margin)` | 点（xy）是否在包络内，`margin` 可选（米） | Is the point (xy) inside the envelope; optional `margin` (m) |

**轨道齐射 / Barrage**：`center, origin, half, shells {per_salvo, salvos, salvo, salvos_left, left_in_salvo, fired, total, remaining, next_in, interval, salvo_interval}, next[i] = {t, x, y, salvo, shot}`（接下来的预测落点，`t` 为距今秒数 / predicted upcoming impacts, `t` seconds from now）, `in_flight[i] = {x, y, lands_in}`, `time_left`；移动弹幕另有 / walking barrages also `velocity, heading, end`。

**飞鹰 / Eagle**：`target, approach, heading, position, aim, state, progress, payload`（`'strafe'`, `'double_strafe'`, `'missile'`, `'rocket'`, `'airstrike'`, `'carpet'`）, `interval, duration, thrower`；扫射 / strafe：`from, to, width`；空袭 / airstrike：`points, pattern`。

**轨道激光 / 电磁炮 · Orbital laser / railcannon**：`position, origin, time_left, start_in, speed, retarget_radius, damage_radius, zone`，电磁炮另有 / railcannon also `eta`。

**`D.strike_catalog(key)`**：本版本全部打击设置。`key` 省略返回整张表，否则按名称或设置标识查。第一次调用返回 `nil`。每项：`settings, component, name, source, stratagems, shape, blast` 以及该类型的参数（齐射的弹数、间隔、范围；飞鹰的弹种、扫射长度；激光的时长、速度等）。
**`D.strike_catalog(key)`**: every strike setting of this game version. Omit `key` for the whole table, or look up by name or settings id. The first call returns `nil`. Fields: `settings, component, name, source, stratagems, shape, blast` plus type-specific parameters (barrage shell counts, intervals, area; eagle payload, strafe length; laser duration, speed, etc.).

---

## 10. 敌人池预测 / Enemy pool

```lua
local pool = D.enemy_pool()              -- 第一次 nil / first call nil
-- D.enemy_pool(true): 重新计算 / recompute
if pool and not pool.error then
    for _, m in ipairs(pool.missions) do
        print(m.difficulty, m.race)
        for _, e in ipairs(m.enemies or {}) do print('  ', e.display_name or e.name, e.forced and '(forced)' or '') end
    end
end
```

**中文**
- 预测当前星球上每个任务进图后会加载哪些敌人（含变种）。在飞船上即可使用。
- 不需要每帧调用：请求一次计算一次，之后缓存；`D.enemy_pool(true)` 重新计算。切换星球或进出任务时缓存会清空。
- 失败时返回 `{error = 原因}`，5 秒后再调用会重试。
- 结果 `{planet, missions, notes}`；每个任务：`op, entry, mission_id, template, seed, category, difficulty, tech, race`（`'bugs'`/`'bots'`/`'illuminate'`）`, region, tags, terrain_sensitive, enemies`。
- `enemies` 每项：`entity, name, semantic_id, display_name, forced`（因任务目标强制加载）`, variant_of`（由哪个敌人换成的变种）`, terrain`（可能受地形影响）。
- 只表示“会被加载”，不代表一定出现，也不含数量。

**English**
- Predicts which enemies (including variants) each mission on the current planet will load. Works on the ship.
- No need to call every frame: computed once per request, then cached; `D.enemy_pool(true)` recomputes. The cache clears on planet change or mission enter/leave.
- On failure returns `{error = reason}`; calling again after 5 s retries.
- Result `{planet, missions, notes}`; each mission: `op, entry, mission_id, template, seed, category, difficulty, tech, race` (`'bugs'`/`'bots'`/`'illuminate'`) `, region, tags, terrain_sensitive, enemies`.
- Each `enemies` entry: `entity, name, semantic_id, display_name, forced` (forced by an objective) `, variant_of` (variant replacing which enemy) `, terrain` (may depend on terrain).
- Means "will be loaded", not "will spawn"; no counts.

---

## 11. 增强剂与状态效果 / Boosters and status effects

```lua
local b = D.buffs()
if b then
    for _, t in ipairs(b.team or {}) do print('team booster', t.name) end
    for _, p in ipairs(b.players or {}) do
        print(p.name, p.booster and p.booster.name)
        for _, e in ipairs(p.effects or {}) do print('  ', e.label or e.type, e.stacks, e.time_left) end
    end
end
```

| 字段 / Field | 中文 | English |
|---|---|---|
| `team` | 全队生效的增强剂 `{{id, name}, ...}` | Team-wide active boosters |
| `players[i].booster` | `{id, name, stratagem}`，`name` 为内部名（如 `Vitality`、`Stamina`） | `{id, name, stratagem}`, internal name (e.g. `Vitality`, `Stamina`) |
| `players[i].effects` | 状态效果 `{type, label, slot, stacks, source, time_left, duration, elapsed, intensity}` | Status effects |
| `label` | `bleed` / `fire` / `acid` / `toxic_gas` / `electric` / `radiation` / `thornbush` / `barbwire` / `pure`，未识别为 `nil` | Known labels; `nil` if unknown |
| `source` | `'local'`：有计时；`'mask'`：只知道有效果和层数（队友通常如此） | `'local'`: timing available; `'mask'`: presence and stacks only (usual for teammates) |

---

## 12. 大厅 / Lobby

```lua
local l = D.lobby()
if l and not l.error then print('players', l.props.players, 'difficulty', l.props.difficulty) end
local s = D.lobby_search()
if s and not s.refreshing then for _, r in ipairs(s.results or {}) do print(r.planet, r.difficulty, r.marker) end end
```

**中文**
- 不在大厅时返回 `{error = 原因}`。
- 玩家账号以不透明编号 `'L1'`、`'L2'`… 表示，无法反推出账号；不提供加入串、国家、地理位置。
- `D.lobby()`：`{host_is_local, members, props, raw, mission}`。`members` 最多 4 项 `{id, is_local, is_host}`（名字请用 `D.players()` 对照）。`props`：`version, host, players, phase`（`'ship'`/`'mission'`）`, deployed, sos, time_left_pct, war, planet, onboarding, op_progress_pct, mission_type, difficulty, started, privacy`（`'public'`/`'friends'`/`'closed'`/`'friends_plus'`）`, crossplay, nonce`。
- `D.lobby_search()`：只有本地玩家开始快速加入或 SOS 搜索后才有数据；`{refreshing, results}`，搜索中 `refreshing = true`。每个结果：`owner, host_matches_owner, version, phase, deployed, onboarding, crossplay, war, planet, difficulty, privacy, nonce, sos, props, marker`。`marker` 为 `{loader, version}`，表示该房主使用了 MOD 加载器。结果里没有房间人数。可以每帧调用。

**English**
- Returns `{error = reason}` when not in a lobby.
- Player accounts appear as opaque ids `'L1'`, `'L2'`… that cannot be traced back; join strings, country and location are never provided.
- `D.lobby()`: `{host_is_local, members, props, raw, mission}`. `members` has up to 4 `{id, is_local, is_host}` (use `D.players()` for names). `props`: `version, host, players, phase` (`'ship'`/`'mission'`) `, deployed, sos, time_left_pct, war, planet, onboarding, op_progress_pct, mission_type, difficulty, started, privacy` (`'public'`/`'friends'`/`'closed'`/`'friends_plus'`) `, crossplay, nonce`.
- `D.lobby_search()`: only has data after the local player starts a quickplay or SOS search; `{refreshing, results}`, `refreshing = true` while searching. Each result: `owner, host_matches_owner, version, phase, deployed, onboarding, crossplay, war, planet, difficulty, privacy, nonce, sos, props, marker`. `marker` is `{loader, version}` when the host uses a mod loader. Results carry no player count. Safe to call every frame.

---

## 13. 背包 / Backpacks

```lua
for _, p in ipairs(D.backpacks() or {}) do
    local b = p.backpack
    if b then
        print(p.name, b.type, string.format('%.0f%%', (b.fill or 0) * 100), b.low and 'LOW' or '')
        if b.shield then print('  shield', b.shield.value, '/', b.shield.max) end
    end
end
```

**中文**：每个玩家 `{peer, slot, is_local, name, backpack}`；没背背包时 `backpack = nil`。`fill`（0..1）和 `low` 与游戏 HUD 背包条一致。标“仅主人”的字段只在 `owned = true`（自己的背包）时有值。
**English**: Per player `{peer, slot, is_local, name, backpack}`; `backpack = nil` when none is worn. `fill` (0..1) and `low` match the game HUD's backpack bar. Fields marked "owner only" are set only when `owned = true` (your own backpack).

| `type` | 中文 | English | 额外字段 / Extra fields |
|---|---|---|---|
| `'deposit'` | 补给 / 弹药背包、背包供弹武器的备弹 | Supply / ammo pack, backpack-fed ammo | `count, max` |
| `'guard_dog'` | 守卫犬 | Guard dog | `refills = {count, max}`, `drone = {entity, weapon, health, health_max, docked, action, action_elapsed}` |
| `'shield'` | 护盾背包 | Shield pack | `shield = {value, max, up, broken, recharging, enabled, recharge_rate, delay_after_hit, delay_after_break, delay_left}`（`delay_left` 仅主人 / owner only） |
| `'directional_shield'` | 定向护盾 | Directional shield | 同上 + `active`, `shield.entity` / same + `active`, `shield.entity` |
| `'jump_pack'` | 飞行背包 | Jump pack | `cooldown_left, cooldown, ready, in_use` |
| `'hover_pack'` | 悬浮背包 | Hover pack | `fuel, fuel_max, ready, in_use, thrust`（燃料仅主人 / fuel owner only） |
| `'recharge'` | 其它冷却类背包 | Other cooldown pack | 同 `jump_pack`，仅主人 / same as `jump_pack`, owner only |
| `'health'` | 带血量的背包（防弹盾一类） | Pack with health (ballistic shield type) | `health, health_max` |
| `'warp_pack'` | 传送背包 | Warp pack | `heat, heat_max, warn_at, heat_per_warp, cooling, cool_time` |
| `'explosive'` | 炸弹背包 | Explosive pack | `explosive = {armed, started, fuse, detonated, remaining}`（`remaining` 仅主人 / owner only） |
| `'other'` | 其它 | Other | — |

**通用字段 / Common fields**：`entity, owned, type, fill, low`。守卫犬 `drone.action` / guard dog `drone.action`：`'launch'`, `'dock'`, `'reload'`, `'rearm'` 或 / or `nil`。

---

## 14. 部位、标记、场上实体、击杀归因 / Zones, marks, field entities, kill attribution

### 部位 / Damage zones

```lua
local zones = D.zones(e.entity)          -- 实体 id 或事件里的实体 / entity id or event entity
for _, z in ipairs(zones or {}) do print(z.name, z.health, '/', z.max, z.destroyed and 'DESTROYED' or '') end
```

| 字段 / Field | 中文 | English |
|---|---|---|
| `index` / `name` / `hash` | 部位序号 / 名称（如 `'head'`、`'left_leg'`，未识别为 `'zone_<hash>'`）/ 标识 | Zone index / name (e.g. `'head'`, `'left_leg'`, unknown → `'zone_<hash>'`) / id |
| `health` / `max` / `destroyed` | 部位血量 / 上限 / 是否已毁 | Zone health / max / destroyed |

**中文**：同时最多跟踪 16 个实体，超出时返回 `nil, 原因`。`entity_damaged` 和 `entity_zone_damaged` 事件的 `e.zones` 列出本次掉血的部位 `{index, name, hash, before, after, max, damage, destroyed}`。客机上部分部位可能一直显示满值。
**English**: Up to 16 entities at once; beyond that returns `nil, reason`. In `entity_damaged` and `entity_zone_damaged`, `e.zones` lists the zones hit this time `{index, name, hash, before, after, max, damage, destroyed}`. As a client, some zones may always read as full.

### 标记 / Marks

```lua
for _, m in ipairs(D.marks() or {}) do print(m.name, m.enemy, m.age, m.health) end
```

**中文**：所有玩家用 Q 标记的实体，最新的在前：`entity, type, name, enemy, marked_at, age, position, health`。
**English**: Entities marked with Q by any player, newest first: `entity, type, name, enemy, marked_at, age, position, health`.

### 场上实体 / Field entities

```lua
for _, x in ipairs(D.entities() or {}) do print(x.kind, x.name, x.health_frac, x.ammo and x.ammo.rounds) end
-- 过滤 / filter:
D.entities({kinds = {'enemy_turret'}, near = me.position, radius = 80, max = 32})
```

| 字段 / Field | 中文 | English |
|---|---|---|
| `kind` | `'sentry'`, `'emplacement'`, `'vehicle'`, `'drone'`, `'enemy_turret'`, `'enemy'` | Kind |
| `entity` / `name` | 实体 id / 名称 | Entity id / name |
| `health` / `health_max` / `health_frac` / `life` | 血量信息 | Health info |
| `position` | 位置 | Position |
| `ammo` | `{ammo_type, rounds, capacity, mags, mags_max, heat}`（哨戒炮、阵地、无人机）| (sentries, emplacements, drones) |
| `weapons` | 载具武器 `{{entity, type, name, ammo}, ...}` | Vehicle weapons |

**中文**：默认返回哨戒炮、阵地、载具、无人机。`filter`：`kinds`（类型列表）、`near` + `radius`（以某点为圆心，米）、`max`（最多几项）。
**English**: By default returns sentries, emplacements, vehicles and drones. `filter`: `kinds` (list), `near` + `radius` (around a point, metres), `max` (max entries).

### 击杀归因 / Kill attribution

```lua
D.on('kill_attributed', function(k)
    if k.local_killer then print('killed', k.victim_name, 'with', k.means.kind, k.means.name, '(' .. k.means.confidence .. ')') end
end, {owner = 'mods/<you>/<mod>', id = 'attrib'})
```

| 字段 / Field | 中文 | English |
|---|---|---|
| `victim` / `victim_name` / `enemy` / `position` | 被杀者 / 名称 / 是否敌人 / 位置 | Victim / name / enemy? / position |
| `killer` / `killer_peer` / `local_killer` | 击杀玩家（Player）/ peer / 是否本地玩家 | Killing player (Player) / peer / local? |
| `killer_entity` / `killer_type` / `killer_name` | 击杀实体 | Killing entity |
| `means.kind` | `'explosion'`, `'sentry'`, `'emplacement'`, `'vehicle'`, `'drone'`, `'entity'`, `'weapon'`, `'unknown'` | How the kill was made |
| `means.type` / `means.name` | 具体来源 | Specific source |
| `means.confidence` | `'explosion'`（附近的同一玩家爆炸）、`'owner'`（击杀实体本身）、`'held'`（玩家手持武器，换枪瞬间可能不准）、`'none'` | `'explosion'` (nearby explosion by the same player), `'owner'` (the killing entity itself), `'held'` (player's held weapon; may be off right after a swap), `'none'` |

---

## 15. 状态、刷新率与诊断 / State, refresh rates, diagnostics

```lua
local state, why = D.state()      -- 'wait' | 'linking' | 'ready' | 'failed' | 'unsupported' | 'stopped'
local b = D.build()               -- {build, key, status, reason, hub}
local m = D.mission()             -- {in_mission, epoch, now}
D.set_rate('buffs', 30, 'mods/<you>/<mod>')    -- Hz, 0..240; nil 撤销 / nil to withdraw
D.set_option('getters', false)
local d = D.diagnostics()
```

**中文**
- `state`：`ready` 可用；`wait` / `linking` 正在准备；`failed` 是暂时状态，会自动恢复；`unsupported` 表示当前游戏版本不受支持（所有数据为 `nil`）。
- `D.mission()`：`in_mission`；`epoch` 每进出一次任务加一，可用来判断旧实体是否已失效；`now` 是 Hub 时钟（秒）。
- `D.set_rate(feature, hz, owner)`：可调 `stratagems`（默认 10）、`strikes`（10）、`buffs`（4）、`backpacks`（5）、`lobby`（4）、`marks`（10）、`entities`（5），单位 Hz。多个 MOD 请求时取最高值。玩家、小队、瞄准和事件每帧更新，不受影响。
- `D.set_option('getters', false)`：关闭后 `grenades_max` / `stims_max` 一直为 `nil`。
- `D.event_status()`：`{[事件名] = {status, reason, subscribers}}`，`status` 为 `idle` / `active` / `retry` / `unavailable`。
- `D.events()`：全部事件名。`D.subscriptions()`：全部订阅 `{id, event, owner, state, reason, calls, failures}`。
- `D.diagnostics()`：排查问题时附上它的内容即可。

**English**
- `state`: `ready` usable; `wait` / `linking` preparing; `failed` is temporary and recovers by itself; `unsupported` means this game version is not supported (all data `nil`).
- `D.mission()`: `in_mission`; `epoch` increases on every mission enter/leave, useful to tell if old entities are stale; `now` is the Hub clock (s).
- `D.set_rate(feature, hz, owner)`: adjustable `stratagems` (default 10), `strikes` (10), `buffs` (4), `backpacks` (5), `lobby` (4), `marks` (10), `entities` (5), in Hz. With several mods the highest request wins. Player, squad, aim and events update every frame regardless.
- `D.set_option('getters', false)`: afterwards `grenades_max` / `stims_max` stay `nil`.
- `D.event_status()`: `{[event] = {status, reason, subscribers}}`, `status` is `idle` / `active` / `retry` / `unavailable`.
- `D.events()`: all event names. `D.subscriptions()`: all subscriptions `{id, event, owner, state, reason, calls, failures}`.
- `D.diagnostics()`: include its contents when reporting a problem.

---

## 16. 对象类型 / Object types

### Position

| 字段 / 方法 · Field / method | 中文 | English |
|---|---|---|
| `x, y, z` | 坐标（米） | Coordinates (m) |
| `:distance(other)` | 到另一点的距离（任何带 x/y/z 的表） | Distance to another point (any table with x/y/z) |
| `:unpack()` | 返回 `x, y, z` | Returns `x, y, z` |
| `:copy()` | 普通表 | Plain table |
| `:vector3()` | 引擎 `Vector3`（不可用时 `nil`） | Engine `Vector3` (`nil` if unavailable) |
| `tostring(p)` | `(x, y, z)` | `(x, y, z)` |

### Entity（事件中的 `e.entity` / `e.entity` in events）

| 字段 / 方法 · Field / method | 中文 | English |
|---|---|---|
| `id` / `type` | 实体 id / 类型标识 | Entity id / type id |
| `semantic_id` | 例如 `enemy/v1/automatons/conscript_tier_3` | e.g. `enemy/v1/automatons/conscript_tier_3` |
| `name` / `display_name` | 内部名 / 显示名 | Internal / display name |
| `faction` | `helldivers` / `automatons` / `terminids` / `illuminate` / `super_earth` | Faction |
| `kind` | `enemy` / `weapon` / `stratagem` / `structure` / `throwable` | Kind |
| `enemy` / `avatar` | 是否计为击杀目标 / 是否玩家化身 | Counts as a kill target / is a player avatar |
| `:is_valid()` | 实体仍存在于本任务 | Still exists in this mission |
| `:is_enemy()` / `:is_player_avatar()` | 同上 | Same as above |
| `:max_health()` / `:position()` | 最大血量 / 事件时的位置 | Max health / position at event time |
| `:is(x, ...)` | `semantic_id` 是否匹配（可传集合 `{[sid]=true}`） | Matches `semantic_id` (accepts a set `{[sid]=true}`) |
| `:describe()` | 普通表 | Plain table |

### Player（`killer`, `attacker`, `player`, `caller`）

字段 / fields：`peer, slot, is_local`；方法 / methods：`:is_local_player()`, `:describe()`。

### Strike

见 §9；方法 / methods：`:contains(pos, margin)`, `:describe()`。

---

## 17. 完整示例 / Full example

**中文**：显示自己的血量、弹药和瞄准距离，统计本局击杀，自己呼叫战略配备时打印名字。
**English**: Shows your health, ammo and aim distance, counts your kills this mission, and prints your stratagem calls.

```lua
local OWNER = 'mods/example/hub_demo'
local kills, subscribed = 0, false
local subs = {}

local function hub()
    local D = rawget(_G, 'HD2Data')
    if D and D.ready() then return D end
    return nil
end

local function subscribe(D)
    -- 同 owner + id 重复调用只替换回调 / same owner + id only replaces the callback
    subs.kills = D.on('entity_killed', function(e)
        if e.local_killer and e.enemy then kills = kills + 1 end
    end, {owner = OWNER, id = 'kills'})
    subs.reset = D.on('mission_started', function() kills = 0 end, {owner = OWNER, id = 'reset'})
    subs.calls = D.on('stratagem_called', function(e)
        if e.local_player then print('[hub_demo] call: ' .. tostring(e.name)) end
    end, {owner = OWNER, id = 'calls'})
    subscribed = true
end

local function hud_text(D)
    local me = D.player_ammo()                -- 每帧调用 / call every frame
    if not me or not me.health then return nil end
    local text = string.format('HP %d/%d (%s)  kills %d', me.health, me.health_max, me.life, kills)
    local w = me.weapon
    if w and w.rounds then text = text .. string.format('  ammo %d/%d  mags %s', w.rounds, w.capacity or 0, tostring(w.mags)) end
    local aim = D.aim()
    if aim and aim.aiming and aim.distance then text = text .. string.format('  %.1f m', aim.distance) end
    return text
end

local previous_update = update
update = function(dt, ...)
    local D = hub()
    if D then
        if not subscribed then subscribe(D) end
        local text = hud_text(D)
        -- 在这里把 text 画到界面上 / draw text on screen here
    else
        subscribed = false                    -- Hub 重启后重新订阅 / resubscribe after a restart
    end
    if previous_update then return previous_update(dt, ...) end
end

local previous_shutdown = shutdown
shutdown = function(...)
    for _, sub in pairs(subs) do sub:unsubscribe() end
    subs = {}
    if previous_shutdown then return previous_shutdown(...) end
end
```

**要点 / Key points**

| 中文 | English |
|---|---|
| 所有字段先判空再用；第一次调用的那一帧多为 `nil`。 | Check every field for `nil`; the first call's frame is usually `nil`. |
| 需要持续更新的数据就每帧调用；不用时停止调用即可。 | Call every frame for data you want kept fresh; just stop calling when you don't. |
| 只需要血量和位置时用 `D.player()`，需要弹药时用 `D.player_ammo()`。 | Use `D.player()` for health and position; `D.player_ammo()` when you need ammo. |
| 回调保持轻量，连续出错 25 次会被停用。 | Keep callbacks light; 25 consecutive errors disable them. |
| `D.ready()` 为 `false` 时什么都不要读，下一帧再试。 | When `D.ready()` is `false`, read nothing and try again next frame. |
