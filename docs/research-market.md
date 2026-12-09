# MomentCam: מחקר שוק

כל הקישורים נבדקו ב־9.12.2026.

## השורה התחתונה
1. הבעיה אמיתית, אבל היא כבר לא פתוחה: GoPro, Insta360 ו־DJI כבר מסמנות רגעים, מקליטות לפני הלחיצה ומרכיבות סרטון אוטומטי.
2. מה שחסר הוא כלי מקומי, חינמי, שעובד על כמה מותגים, ומוחק את השאר בבטחה. זה צורך קטן, של קהל טכני, וקשה לגבות עליו כסף.
3. הכיוון המסחרי המעניין יותר הוא אטרקציות שמוכרות סרטוני חוויה, אבל שם כבר יש ספקים עם מערכות אוטומטיות מלאות.

## 1. מה כבר קיים

### יצרני מצלמות
- **GoPro HindSight**: המצלמה מקליטה כל הזמן בלולאה ושומרת 15 או 30 שניות שלפני הלחיצה. זה צורך יותר סוללה ([מדריך HERO12](https://www.manualslib.com/manual/3304692/Gopro-Hero12.html?page=21), [מדריך HERO10](https://manualshive.com/ru/manual/gopro/hero10-black/2244777?page=15)).
- **GoPro Labs**: קושחה ניסיונית עם טריגרים להתחלת הקלטה: שינוי בתמונה, מהירות GPS, ותנועת המצלמה לפי הג'ירו ומד התאוצה. GoPro עצמה כותבת שהטריגר "יפספס את תחילת הפעולה" ([GoPro Labs](https://gopro.com/en/us/info/gopro-labs/walkthrough-and-features), [טריגר מהירות](https://gopro.github.io/labs/control/speedtrigger)). טריגר לפי עוצמת קול: לא אומת.
- **GoPro Premium**: מינוי שכולל "סרטוני היילייט אוטומטיים" והעלאה אוטומטית לענן. $59.99 לשנה, Premium+ $99.99 לשנה, לפי מחירון ארה"ב מ־15.12.2025 ([GoPro](https://gopro.com/en/us/shop/subscriptions)).
- **Insta360 Ace Pro / Ace Pro 2**: "AI Highlights Assistant" מזהה רגעים טובים בזמן הצילום ומתייג אותם. האפליקציה מרכיבה מהם סרטון. המדריך לא אומר אם משהו נמחק, ונראה שהמקור נשאר מלא ([מדריך Ace Pro 2](https://onlinemanual.insta360.com/acepro2/en-us/operation-tutorials/shoot-preview/shooting-features/ai-highlights)). יש גם הקלטה מוקדמת (pre-recording) ([מדריך](https://onlinemanual.insta360.com/acepro2/en-us/operation-tutorials/shoot-preview/shooting-features/pre-recording)). האפליקציה חינמית עם רכישות בתוכה, ויש בה עריכה אוטומטית (FlashCut, Auto Edit) ([App Store](https://apps.apple.com/tt/app/insta360/id1491299654), [Auto Edit](https://onlinemanual.insta360.com/app/en-us/operation-tutorial/edit-function/auto-edit)). מחיר המינוי: לא אומת.
- **DJI Osmo Action 5 Pro**: הקלטה מוקדמת (Pre-Rec) וסימון ידני של רגעים (Highlight). אין בהודעה בחירה אוטומטית של רגעים. מחיר $349 בהשקה, 19.9.2024 ([DJI](https://www.dji.com/media-center/announcements/dji-osmo-action-5-pro-en)).
- **משקפיים חכמים**: Ray-Ban Meta מגבילות סרטון ל־3 דקות. אלה לא מצלמות לצילום ארוך ([Meta](https://www.meta.com/help/ai-glasses/1373257549211327/)).

### אפליקציות וחיישנים לספורט אקסטרים
- **Trace** של AlpineReplay: חיישן ב־$200 שעקב אחרי מהירות וזמן באוויר, וערך את סרטוני המצלמה לפי הנתונים ([Digital Trends](https://www.digitaltrends.com/health-fitness/sport-tracker-auto-video-editor-trace/), [PR Newswire 2015](https://prnewswire.com/news-releases/the-highly-anticipated-trace-action-sports-tracker-launches-nationwide-300106859.html)). זה בדיוק הרעיון של MomentCam, לפני עשור. מצב המוצר היום: לא אומת. לא מצאתי עדות שהוא עדיין נמכר.
- **ספריות קוד פתוח** קוראות את נתוני החיישנים (GPMF) מקובצי GoPro: [gpmf-parser](https://github.com/gopro/gpmf-parser), [telemetrik](https://pypi.org/project/telemetrik/), [gopro-telemetry](https://npmjs.com/package/gopro-telemetry). לא מצאתי כלי פתוח שחותך לפיהן רגעים. לא חיפשתי עד הסוף.

### אותו רעיון בשווקים אחרים
- **מצלמות רכב**: חיישן G נועל את הקובץ בזמן מכה ומוציא אותו ממחזור הדריסה. שאר החומר נמחק לבד. רגישות גבוהה מדי ממלאת את הכרטיס בנעילות שווא ([Nexar](https://www.getnexar.com/EN-US/blog/g-sensor-dash-cam-impact-detection-explained), [VIOFO](https://support.viofo.com/support/solutions/articles/19000109185-what-is-auto-event-detection-what-parking-mode-to-choose-)). זו הבעיה של "רעידה נראית כמו פעולה" שמופיעה ב־README.
- **ספורט קבוצתי**: Veo מוכרת מצלמה ב־$999 ומנוי של $84 עד $250 בחודש, עם זיהוי אוטומטי של שערים וקרנות ([Veo](https://us.shop.veo.co/)). Pixellot מכסה לדבריה 150 אלף משחקים בחודש. WSC Sports מייצרת היילייטים לליגות ([Wikipedia](https://en.wikipedia.org/wiki/Pixellot), [CB Insights](https://www.cbinsights.com/company/wsc-sports)). זה הקצה היקר של אותו רעיון.
- **מצלמות לביש לתיעוד חיים**: Narrative Clip נסגרה ב־2016 למרות מימון המונים מוצלח ([TechCrunch](https://techcrunch.com/2016/09/28/narrative)). Google Clips, מצלמה ב־$249 שבחרה רגעים בעצמה, הופסקה ב־2019 בלי הודעה ([Wikipedia](https://en.wikipedia.org/wiki/Google_Clips), [Engadget](https://www.engadget.com/2019-10-16-google-discontinues-clips-camera.html)). צילום תמידי עם בחירה חכמה כבר נכשל פעמיים כמוצר צרכני.

## טבלת השוואה

| פתרון | מה הוא עושה | איפה רץ | מחיר (אם אומת) | מה הוא לא עושה |
|---|---|---|---|---|
| GoPro HindSight + Labs | שומר 15-30 שניות לפני לחיצה. טריגרים לפי תנועה ומהירות | במצלמה | Labs: מחיר לא אומת | לא בוחר רגעים בחומר שכבר צולם. מפספס את ההתחלה |
| GoPro Premium (Quik) | סרטון היילייט אוטומטי בענן | ענן + אפליקציה | $59.99 לשנה | לא מוחק את השאר. רק GoPro. דורש ענן |
| Insta360 AI Highlights | מתייג רגעים בזמן הצילום, האפליקציה מרכיבה סרטון | מצלמה + אפליקציה | אפליקציה חינמית. מינוי: לא אומת | רק Ace. לא מוחק את המקור (לפי המדריך, לא נאמר במפורש) |
| DJI Osmo Action 5 Pro | Pre-Rec וסימון ידני | במצלמה | $349 בהשקה | אין בחירה אוטומטית |
| Trace (AlpineReplay) | חיתוך לפי חיישן חיצוני | חיישן + אפליקציה | $200 (2015) | מצב היום לא אומת |
| מצלמת רכב עם חיישן G | נועלת רק אירועים, דורסת את השאר | במצלמה | משתנה | לא לספורט, רגישה לרעידות |

## 2. האם הכאב אמיתי

בעד:
- מנכ"ל GoPro, Nick Woodman, תיאר "צוואר בקבוק" בין קליפים לסרטון שאפשר לשתף ([TechCrunch 2017](https://techcrunch.com/?p=1519681)). הוא גם אמר על המשתמשים: "They don't want to take the time to copy everything over" ([TechCrunch 2017](https://techcrunch.com/?p=1434798)). החברה בנתה את האפליקציה שלה סביב הבעיה הזאת.
- בדיקה של עריכה אוטומטית מוקדמת של GoPro הניבה "two minutes of 'meh'", עם "10 too many clips of trees" ([TechCrunch](https://techcrunch.com/?p=1519681)). ביקורת עדכנית קוראת לסרטוני ההיילייט "basic" ואומרת שעדיין צריך לבחור קליפים לבד ([Digital Camera World](https://www.digitalcameraworld.com/reviews/gopro-quik-app-review)).
- בשרשור ב־MTBR רוכבים מספרים שהם כמעט לא צופים שוב בחומר, וחלקם חותכים מיד כדי לפנות מקום ([MTBR](https://www.mtbr.com/threads/do-you-keep-or-rewatch-your-gopro-videos.1011705/)). את הדף עצמו לא הצלחתי לפתוח (חסום), והתוכן מגיע מתקציר חיפוש: לא אומת מילה במילה.

נגד:
- באותו שרשור אחרים שומרים הכול על דיסק חיצוני ושמחים בזה. חלקם מתחרטים שמחקו חומר ישן ([MTBR](https://www.mtbr.com/threads/do-you-keep-or-rewatch-your-gopro-videos.1011705/), לא אומת מילה במילה). מחיקה אוטומטית מפחידה את הקהל הזה.
- ביצרניות המובילות הפתרון כבר מובנה: HindSight, Pre-Rec ותיוג AI תוקפים את הבעיה ברגע הצילום, לפני שהשעות המיותרות בכלל נוצרות.
- Quik מדורגת 4.7 מתוך 110 אלף דירוגים ב־App Store הבריטי ([App Store](https://apps.apple.com/gb/app/gopro-quik/id561350520)). רוב המשתמשים כנראה מסתפקים במה שיש.

מגבלה: Reddit ורוב הפורומים חסמו גישה אוטומטית. לא מצאתי ציטוטים ישירים של משתמשים על "כרטיס מלא בשעות של כלום". הכאב מתועד בעיקר מפי היצרן, לא מפי המשתמשים.

## 3. אטרקציות שמוכרות סרטונים
- **Kool Replay**: מערכות אוטומטיות לאומגות ומתקנים, מכירה או חלוקת הכנסות. לדבריה יותר מ־125 פרויקטים ו־6.5 מיליון סרטונים, ורווחיות כבר ב־10,000 מבקרים בשנה ([Blooloop](https://blooloop.com/kool-replay-guest-media/)).
- **Viewpoint Videos**: מצלמות על הקסדה או המתקן ב־Zip World. המערכת "fully automatically" ומעבדת כשהמצלמה חוזרת לעגינה ([Blooloop](https://blooloop.com/viewpoint-videos-zip-world-revenue/)).
- **Shred Video**: LiDAR, GPS ואלגוריתמים לצניחה, בנג'י ורפטינג. סרטון תוך 55 שניות, בלי צוות ייעודי ([Shred Video](https://shredvideo.com/)).
- גם Fotaflo, GoPhoto ו־Captomatic מופיעים בתחום ([Blooloop](https://blooloop.com/directory/service/photographic/ride-photography-video)). עלות התקנה של $25,000 עד $100,000: לא אומת.

המסקנה: אצל השחקנים הגדולים החיתוך כבר אוטומטי. אולי יש מקום אצל מפעילים קטנים שעדיין עורכים ביד (בית ספר לסקי, קארטינג קטן). כמה כאלה יש ומה הם משלמים: לא אומת.

## 4. איפה כלי פשוט יכול לנצח, ואיפה לא
יכול לנצח:
- עבודה מקומית ובלי ענן, בחינם. Quik ו־Insta360 קשורות לאפליקציה, ו־GoPro מוכרת את ההיילייט כחלק ממינוי.
- כמה מותגים בכלי אחד. כל יצרן עובד רק עם המצלמות שלו.
- מחיקה בטוחה עם גיבוי קטן. לא מצאתי אף כלי שמוחק את השאר ושומר עותק לשחזור.
- שימוש בנתוני החיישנים שכבר בקובץ, שיש להם ספריות פתוחות.
- למידה ממשוב של בעל המצלמה.

לא יכול לנצח:
- בתוך המצלמה. HindSight, Pre-Rec ותיוג AI עובדים לפני שהחומר נוצר, ואין דרך להיכנס לשם.
- מול האפליקציות של היצרנים בנוחות. הן כבר בטלפון של המשתמש ומתחברות למצלמה לבד.
- באטרקציות הגדולות, שבהן הספקים מוכרים מערכת שלמה: מצלמות, מכירה ומסך.

## 5. פסק דין
**בעיה אמיתית?** כן, אבל ברובה כבר נפתרה, או שהיא נפתרת ברגע הצילום. מה שנשאר פתוח הוא צר: ארכיון ישן ובעלי מצלמות ממותגים שונים או זולים.

**מי ישתמש:** משתמשים טכניים עם ארכיון גדול, רוכבים וגולשים עם מצלמות זולות שאין להן AI, ואולי מפעיל אטרקציה קטן. מי ישלם: לא ברור. הסיכוי הסביר ביותר הוא מפעיל קטן.

**שלושת הסיכונים הגדולים:**
1. היצרנים מוסיפים את התכונה בחינם בעדכון קושחה או אפליקציה, והכלי מאבד את הסיבה להיות.
2. דיוק. מחיקה אוטומטית ששוגגת פעם אחת, למשל רעידה במקום פעולה, מאבדת את אמון המשתמש. מצלמות רכב מראות שזו בעיה קשה.
3. הניסיון של Trace, Narrative ו־Google Clips מראה שאנשים לא תמיד מוכנים להתאמץ עבור "רק הרגעים הטובים".

**הבדיקה הזולה לשבוע:**
- דף נחיתה אחד ("תן לי את הסרטון של 3 שעות, קבל 5 דקות, השאר יימחק עם גיבוי") עם הרשמה ברשימת המתנה. פרסום ב־r/gopro, r/skiing ובפורום MTBR.
- במקביל, לפנות ל־10 מפעילים קטנים בארץ (אומגה, קארטינג, בית ספר לגלישה) ולשאול איך הם חותכים היום ואם ישלמו.
- סף הצלחה, הצעה שלי: 100 הרשמות, או 2 מפעילים שמוכנים לשלוח חומר גולמי לניסיון. פחות מזה הוא סימן לעצור.

## מקורות
- https://www.manualslib.com/manual/3304692/Gopro-Hero12.html?page=21
- https://manualshive.com/ru/manual/gopro/hero10-black/2244777?page=15
- https://gopro.com/en/us/info/gopro-labs/walkthrough-and-features
- https://gopro.github.io/labs/control/speedtrigger
- https://gopro.com/en/us/shop/subscriptions
- https://onlinemanual.insta360.com/acepro2/en-us/operation-tutorials/shoot-preview/shooting-features/ai-highlights
- https://onlinemanual.insta360.com/acepro2/en-us/operation-tutorials/shoot-preview/shooting-features/pre-recording
- https://onlinemanual.insta360.com/app/en-us/operation-tutorial/edit-function/auto-edit
- https://apps.apple.com/tt/app/insta360/id1491299654
- https://www.dji.com/media-center/announcements/dji-osmo-action-5-pro-en
- https://www.meta.com/help/ai-glasses/1373257549211327/
- https://www.digitaltrends.com/health-fitness/sport-tracker-auto-video-editor-trace/
- https://prnewswire.com/news-releases/the-highly-anticipated-trace-action-sports-tracker-launches-nationwide-300106859.html
- https://github.com/gopro/gpmf-parser
- https://pypi.org/project/telemetrik/
- https://npmjs.com/package/gopro-telemetry
- https://www.getnexar.com/EN-US/blog/g-sensor-dash-cam-impact-detection-explained
- https://support.viofo.com/support/solutions/articles/19000109185-what-is-auto-event-detection-what-parking-mode-to-choose-
- https://us.shop.veo.co/
- https://en.wikipedia.org/wiki/Pixellot
- https://www.cbinsights.com/company/wsc-sports
- https://techcrunch.com/2016/09/28/narrative
- https://en.wikipedia.org/wiki/Google_Clips
- https://www.engadget.com/2019-10-16-google-discontinues-clips-camera.html
- https://techcrunch.com/?p=1519681
- https://techcrunch.com/?p=1434798
- https://www.digitalcameraworld.com/reviews/gopro-quik-app-review
- https://www.mtbr.com/threads/do-you-keep-or-rewatch-your-gopro-videos.1011705/
- https://apps.apple.com/gb/app/gopro-quik/id561350520
- https://blooloop.com/kool-replay-guest-media/
- https://blooloop.com/viewpoint-videos-zip-world-revenue/
- https://shredvideo.com/
- https://blooloop.com/directory/service/photographic/ride-photography-video
