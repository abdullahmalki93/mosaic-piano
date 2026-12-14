# Mosaic Piano

[![checks](https://github.com/abdullahmalki93/mosaic-piano/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullahmalki93/mosaic-piano/actions/workflows/ci.yml)

**بيانو تفاعلي ملء الشاشة، مبني من مربّعات صغيرة.**

كل مربّع نغمة. اضغطه — يمين أو يسار — فيصدر صوتاً ويضيء. المربّعات متجاورة على شبكة خُماسية النغمة، فأي مجموعة صغيرة تضغطها تصنع كورد متناغم بلا أن تفهم نظرية موسيقى.

![Mosaic Piano](screenshots/01_intro.png)

---

## التشغيل

```bash
py -3 -m pip install -r requirements.txt
py -3 src/main.py
```

المتطلبات: Python 3.10+ · pygame 2.6 · arabic-reshaper · python-bidi

| المفتاح | الوظيفة |
|---|---|
| زر الفأرة الأيسر / الأيمن | عزف النغمة (اليمين أعلى صوتاً) |
| السحب أثناء الضغط | جليساندو على المربّعات |
| `H` أو `F1` | شاشة المساعدة (تُظهر أسماء النغمات) |
| `M` | كتم الصوت |
| `F11` أو `F` | ملء الشاشة / نافذة |
| `Esc` | خروج |

بعد آخر ضغطة، يبدأ وضع الأغاني بعد ثانيتين: يعزف مقطعاً من عشر أغانٍ معروفة، نغمة نغمة، ومربّعات الشبكة تنير بالتزامن مع النغمة. أي ضغطة تُرجعك للعزف الحر فوراً.

---

## كيف يعمل

**شبكة النغمات.** 25 مقاماً: خمس درجات خُماسية (C، D، E، G، A) على خمس أوكتافات (2 إلى 6). الجار الأفقي أو العمودي يختلف بدرجة واحدة، والجار القطري بدرجتين. هذا يجعل الكورد العشوائي متناغماً رياضياً، لا بالحظ.

**الألوان تتبع الطبقة الصوتية.** كل درجة لها لون ثابت (C فيروزي، D سماوي، E بنفسجي، G وردي، A كهرماني)، والسطوع يتغيّر بحسب الأوكتاف. العين تقرأ الموسيقى قبل الأذن.

**العزف.** `pygame.mixer` مع 96 قناة، اختيار قناة حرة لكل نغمة، وتوزيع ستيريو بحسب موقع المربّع أفقياً. التخفيت يقلّ عندما تتراكم النغمات في نصف ثانية (`duck = 1/√(1+0.6·(density−2))`) حتى لا يتحول الكورد إلى ضجيج.

**الأغاني.** عشر مقاطع، 21 نغمة لكل مقطع، موزّعة على ثلاث عبارات. تُعزف بفاصل زمني محسوب، وكل نغمة تحتاج درجة موجودة على الشبكة أو في `EXTRA_NOTES` (ست نغمات إضافية مشتقة بتحويل نصف درجة).

**العربية.** النصوص تُشكَّل بـ `arabic-reshaper` ثم تُعاد ترتيبها بـ `python-bidi`، فيظهر الخط العربي متصلاً وباتجاه صحيح داخل pygame الذي لا يدعم العربية أصلاً.

**الأداء.** كل شيء مرسوم مباشرة على `Surface` واحدة. لا صور واجهة، لا خطوط مجمّدة في الملفات: الأشكال هندسية، والتدرجات تُحسب عند الإقلاع.

---

## البنية

```
src/main.py            التطبيق كامل (ملف واحد، ~1360 سطر)
assets/notes/          25 عينة بيانو + notes.json (الترددات)
assets/extras/         6 نغمات إضافية للأغاني
assets/icon.png, .ico  أيقونة التطبيق
tools/build_audio.py   يبني العينات من Salamander Grand Piano
                       (يحتاج الملفات الخام في tools/samples_raw/ — من مستودع Tone.js)
tools/build_extras.py  يشتق النغمات الإضافية بتحويل نصف درجة
tools/build_icon.py    يرسم الأيقونة
MosaicPiano.spec       وصفة PyInstaller (ملف تنفيذي واحد)
version_info.txt       بيانات نسخة Windows
```

## البناء إلى exe

```bash
py -3 -m pip install pyinstaller
pyinstaller MosaicPiano.spec
```

الناتج `dist/MosaicPiano.exe` — ملف واحد، بلا تثبيت، بلا إنترنت. حجمه ~60 ميغابايت لأن pygame وSDL محزومان داخله.

## الاختبارات

`tests/test_data.py` يتحقق من سلامة البيانات بلا pygame ولا شاشة، ويعمل على أي CI:

```bash
py -3 tests/test_data.py
```

يفحص: 25 عينة موجودة وبالحجم الكامل، ترددات `notes.json`، 10 أغانٍ × 21 خطوة، أن كل نغمة تطلبها الأغنية لها عينة، وسلامة الأيقونة. ملف `.github/workflows/ci.yml` يشغّله على كل push.

## اختبار ذاتي

```bash
py -3 src/main.py --selftest selftest.json --size 1280x720
```

يكتب تقريراً JSON: عدد العينات المحمّلة، حالة المزج، تشكيل العربية، النغمات الناقصة من الأغاني، وزمن الاستجابة. `"ok": true` يعني أن كل الأنظمة تعمل.

---

## الترخيص

الكود: MIT — انظر `LICENSE`.
عيّنات البيانو: Salamander Grand Piano لألكسندر هولم، CC BY 3.0.
التفاصيل الكاملة وتراخيص المكتبات في `THIRD_PARTY_NOTICES.txt`.

---

# English

A fullscreen generative piano made of tiles. Click any tile to play; neighbouring tiles sit one scale degree apart on a pentatonic lattice, so clusters always form consonant chords.

**Run:** `py -3 -m pip install -r requirements.txt && py -3 src/main.py`

**Controls:** left/right click plays, drag glides, `H` help, `M` mute, `F11` fullscreen, `Esc` quits. Two seconds after your last click the app plays a 21-note excerpt from one of ten songs, lighting the matching tiles; any click returns to free play.

**Implementation notes**

- 25 notes: five pentatonic degrees across octaves 2–6. Colour encodes pitch class, brightness encodes octave.
- 96 mixer channels, least-recently-used channel stealing, stereo pan from tile position, density-based gain ducking so chords don't clip into noise.
- Arabic text is shaped and reordered at runtime (`arabic_reshaper` + `python-bidi`) because pygame has no complex-script support.
- Everything is drawn procedurally on one surface: no UI bitmaps, no font atlases.
- `--selftest` writes a JSON health report (samples loaded, audio state, Arabic shaping, missing song notes).
- `MosaicPiano.spec` builds a single-file windowed executable with PyInstaller.

**Licence:** code MIT. Piano samples: Salamander Grand Piano by Alexander Holm, CC BY 3.0. See `THIRD_PARTY_NOTICES.txt`.
