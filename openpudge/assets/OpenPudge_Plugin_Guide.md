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
| BaseBot_PW | Movement | BoolProperty | 54832366 (0x344acee) | 1 |
| BaseBot_PW | StartHook_Delay | DoubleProperty | 54832367 (0x344acef) | 0.29 |
| BaseBot_PW | HookStartSpeed | DoubleProperty | 54832378 (0x344acfa) | 1500.0 |
| BaseBot_PW | HookReturnSpeed | DoubleProperty | 54832389 (0x344ad05) | 150.0 |
| BaseBot_PW | StartHook_DelayAnimations | DoubleProperty | 54832397 (0x344ad0d) | 0.29 |
| BaseBot_PW | HookReturnAttachSpeed | DoubleProperty | 54832405 (0x344ad15) | 45.0 |
| BaseBot_PW | Hook_Min | DoubleProperty | 54832413 (0x344ad1d) | 3.0 |
| BaseBot_PW | Hook_Max | DoubleProperty | 54832421 (0x344ad25) | 10.0 |
| BaseBot_PW | ScaleBot | DoubleProperty | 54832432 (0x344ad30) | 700.0 |
| BaseBot_PW | StopHook | BoolProperty | 54832440 (0x344ad38) | 1 |
| Player_PW | Movement | BoolProperty | 53537541 (0x330eb05) | 1 |
| Player_PW | StartHook_DelayAnimations | DoubleProperty | 53537542 (0x330eb06) | 0.29 |
| Player_PW | DistanceHook | DoubleProperty | 53537550 (0x330eb0e) | 1300.0 |
| Player_PW | HookStartSpeed | DoubleProperty | 53537561 (0x330eb19) | 1500.0 |
| Player_PW | HookReturnAttachSpeed | DoubleProperty | 53537572 (0x330eb24) | 45.0 |
| Player_PW | HookReturnSpeed | DoubleProperty | 53537580 (0x330eb2c) | 150.0 |
| Player_PW | NePopalSaund | BoolProperty | 53537588 (0x330eb34) | 1 |
| Player_PW | Is_Puck | BoolProperty | 53537592 (0x330eb38) | 1 |
| Player_PW | Pudge_i_TOY_ChainVisibility | DoubleProperty | 53537593 (0x330eb39) | 0.01 |
| SaveGame_PW | Rang_LVL | IntProperty | 53239393 (0x32c5e61) | 256 |
| SaveGame_PW | SaveGarderomSlotHook | IntProperty | 53239421 (0x32c5e7d) | 1094137401 |
| SaveGame_PW | SaveGarderomSlotHero | IntProperty | 53239425 (0x32c5e81) | 910571073 |
| Player_Pudge_MP | Movement | BoolProperty | 51642347 (0x313ffeb) | 1 |
| Player_Pudge_MP | AnimDelay | DoubleProperty | 51642348 (0x313ffec) | 0.29 |
| Player_Pudge_MP | SpeedHookStart | DoubleProperty | 51642356 (0x313fff4) | 1000.0 |
| Player_Pudge_MP | SpeedHookEnd | DoubleProperty | 51642367 (0x313ffff) | 3000.0 |
| Player_Pudge_MP | SpeedHookPudge | DoubleProperty | 51642381 (0x314000d) | 1200.0 |
| Player_Pudge_MP | ISPuck | BoolProperty | 51642389 (0x3140015) | 1 |
| Player_Pudge_MP | Hook_KD | BoolProperty | 51642410 (0x314002a) | 1 |
| Player_Pudge_MP | NewVar_0 | BoolProperty | 51642411 (0x314002b) | 88 |

### Что делают поля

- **BaseBot_PW.HookStartSpeed** (double, 1500) — скорость полёта крюка бота. Больше → сложнее увернуться.
- **BaseBot_PW.HookReturnSpeed** (double, 150) — скорость возврата крюка бота.
- **BaseBot_PW.HookReturnAttachSpeed** (double, 45) — скорость возврата крюка, когда он зацепил игрока.
- **BaseBot_PW.StartHook_Delay** (double, 0.29) и **StartHook_DelayAnimations** (double, 0.29) — задержки перед выстрелом/анимацией. Меньше → бот стреляет быстрее.
- **BaseBot_PW.Hook_Min / Hook_Max** (double, 3 / 10) — случайная пауза между выстрелами бота (секунды). Меньше → агрессивнее.
- **BaseBot_PW.ScaleBot** (double, 700) — стартовый радиус, на котором бот «сдувается» после попадания (в коде заменяется на 250).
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

