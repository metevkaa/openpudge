#!/usr/bin/env python3
"""Generates built-in plugin(s) and the AI plugin guide from work/offsets.json."""
import json, os, struct, sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
off=json.load(open(os.path.join(ROOT,'work','offsets.json')))
OUT=os.path.join(ROOT,'openpudge','assets')
os.makedirs(os.path.join(OUT,'plugins'),exist_ok=True)

def patch(plugin, prop, newval):
    pr=off[plugin]['props'][prop]
    t=pr['type']
    if t=='DoubleProperty': b=struct.pack('<d', float(newval))
    elif t=='FloatProperty': b=struct.pack('<f', float(newval))
    elif t in ('IntProperty',): b=struct.pack('<i', int(newval))
    elif t in ('BoolProperty','ByteProperty'): b=bytes([int(newval)&0xff])
    else: raise Exception('unsupported type '+t)
    return {'name': f'{plugin}.{prop}', 'offset': pr['obb_offset'], 'hex': b.hex()}

one_life=json.load(open(os.path.join(ROOT,'work','one_life.json')))
hard = {
    'format':'openpudge-plugin','format_version':1,
    'id':'hard_mode','name':'Hard Mode: One Life','version':'1.1','author':'OpenPudge',
    'description':'Хард-мод с одной жизнью: боты стреляют чаще (1.2–4 с вместо 3–10 с), крюк летит быстрее (2200 вместо 1500), быстрее возвращается и анимируется. Если бот поймал игрока — уровень Game_Map загружается заново (одна жизнь).',
    'patches':[
        patch('BaseBot_PW','StartHook_Delay',0.15),
        patch('BaseBot_PW','StartHook_DelayAnimations',0.15),
        patch('BaseBot_PW','HookStartSpeed',2200.0),
        patch('BaseBot_PW','HookReturnSpeed',210.0),
        patch('BaseBot_PW','HookReturnAttachSpeed',65.0),
        patch('BaseBot_PW','Hook_Min',1.2),
        patch('BaseBot_PW','Hook_Max',4.0),
    ]+one_life
}
open(os.path.join(OUT,'plugins','hard_mode.opdp'),'w').write(json.dumps(hard,ensure_ascii=False,indent=2))

# also copy an offsets manifest for developers
open(os.path.join(OUT,'openpudge_offsets.json'),'w').write(json.dumps(off,ensure_ascii=False,indent=1))

# ---------- guide ----------
def fmt_default(v):
    if isinstance(v,float): return repr(v)
    return str(v)
lines=[]
lines.append('# OpenPudge — гайд по плагинам (для ИИ)')
lines.append('')
lines.append('Ты — ИИ-разработчик плагинов для **OpenPudge** (мод-хаб для Pudge Wars 3.2, Unreal Engine 5.3, Android, arm64).')
lines.append('Пользователь даёт тебе этот файл и описывает идею плагина. Твоя задача — выдать **один готовый файл плагина `.opdp`** (это обычный JSON в UTF-8).')
lines.append('')
lines.append('## 1. Что такое плагин')
lines.append('')
lines.append('OpenPudge не пересобирает игру каждый раз. Хаб перед запуском копирует игровой OBB (`assets/main.obb.png`, ~142 МБ) во внутреннюю память и **патчит байты по абсолютным смещениям** в этом файле. Плагин — это список патчей: `{ "offset": <число>, "hex": "<байты>" }`.')
lines.append('')
lines.append('Ограничения:')
lines.append('- Смещения (`offset`) — абсолютные байтовые смещения в **файле `main.obb.png` OpenPudge** (не в APK и не в .ucas). Таблица ниже уже пересчитана для OpenPudge.')
lines.append('- Патч заменяет байты «как есть», длина не меняется. Нельзя вставлять/удалять байты.')
lines.append('- `hex` — шестнадцатеричная строка без `0x` и пробелов, например `0000000000000840` (это `double` 3.0 в little-endian).')
lines.append('- Если несколько плагинов включены, их патчи применяются по порядку: встроенный hard_mode, затем пользовательские (по имени файла). Старайся не патчить те же байты, что и hard_mode, либо предупреждай пользователя.')
lines.append('- Игра не должна падать: патчь только известные поля из таблицы ниже или данные, которые пользователь попросил явно.')
lines.append('')
lines.append('## 2. Формат файла `.opdp`')
lines.append('')
lines.append('```json')
lines.append('{')
lines.append('  "format": "openpudge-plugin",')
lines.append('  "format_version": 1,')
lines.append('  "id": "my_plugin",')
lines.append('  "name": "Мой плагин",')
lines.append('  "version": "1.0",')
lines.append('  "author": "AI + user",')
lines.append('  "description": "Короткое описание на русском (1–3 предложения).",')
lines.append('  "patches": [')
lines.append('    { "name": "BaseBot_PW.HookStartSpeed", "offset": 54832378, "hex": "0000000000009740" }')
lines.append('  ]')
lines.append('}')
lines.append('```')
lines.append('')
lines.append('Требования: `format` строго `"openpudge-plugin"`, `format_version` = `1`, `id` — только латиница/цифры/`_`/`-` (он же станет именем файла `id.opdp`), `patches` — непустой массив. Сохрани ответ как файл с расширением `.opdp` (например `my_plugin.opdp`). Пользователь импортирует его в хаб кнопкой «Импорт плагина».')
lines.append('')
lines.append('## 3. Как кодировать значения (little-endian)')
lines.append('')
lines.append('| Тип UE | Размер | Python-код | Пример |')
lines.append('|---|---|---|---|')
lines.append('| DoubleProperty (Blueprint float) | 8 байт | `struct.pack("<d", value).hex()` | `1.5` → `000000000000f83f` |')
lines.append('| FloatProperty | 4 байта | `struct.pack("<f", value).hex()` | `1.5` → `0000c03f` |')
lines.append('| IntProperty | 4 байта | `struct.pack("<i", value).hex()` | `5` → `05000000` |')
lines.append('| BoolProperty / ByteProperty | 1 байт | `"01"` / `"00"` | вкл → `01`, выкл → `00` |')
lines.append('')
lines.append('Другие типы (StructProperty, ObjectProperty и т.п.) в этой таблице не предназначены для прямого редактирования без анализа формата.')
lines.append('')
lines.append('## 4. Таблица известных полей (смещения OpenPudge)')
lines.append('')
lines.append('Все смещения ниже — абсолютные в `main.obb.png`. Значения по умолчанию — vanilla Pudge Wars 3.2.')
lines.append('')
lines.append('| Класс / пакет | Поле | Тип | OBB offset | Vanilla |')
lines.append('|---|---|---|---|---|')
for cls,info in off.items():
    for nm,pr in info['props'].items():
        if nm in ('UberGraphFrame','TimerVar_HookStart','TimerVar_ReturnHook','TimerScale','TimerHookStart','Timer_HookReturn','TimerHookPudge','Set Color Text'):
            continue
        if pr['type'] not in ('DoubleProperty','FloatProperty','IntProperty','BoolProperty','ByteProperty'):
            continue
        lines.append(f"| {cls} | {nm} | {pr['type']} | {pr['obb_offset']} ({hex(pr['obb_offset'])}) | {fmt_default(pr['default'])} |")
lines.append('')
lines.append('### Что делают поля')
lines.append('')
lines.append('- **BaseBot_PW.HookStartSpeed** (double, 1500) — скорость полёта крюка бота. Больше → сложнее увернуться.')
lines.append('- **BaseBot_PW.HookReturnSpeed** (double, 150) — скорость возврата крюка бота.')
lines.append('- **BaseBot_PW.HookReturnAttachSpeed** (double, 45) — скорость возврата крюка, когда он зацепил игрока.')
lines.append('- **BaseBot_PW.StartHook_Delay** (double, 0.29) и **StartHook_DelayAnimations** (double, 0.29) — задержки перед выстрелом/анимацией. Меньше → бот стреляет быстрее.')
lines.append('- **BaseBot_PW.Hook_Min / Hook_Max** (double, 3 / 10) — случайная пауза между выстрелами бота (секунды). Меньше → агрессивнее.')
lines.append('- **BaseBot_PW.ScaleBot** (double, 700) — стартовый радиус, на котором бот «сдувается» после попадания (в коде заменяется на 250).')
lines.append('- **One Life (встроенный hard_mode)**: встроенный плагин `hard_mode` дополнительно заменяет вызовы `GameMode.ReSpawn(true)` в `Player_PW.ExecuteUbergraph_Player_PW` (смещения 0x346c9bd и 0x346cad2) на `OpenLevel(self, \"Game_Map\", true, \"\")` — при поимке игрока уровень загружается заново. Отдельного поля для этого нет: это байтовый патч байткода (41 байт → 19 байт + 22 NOP).')
lines.append('- **Player_PW.DistanceHook**, **HookStartSpeed**, **HookReturnSpeed**, **HookReturnAttachSpeed** — параметры крюка игрока (одиночная игра). Меняй осторожно: это влияет на игрока.')
lines.append('- **Player_PW_Child** — наследник Player_PW (скелет/анимации), его CDO содержит только дельты.')
lines.append('- **Player_Pudge_MP.AnimDelay / SpeedHookStart / SpeedHookEnd / SpeedHookPudge** — параметры крюка в мультиплеере.')
lines.append('- **GM_PW** — игровой режим (точки спавна, сохранения). **SaveGame_PW** — сохранение.')
lines.append('')
lines.append('## 5. Примеры идей плагинов')
lines.append('')
lines.append('- **Easy Mode**: `Hook_Min` = 5.0, `Hook_Max` = 14.0, `HookStartSpeed` = 1000, `StartHook_DelayAnimations` = 0.45.')
lines.append('- **Insane Mode**: `Hook_Min` = 0.5, `Hook_Max` = 1.5, `HookStartSpeed` = 3000, `HookReturnSpeed` = 300.')
lines.append('- **Super Hook (single player)**: `Player_PW.DistanceHook` = 2000, `Player_PW.HookStartSpeed` = 2500 (помни: `Player_PW.HookStartSpeed` и `BaseBot_PW.HookStartSpeed` — разные смещения!).')
lines.append('- **Турбо-возврат**: `BaseBot_PW.HookReturnSpeed` = 400.')
lines.append('')
lines.append('## 6. Как проверить и отдать результат')
lines.append('')
lines.append('1. Убедись, что JSON валиден (без комментариев, без висячих запятых).')
lines.append('2. Все `offset` — целые числа из таблицы; `hex` — корректной длины (16 hex-символов для double, 8 для float/int, 2 для bool).')
lines.append('3. Выведи файл целиком в одном блоке кода или сохрани как `<id>.opdp`.')
lines.append('4. Пользователь копирует `.opdp` на телефон → OpenPudge → «Импорт плагина (.opdp)» → включает плагин → «ИГРАТЬ».')
lines.append('')
lines.append('## 7. Если нужного поля нет в таблице')
lines.append('')
lines.append('Если пользователь просит изменить что-то, чего нет в таблице, честно скажи об этом. Продвинутый путь для разработчика: распаковать `main.obb.png` (внутри `PudgeWars/Content/Paks/PudgeWars-Android_ETC2.ucas` без сжатия), найти нужный Blueprint-ассет через `retoc to-legacy`, вычислить смещение поля в `.ucas` и прибавить смещение начала `.ucas` внутри OBB (в OpenPudge 1.0 это `11116180`). Поле `offset` в плагине = `11116180 + смещение_в_ucas` для файла `PudgeWars-Android_ETC2.ucas`.')
lines.append('')
open(os.path.join(OUT,'OpenPudge_Plugin_Guide.md'),'w').write('\n'.join(lines)+'\n')
print('written plugins + guide; hard patches:')
for p in hard['patches']: print(' ',p)
