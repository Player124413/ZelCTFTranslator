# ZelCTFTranslator

Конвертер **Clickteam Fusion** (EXE / CCN / MFA) → **GameMaker Studio 2 / 2022+**.

Есть две части:

1. **GUI** (`gui/`) — автономное веб-приложение. Пишет валидный `.yyp`, который открывается в GameMaker без битых ресурсов.
2. **Плагин CTFAK 2.2** (C#) — прежний путь через `IFusionTool` (GDevelop / GM8 / GMS2).

> Старый плагин когда-то помечали deprecated в пользу [Nebula](https://github.com/AITYunivers/NebulaFD/tree/master/Nebula.Plugins/ZelTranslator). Этот форк развивает **GUI + более полный GMS2-рантайм**.

## GUI (рекомендуется)

```bash
cd gui
pip install -r requirements.txt
python app.py
```

Откройте http://127.0.0.1:8765

- Перетащите `.exe` / `.ccn` / `.mfa`
- Скачайте ZIP с проектом GameMaker
- File → Open → `Имя.yyp` → F5

В проекте:

| Ресурс | Назначение |
|---|---|
| `scr_fusion` | API как у Fusion: score, lives, flags, next frame, звук |
| `obj_fusion_runtime` | таймер, 8-dir / ball / platform, смена комнат |
| `obj_fusion_events` | события кадра |
| `obj_fusion_active` / `backdrop` / `counter` | типы объектов Fusion |
| спрайты / звуки | извлечены из бинарника |

**F1** — HUD, **Escape** — выход.

## Честно про «как в оригинале»

Полный 1:1 всех игр Clickteam (сотни условий, расширения, physics, fastloops, MFA-only данные) **невозможен** без исходника и полного декомпилятора. GUI всегда отдаёт **проект без ошибок IDE** и рабочий рантайм; сложные event-листы дописываются в `obj_fusion_events`. Плагин CTFAK ближе к объектам/фреймам, если рядом есть `CTFAK.Core`.

## Плагин CTFAK

`ZelCTFTranslator.csproj` ссылается на `../CTFAK2.0/Core/CTFAK.Core/CTFAK.Core.csproj`.
Соберите вместе с CTFAK 2.2 и выберите инструмент **Game Maker Studio 2 Translator**.
