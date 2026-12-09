# מחקר: MomentCam עם GoPro אמיתית

תאריך גישה לכל המקורות: 9.12.2026.

## השורה התחתונה
1. ההמלצה היא קורא כרטיסי SD ב־Windows. בכרטיס יש קובץ `MP4` מלא, עותק `LRV` ברזולוציה נמוכה, וטלמטריה (`GPMF`) בתוך כל קובץ ([1][s14], [2][s10]).
2. MomentCam צריך לקרוא קודם את חיישני התנועה (`ACCL`, `GYRO`), אחר כך GPS (`GPS9`/`GPS5`) ותגי HiLight, ורק בסוף את התמונה ([3][s14], [4][s11]).
3. במצלמה עצמה: HindSight, ואם רוצים Labs, אז טריגר מהירות `!SKs-t` או `!SKsHh`, או טריגר IMU `!SIs-tDdHh`. כך נשמר פחות חומר מיותר מראש ([5][s6]).

## 1. קושחת GoPro Labs

**דגמים נתמכים.** לפי דף Labs, קושחה עדכנית קיימת ל־`MISSION 1 PRO ILS`, `MISSION 1 PRO`, `MISSION 1`, `MAX2` ו־`HERO13 Black`. יש גם גרסאות ישנות יותר ל־`HERO12`, `HERO11`, `HERO11 Mini`, `HERO10`, `MAX`, `HERO9`, `HERO8`, `HERO7` ו־`HERO5 Session` ([s1]).

**פקודות הטריגר** (מועתקות מדף שפת הפקודות, [s6]):

| טריגר | תבנית | דוגמה מהמקור | הערה |
|---|---|---|---|
| תנועה בתמונה | `!SMsDdMmHh` | `!SM3D1H5` | רגישות 3, השהיה של 1 שנ', המשך של 5 שנ' |
| מהירות GPS | `!SKs-t` / `!SKsHh` | `!SK45-30`, `!SK30H15` | קמ"ש |
| מד תאוצה | `!SAs-tDdHh` | `!SA5` | |
| ג'ירו | `!SGs-tDdHh` | `!SG3` | |
| IMU (שניהם) | `!SIs-tDdHh` | `!SI7` | |
| עוצמת קול | `!SDs-tDdHh` | `!SD90` | dB |

- `H` הוא זמן ההמשך בשניות אחרי שהתנאי מפסיק להתקיים ([s4], [s3]). `!R` חוזר על הפקודה כולה ([s6]).
- רגישות IMU נעה מ־1 (360dps או 1.0g) עד 9 (2dps או 0.004g) ([s2]).
- **"להקליט רק מעל X קמ"ש, ולעצור אחרי N שניות של עמידה"**: זה אפשרי. `!SK30H15` מתחיל להקליט ב־30 קמ"ש וממשיך 15 שניות אחרי שהמהירות יורדת ([s6]). אותו רעיון עובד גם עם IMU, למשל `!SIs-tDdHh` עם `H` ([s2]).
- יש גם תנאים בסגנון סקריפט במצלמות HERO10 ומעלה, למשל `>k45!S` (מהירות) ו־`>m5!S+60E!R` (תנועה בתמונה) ([s6]).
- **HindSight יחד עם טריגר**: הדפים כותבים שאפשר לשלב. בטריגר מהירות זה עובד ב־HERO9/10/11 וב־13. בטריגר קול זה עובד ב־HERO9 עד 13. בטריגר IMU הדף לא מגביל דגמים ([s4], [s5], [s2]). פקודות HindSight ב־Labs: `hS0` כבוי, `hS1` חלון של 15 שנ', `hS2` חלון של 30 שנ', `hS5` חלון של 5 שנ' (ניסיוני, HERO11 עד 13) ([s6]). פקודה משולבת מוכנה, כמו `hS1!SK30H15!R`, לא מופיעה במקור. לא אומת.
- **מגבלות**:
  - `HERO12` אין GPS, ולכן אין בה טריגר מהירות ([s1], [s14]).
  - `BONES` אין GPS ([s14]).
  - ב־`HERO10` המסך חייב להישאר דולק כדי שטריגר תנועה או GPS יעבוד ([s3], [s4]).
  - זיהוי תנועה בתמונה לא מזהה מתי התנועה נגמרת ב־4K60, 2.7K120 ו־1080p240 ([s3]).
  - הוא דורש מצלמה נייחת ([s3]).
  - טריגר קול: HERO9 עד 13 ו־BONES בלבד ([s5]).
  - אזהרה מפורשת על חום לא נמצאה. Labs מאפשר לבדוק טמפרטורת סוללה (`b:T`) ומעבד (`p:T`) ב־HERO13 ([s6]).

## 2. יכולות מובנות, בלי Labs

| יכולת | מה היא עושה | דגמים |
|---|---|---|
| HindSight | שומרת 15 או 30 שנ' לפני הלחיצה. נעצרת אחרי 15 דק' בלי הקלטה. צורכת יותר סוללה ([s16]) | `HERO9`–`HERO13`, `MISSION 1`/`1 Pro` (הגדרה 167, [s11]) |
| Looping | שומרת רק את 5/20/60/120 הדקות האחרונות, או Max ([s16]) | HERO13 לפי המדריך. שאר הדגמים לא אומתו |
| Duration Capture | עוצרת אוטומטית אחרי זמן קבוע, מ־5 שנ' ועד 3 שעות או No Limit ([s11]) | HERO9 ומעלה, MAX 2, MISSION ([s11]) |
| Scheduled Capture | מדליקה את המצלמה ומקליטה עד 24 שעות מראש ([s16]) | כמו Duration ([s11]) |
| QuikCapture | לחיצה אחת מדליקה ומקליטה. לחיצה שנייה עוצרת ומכבה ([s16]) | HERO13 לפי המדריך |
| LiveBurst | 1.5 שנ' לפני הלחיצה ואחריה ([s17]) | HERO8 ([s17]). אין ב־HERO11 ([s18]). HERO9 ו־HERO10: לא אומת |
| HiLight | כפתור Mode בזמן הקלטה, או הפקודה הקולית "GoPro, HiLight" ([s16]) | HERO13 לפי המדריך |

Quik מחפש תגי HiLight כשהוא בונה סרטוני היילייט. המצלמה גם "יודעת" מתי פונים אליה ומחייכים, ומתייגת את זה ([s16]). המקור לא אומר בדיוק אילו נתונים Quik משתמש בהם. לא אומת.

## 3. קבצים בכרטיס

- **תבנית שם**: `G<quality><chapter><id>.<ext>`. `quality` הוא `X`, `H`, `M` או `L`. `chapter` הוא 01–99, `id` הוא 0001–9999 ([s11]). דוגמה: `GH010078.MP4`, `GH020078.MP4`, `GL010078.LRV` ([s11]). גם Labs מראה את הזוג `GX013784.MP4` ו־`GL013784.LRV` ([s8]).
- `GH` מסמן H.264 ו־`GX` מסמן HEVC. המקור לכך משני ([s19]). במקור רשמי: לא אומת.
- **תמונות**: `GOPR3606.JPG` ([s9]). קבוצות (Burst, Time Lapse) הן `GXXXYYYY.ZZZ`, למשל `G0010008.JPG` ([s11]).
- **שמות ישנים** (`GOPRxxxx.MP4` / `GP01xxxx.MP4`) מופיעים רק במקור משני ([s19]). לא אומת. דף GoPro הרשמי על שמות קבצים ([s20]) לא נטען.
- **Looping**: ה־API מסמן קובץ Looping בשדה `ct=1` ([s11]). כלל השם שלו: לא אומת.
- **פיצול לפרקים (chapters)**: מזהה הקובץ נשאר, ומספר הפרק עולה ([s11]). כאן המקורות סותרים:
  - Open GoPro כותב 4GB ([s11]).
  - Labs כותב 4GB במצלמות ישנות ו־12GB כברירת מחדל ב־HERO11 ומעלה, MAX2 ו־MISSION ([s6], [s7]).
  - ב־Labs אפשר להגדיל את הפרק: `*64BT=1`, או `*64BT=32000` בדגמים חדשים. קובץ כזה לא עובר ב־USB, רק דרך קורא SD ([s6], [s7]).
- **`LRV`** הוא עותק ברזולוציה נמוכה של כל וידאו. **`THM`** היא תמונה ממוזערת בפורמט EXIF ([s10], [s11]).
  - ב־Windows שני הסוגים מוסתרים, וצריך להפעיל "Hidden Items" ([s16]).
  - Labs יכול לבטל `LRV` (`DLRV`, ב־HERO10–11 ו־M1) או להעביר אותם לתיקיית `Proxies` (`PRXY`) ([s6], [s8]).
  - קצב `LRV` "בסביבות 4Mb/s" ([s6]). הרזולוציה לפי דגם: לא אומת.
- **תגי HiLight**: בקבצי הדוגמה של GoPro יש תיבה `moov/udta/HMMT` (HERO5 ומעלה). מ־HERO6 ומעלה מופיע גם `HLMT` בתוך `moov/udta/GPMF` ([s15]). זה נבדק על קבצי הדוגמה. מבנה הבתים לא תועד רשמית ולא אומת. דרך בטוחה יותר: `/gopro/media/info` מחזיר `hi`, רשימת תגים במילישניות מתחילת הקובץ ([s11]).

## 4. נתוני חיישנים (GPMF)

| זרם | תוכן | קצב משוער | דגמים |
|---|---|---|---|
| `ACCL` | מד תאוצה, m/s² | 200 | HERO5 ומעלה |
| `GYRO` | ג'ירו, rad/s | 400 ב־HERO5, 200 מ־HERO6 | HERO5 ומעלה |
| `GPS5` | מיקום, גובה, מהירות 2D/3D | 18. ב־HERO11: 10 | HERO5–11. הוסר ב־HERO12 |
| `GPS9` | כמו GPS5, וגם זמן, DOP ו־fix | 10 | HERO11, HERO13 ומעלה |
| `AALP` | עוצמת שמע RMS ושיא, dBFS | 10 | HERO8 ומעלה |
| `SCEN` | סיווג סצנה (SNOW, URBA, INDO, WATR, VEGE, BEAC) | 8–10 | HERO7 ומעלה |
| `FACE` | פנים, חיוך (ומ־HERO10 גם מצמוץ) | משתנה | HERO6 ומעלה |
| `CORI` / `GRAV` | כיוון המצלמה, וקטור כבידה | קצב הפריימים | HERO8 ומעלה, MAX |
| `WNDM` / `MWET` | עיבוד רוח, מיקרופון רטוב | 10 | HERO8 ומעלה |

הכול מ־[s14]. בלי GPS: `HERO12` ו־`BONES` ([s14]). כל דגם "תומך בכל מה שהיה בקודם", חוץ משינויים שמצוינים במפורש ([s14]).

## 5. Open GoPro API

**דגמים**: `HERO9 Black` (קושחה v01.70.00 ומעלה), `HERO10`, `HERO11`, `HERO11 Mini`, `HERO12`, `HERO13`, `MAX 2`, `LIT HERO`, `MISSION 1`, `MISSION 1 Pro` ([s10]).

**כתובות**: ב־Wi‑Fi `10.5.5.9:8080`. ב־USB `172.2X.1YZ.51:8080`, כאשר XYZ הן שלוש הספרות האחרונות של המספר הסידורי ([s11]).

| פעולה | קריאה ([s11]) |
|---|---|
| רשימת קבצים | `GET /gopro/media/list` |
| הורדת קובץ, כולל `LRV` | `GET /videos/DCIM/{directory}/{filename}` |
| טלמטריה בלבד | `GET /gopro/media/telemetry?path=...`, או `GET /gopro/media/gpmf?path=...` |
| מידע ותגים | `GET /gopro/media/info` (`hi`, `hc`, `ls`) |
| הוספת HiLight לקובץ | `GET /gopro/media/hilight/file?path=...&ms=...` |
| HiLight בזמן הקלטה | `GET /gopro/media/hilight/moment` (מ־HERO10 ומעלה) |
| מחיקה | `GET /gopro/media/delete/file?path=...` |
| העברה מהירה | `GET /gopro/media/turbo_transfer?p=1` |

אין קריאה נפרדת ל־proxy. מורידים את קובץ ה־`GL...LRV` בנתיב ההורדה הרגיל. זו מסקנה מכך שה־API מאפשר גישה לשלושת סוגי הקבצים ([s10]).

**COHN (המצלמה ברשת הביתית)**:
- נתמך ב־`HERO12`, `HERO13`, `MAX 2` ו־`MISSION 1`/`1 Pro` בלבד ([s11]).
- הגדרה ראשונית נעשית ב־BLE. אחר כך כל התקשורת היא HTTPS עם תעודת Root CA (תקפה לשנה) והזדהות Basic. ההגדרה נשמרת גם אחרי כיבוי ([s12]).
- הקריאות: `/gopro/cohn/setting`, `/gopro/cohn/status`, `/GoProRootCA.crt` ([s11]).
- "המצלמה חוזרת הביתה ומתחילה לפרוק לבד": אין לכך אירוע מתועד. כנראה צריך לבדוק כל כמה זמן אם היא זמינה. לא אומת.

**חבילת Python**: `open_gopro` גרסה 0.22.0, ל־Python 3.11–3.13. נבדקה גם על Windows 10, ותומכת ב־BLE, Wi‑Fi ו־USB ([s13]).

## 6. המלצה

**(א) הגדרות במצלמה**:
- להדליק HindSight של 15 שנ' ([s16]).
- לסמן HiLight בכפתור או בקול ([s16]).
- להשתמש ב־Duration Capture כשמשך הפעילות ידוע ([s16]).
- עם Labs, בדגם עם GPS: `!SKsHh`, למשל `!SK30H15` ([s6]).
- בלי GPS (HERO12): טריגר IMU `!SIs-tDdHh`. את הרגישות צריך לכייל בשטח ([s2]).

**(ב) קליטה ב־Windows: קורא SD.**
- זה העותק המלא, כולל `LRV` (קבצים מוסתרים) ([s16]).
- קורא SD עובד גם עם פרקים גדולים של Labs ושמות קבצים ששונו, ששניהם לא עוברים ב־USB ([s7], [s9]).
- הוא לא תלוי בדגם.
- כגיבוי, USB ב־Open GoPro (HERO9 ומעלה, בלי הזדהות) ([s11]).
- COHN רק כשלב מתקדם, ורק לדגמים התומכים ([s11]).
- מהירויות העברה: לא אומת.

**(ג) מה לקרוא קודם**:
1. `ACCL`/`GYRO`, שקיימים בכל הדגמים מ־HERO5 ([s14]).
2. תגי HiLight מ־`HMMT` או `hi` ([s15], [s11]).
3. מהירות מ־`GPS9`/`GPS5`, אם יש ([s14]).
4. `AALP` כתחליף זול לניתוח שמע ([s14]).
5. ניתוח תמונה על `LRV` במקום על ה־`MP4` המלא ([s10]).
6. לחבר פרקים לפי ה־`id` המשותף ([s11]).

## מקורות
1. [s1]: GoPro Labs, דף ראשי וטבלת תאימות. https://gopro.github.io/labs/
2. [s2]: Labs IMU Trigger. https://gopro.github.io/labs/control/imutrigger/
3. [s3]: Labs Motion Detection. https://gopro.github.io/labs/control/motion/
4. [s4]: Labs GPS Speed Trigger. https://gopro.github.io/labs/control/speedtrigger/
5. [s5]: Labs SPL Trigger. https://gopro.github.io/labs/control/spltrigger/
6. [s6]: Labs Command Language (tech). https://gopro.github.io/labs/control/tech/
7. [s7]: Labs Larger Chapter Support. https://gopro.github.io/labs/control/chapters/
8. [s8]: Labs Proxy File Support. https://gopro.github.io/labs/control/proxies/
9. [s9]: Labs Altered File Naming. https://gopro.github.io/labs/control/basename/
10. [s10]: Open GoPro, Getting Started. https://gopro.github.io/OpenGoPro/docs
11. [s11]: Open GoPro HTTP API 2.0 (מפרט `openapi.json`). https://gopro.github.io/OpenGoPro/http
12. [s12]: Open GoPro BLE, Camera on the Home Network. https://gopro.github.io/OpenGoPro/docs/ble/cohn
13. [s13]: PyPI, open-gopro. https://pypi.org/project/open-gopro/
14. [s14]: gpmf-parser README. https://github.com/gopro/gpmf-parser
15. [s15]: קבצי הדוגמה של gpmf-parser (בדיקת תיבות). https://github.com/gopro/gpmf-parser/tree/main/samples
16. [s16]: מדריך HERO13 Black (עותק שמתארח ב־Adorama, לא בשרת של GoPro). https://www.adorama.com/col/productManuals/GPHERO13A.pdf
17. [s17]: דף מפרט HERO8 Black (משני). https://www.netram.fr/out/media/CHDHX-802-XX-spec-sheet.pdf
18. [s18]: Have Camera Will Travel, HERO11 Burst (משני). https://havecamerawilltravel.com/action/gopro-hero11-black-burst-modes/
19. [s19]: flaviocopes, GoPro file names explained (משני). https://flaviocopes.com/apps/tutorials/gopro-file-names-explained/
20. [s20]: GoPro Community, File Naming Convention (לא נטען בגישה). https://community.gopro.com/s/article/GoPro-Camera-File-Naming-Convention

[s1]: https://gopro.github.io/labs/
[s2]: https://gopro.github.io/labs/control/imutrigger/
[s3]: https://gopro.github.io/labs/control/motion/
[s4]: https://gopro.github.io/labs/control/speedtrigger/
[s5]: https://gopro.github.io/labs/control/spltrigger/
[s6]: https://gopro.github.io/labs/control/tech/
[s7]: https://gopro.github.io/labs/control/chapters/
[s8]: https://gopro.github.io/labs/control/proxies/
[s9]: https://gopro.github.io/labs/control/basename/
[s10]: https://gopro.github.io/OpenGoPro/docs
[s11]: https://gopro.github.io/OpenGoPro/http
[s12]: https://gopro.github.io/OpenGoPro/docs/ble/cohn
[s13]: https://pypi.org/project/open-gopro/
[s14]: https://github.com/gopro/gpmf-parser
[s15]: https://github.com/gopro/gpmf-parser/tree/main/samples
[s16]: https://www.adorama.com/col/productManuals/GPHERO13A.pdf
[s17]: https://www.netram.fr/out/media/CHDHX-802-XX-spec-sheet.pdf
[s18]: https://havecamerawilltravel.com/action/gopro-hero11-black-burst-modes/
[s19]: https://flaviocopes.com/apps/tutorials/gopro-file-names-explained/
[s20]: https://community.gopro.com/s/article/GoPro-Camera-File-Naming-Convention
