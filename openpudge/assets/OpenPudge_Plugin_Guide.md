# OpenPudge — гайд по плагинам (для ИИ)

Ты — ИИ-разработчик плагинов для **OpenPudge** (мод-хаб для Pudge Wars 3.2, Unreal Engine 5.3, Android, arm64).
Пользователь даёт тебе этот файл и описывает идею плагина. Твоя задача — выдать **один готовый файл плагина `.opdp`** (это обычный JSON в UTF-8).

## 1. Что такое плагин

OpenPudge не пересобирает игру каждый раз. Хаб перед запуском копирует игровой OBB (`assets/main.obb.png`, ~142 МБ) во внутреннюю память и **патчит байты по абсолютным смещениям** в этом файле. Плагин — это список патчей: `{ "offset": <число>, "hex": "<байты>" }`.

Ограничения:
- Смещения (`offset`) — абсолютные байтовые смещения в **файле `main.obb.png` OpenPudge** (не в APK и не в .ucas). Таблица ниже уже пересчитана для OpenPudge.
- Патч заменяет байты «как есть», длина не меняется. Нельзя вставлять/удалять байты.
- `hex` — шестнадцатеричная строка без `0x` и пробелов, например `0000000000000840` (это `double` 3.0 в little-endian).
- Если несколько плагинов включены, их патчи применяются по порядку: встроенный hard_mode, затем пользовательские (по имени файла). Старайся не патчить те же байты, что и hard_mode, либо предупреждай пользователя.
- Игра не должна падать: патчь только известные поля из таблицы ниже или данные, которые пользователь попросил явно.

## 2. Формат файла `.opdp`

```json
{
  "format": "openpudge-plugin",
  "format_version": 1,
  "id": "my_plugin",
  "name": "Мой плагин",
  "version": "1.0",
  "author": "AI + user",
  "description": "Короткое описание на русском (1–3 предложения).",
  "patches": [
    { "name": "BaseBot_PW.HookStartSpeed", "offset": 54832378, "hex": "0000000000009740" }
  ]
}
```

Требования: `format` строго `"openpudge-plugin"`, `format_version` = `1`, `id` — только латиница/цифры/`_`/`-` (он же станет именем файла `id.opdp`), `patches` — непустой массив. Сохрани ответ как файл с расширением `.opdp` (например `my_plugin.opdp`). Пользователь импортирует его в хаб кнопкой «Импорт плагина».

## 3. Как кодировать значения (little-endian)

| Тип UE | Размер | Python-код | Пример |
|---|---|---|---|
| DoubleProperty (Blueprint float) | 8 байт | `struct.pack("<d", value).hex()` | `1.5` → `000000000000f83f` |
| FloatProperty | 4 байта | `struct.pack("<f", value).hex()` | `1.5` → `0000c03f` |
| IntProperty | 4 байта | `struct.pack("<i", value).hex()` | `5` → `05000000` |
| BoolProperty / ByteProperty | 1 байт | `"01"` / `"00"` | вкл → `01`, выкл → `00` |

Другие типы (StructProperty, ObjectProperty и т.п.) в этой таблице не предназначены для прямого редактирования без анализа формата.

## 4. Таблица известных полей (смещения OpenPudge)

Все смещения ниже — абсолютные в `main.obb.png`. Значения по умолчанию — vanilla Pudge Wars 3.2.

| Класс / пакет | Поле | Тип | OBB offset | Vanilla |
|---|---|---|---|---|
| BaseBot_PW | Movement | BoolProperty | 55292653 (0x34bb2ed) | 1 |
| BaseBot_PW | StartHook_Delay | DoubleProperty | 55292654 (0x34bb2ee) | 0.29 |
| BaseBot_PW | HookStartSpeed | DoubleProperty | 55292665 (0x34bb2f9) | 1500.0 |
| BaseBot_PW | HookReturnSpeed | DoubleProperty | 55292676 (0x34bb304) | 150.0 |
| BaseBot_PW | StartHook_DelayAnimations | DoubleProperty | 55292684 (0x34bb30c) | 0.29 |
| BaseBot_PW | HookReturnAttachSpeed | DoubleProperty | 55292692 (0x34bb314) | 45.0 |
| BaseBot_PW | Hook_Min | DoubleProperty | 55292700 (0x34bb31c) | 3.0 |
| BaseBot_PW | Hook_Max | DoubleProperty | 55292708 (0x34bb324) | 10.0 |
| BaseBot_PW | ScaleBot | DoubleProperty | 55292719 (0x34bb32f) | 700.0 |
| BaseBot_PW | StopHook | BoolProperty | 55292727 (0x34bb337) | 1 |
| Player_PW | Movement | BoolProperty | 54994711 (0x3472717) | 1 |
| Player_PW | StartHook_DelayAnimations | DoubleProperty | 54994712 (0x3472718) | 0.29 |
| Player_PW | DistanceHook | DoubleProperty | 54994720 (0x3472720) | 1300.0 |
| Player_PW | HookStartSpeed | DoubleProperty | 54994731 (0x347272b) | 1500.0 |
| Player_PW | HookReturnAttachSpeed | DoubleProperty | 54994742 (0x3472736) | 45.0 |
| Player_PW | HookReturnSpeed | DoubleProperty | 54994750 (0x347273e) | 150.0 |
| Player_PW | NePopalSaund | BoolProperty | 54994758 (0x3472746) | 1 |
| Player_PW | Is_Puck | BoolProperty | 54994762 (0x347274a) | 1 |
| Player_PW | Pudge_i_TOY_ChainVisibility | DoubleProperty | 54994763 (0x347274b) | 0.01 |
| SaveGame_PW | Rang_LVL | IntProperty | 54684270 (0x3426a6e) | 256 |
| SaveGame_PW | SaveGarderomSlotHook | IntProperty | 54684298 (0x3426a8a) | 1094137401 |
| SaveGame_PW | SaveGarderomSlotHero | IntProperty | 54684302 (0x3426a8e) | 910571073 |
| Player_Pudge_MP | Movement | BoolProperty | 52003920 (0x3198450) | 1 |
| Player_Pudge_MP | AnimDelay | DoubleProperty | 52003921 (0x3198451) | 0.29 |
| Player_Pudge_MP | SpeedHookStart | DoubleProperty | 52003929 (0x3198459) | 1000.0 |
| Player_Pudge_MP | SpeedHookEnd | DoubleProperty | 52003940 (0x3198464) | 3000.0 |
| Player_Pudge_MP | SpeedHookPudge | DoubleProperty | 52003954 (0x3198472) | 1200.0 |
| Player_Pudge_MP | ISPuck | BoolProperty | 52003962 (0x319847a) | 1 |
| Player_Pudge_MP | Hook_KD | BoolProperty | 52003983 (0x319848f) | 1 |
| Player_Pudge_MP | NewVar_0 | BoolProperty | 52003984 (0x3198490) | 88 |

### Что делают поля

- **BaseBot_PW.HookStartSpeed** (double, 1500) — скорость полёта крюка бота. Больше → сложнее увернуться.
- **BaseBot_PW.HookReturnSpeed** (double, 150) — скорость возврата крюка бота.
- **BaseBot_PW.HookReturnAttachSpeed** (double, 45) — скорость возврата крюка, когда он зацепил игрока.
- **BaseBot_PW.StartHook_Delay** (double, 0.29) и **StartHook_DelayAnimations** (double, 0.29) — задержки перед выстрелом/анимацией. Меньше → бот стреляет быстрее.
- **BaseBot_PW.Hook_Min / Hook_Max** (double, 3 / 10) — случайная пауза между выстрелами бота (секунды). Меньше → агрессивнее.
- **BaseBot_PW.ScaleBot** (double, 700) — стартовый радиус, на котором бот «сдувается» после попадания (в коде заменяется на 250).
- **One Life (встроенный hard_mode)**: встроенный плагин `hard_mode` дополнительно заменяет вызовы `GameMode.ReSpawn(true)` в `Player_PW.ExecuteUbergraph_Player_PW` (смещения 0x346c9bd и 0x346cad2) на `OpenLevel(self, "Game_Map", true, "")` — при поимке игрока уровень загружается заново. Отдельного поля для этого нет: это байтовый патч байткода (41 байт → 19 байт + 22 NOP).
- **Player_PW.DistanceHook**, **HookStartSpeed**, **HookReturnSpeed**, **HookReturnAttachSpeed** — параметры крюка игрока (одиночная игра). Меняй осторожно: это влияет на игрока.
- **Player_PW_Child** — наследник Player_PW (скелет/анимации), его CDO содержит только дельты.
- **Player_Pudge_MP.AnimDelay / SpeedHookStart / SpeedHookEnd / SpeedHookPudge** — параметры крюка в мультиплеере.
- **GM_PW** — игровой режим (точки спавна, сохранения). **SaveGame_PW** — сохранение.

## 5. Примеры идей плагинов

- **Easy Mode**: `Hook_Min` = 5.0, `Hook_Max` = 14.0, `HookStartSpeed` = 1000, `StartHook_DelayAnimations` = 0.45.
- **Insane Mode**: `Hook_Min` = 0.5, `Hook_Max` = 1.5, `HookStartSpeed` = 3000, `HookReturnSpeed` = 300.
- **Super Hook (single player)**: `Player_PW.DistanceHook` = 2000, `Player_PW.HookStartSpeed` = 2500 (помни: `Player_PW.HookStartSpeed` и `BaseBot_PW.HookStartSpeed` — разные смещения!).
- **Турбо-возврат**: `BaseBot_PW.HookReturnSpeed` = 400.

## 6. Как проверить и отдать результат

1. Убедись, что JSON валиден (без комментариев, без висячих запятых).
2. Все `offset` — целые числа из таблицы; `hex` — корректной длины (16 hex-символов для double, 8 для float/int, 2 для bool).
3. Выведи файл целиком в одном блоке кода или сохрани как `<id>.opdp`.
4. Пользователь копирует `.opdp` на телефон → OpenPudge → «Импорт плагина (.opdp)» → включает плагин → «ИГРАТЬ».

## 7. Если нужного поля нет в таблице

Если пользователь просит изменить что-то, чего нет в таблице, честно скажи об этом. Продвинутый путь для разработчика: распаковать `main.obb.png` (внутри `PudgeWars/Content/Paks/PudgeWars-Android_ETC2.ucas` без сжатия), найти нужный Blueprint-ассет через `retoc to-legacy`, вычислить смещение поля в `.ucas` и прибавить смещение начала `.ucas` внутри OBB (в OpenPudge 1.0 это `11116180`). Поле `offset` в плагине = `11116180 + смещение_в_ucas` для файла `PudgeWars-Android_ETC2.ucas`.

