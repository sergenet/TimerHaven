#!/usr/bin/env python3
"""localize_alarm.py — build the six translated alarm pages from alarm.html.

alarm.html shipped with seven files named alarm-ar.html ... alarm-ru.html, and all
seven were byte-identical copies of the English page. Nothing on the site linked
them, no hreflang cluster referenced them and none was in the sitemap, so the tool
was English-only in practice.

This rebuilds the six of them from the English original. Replacements are keyed by
position in the ordered list of text nodes, not by matching strings, so a repeated
string ("or", "|", "AM") can never be applied to the wrong place. The two
paragraphs that wrap a <em>/<strong> inside a sentence are replaced whole, because
translating their fragments separately produces word order no language actually
uses.

Canonicals point at each page's own URL, which is what lets
scripts/apply-hreflang.py group them with alarm.html and
scripts/generate_sitemap.py list them.

Run from the repository root: python scripts/localize_alarm.py [--dry-run]
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _i18n_groups as G

DRY = '--dry-run' in sys.argv
SRC = 'alarm.html'

LANGS = ['ar', 'de', 'el', 'es', 'fr', 'ru']

# --------------------------------------------------------------------------
# Per-language replacements.
#   nodes  {index: text}   index into the ordered text-node list of alarm.html
#   attrs  {english: text} exact attribute values
#   script [(old, new)]    literals inside <script> blocks
#   paras  [(style, html)] whole <p> bodies that contain inline <em>/<strong>
#   meta   title / description / open-graph / json-ld strings
# --------------------------------------------------------------------------
LOC = {}

LOC['ar'] = {
    'dir': 'rtl', 'locale': 'ar_AR',
    'meta': {
        'title': 'المنبّه — اضبط تنبيهات عبر الإنترنت بصوت وتذكير | TimerHaven',
        'desc': 'منبّه مجاني عبر الإنترنت مع أصوات قابلة للتخصيص وخيارات غفوة وجداول يومية متكررة وإشعارات في الخلفية. بلا تشتيت وموثوق ويحفظ الخصوصية.',
        'ogdesc': 'اضبط عدة تنبيهات يومية وخصّص نغمات لطيفة أو صفارات رقمية ولا تفوّت الاستيقاظ أو فترة التركيز. مجاني وموثوق ويحفظ الخصوصية.',
        'twtitle': 'المنبّه — TimerHaven',
        'twdesc': 'اضبط عدة تنبيهات يومية وخصّص الأصوات ولا تفوّت الاستيقاظ أو فترة التركيز.',
        'ldname': 'منبّه TimerHaven',
        'lddesc': 'منبّه عبر الإنترنت مع أصوات قابلة للتخصيص وخيارات غفوة وجداول يومية متكررة وإشعارات في الخلفية.',
    },
    'nodes': {
        0: 'المنبّه — اضبط تنبيهات عبر الإنترنت بصوت وتذكير | TimerHaven',
        3: 'إعلان',
        4: 'كيفية استخدام المنبّه',
        5: 'حدّد الوقت:',
        6: 'اختر الساعة والدقيقة وصباحًا/مساءً.',
        7: 'اختر الأيام:',
        8: 'اختر مرة واحدة أو أيام العمل أو التكرار اليومي.',
        9: 'خصّص الصوت:',
        10: 'جرّب واختر من بين نغمات لطيفة أو صفارات رقمية أو تنبيهات قوية.',
        11: 'أبقِ التبويب مفتوحًا:',
        12: 'يرنّ المنبّه بموثوقية حتى إذا بدّلت التبويبات أو أقفلت جهازك في تطبيق الهاتف.',
        13: 'نصيحة الصباح',
        15: 'نغمات لطيفة',
        17: 'لحن الصباح',
        19: 'العودة إلى القائمة الرئيسية',
        20: 'المنبّه',
        21: 'خاص ودون اتصال',
        23: 'جارٍ تحميل الوقت الحالي...',
        24: 'ضبط منبّه جديد',
        30: 'ص',
        31: 'اسم المنبّه:',
        32: 'أيام التكرار:',
        33: 'مرة واحدة',
        35: 'أيام العمل',
        37: 'يوميًا',
        38: 'الأحد', 39: 'الاثنين', 40: 'الثلاثاء', 41: 'الأربعاء',
        42: 'الخميس', 43: 'الجمعة', 44: 'السبت',
        45: 'صوت المنبّه:',
        46: '🔔 نغمات لطيفة',
        47: '⏰ صفارة رقمية',
        48: '🎵 لحن الصباح',
        49: '⚡ تنبيه قوي',
        50: '⭐ موجات دماغية (برو)',
        51: '⭐ شروق لو-فاي (برو)',
        52: 'الغفوة:',
        53: '5 دقائق', 54: '10 دقائق', 55: '15 دقائق',
        56: 'ضبط المنبّه',
        57: 'تنبيهاتك (',
        60: 'الخطة المجانية: منبّه نشط واحد',
        61: 'الترقية إلى TimerHaven Pro',
        62: 'افتح تنبيهات غير محدودة، وإيقافًا بحل الألغاز، وأصواتًا دماغية، ومخططات التتابع.',
        63: 'استكشف برو',
        64: 'الأسئلة الشائعة',
        65: 'هل يرنّ المنبّه إذا قُفلت الشاشة؟',
        66: 'في تطبيقنا الأصلي على iOS وAndroid، تعمل التنبيهات في الخلفية وإشعارات الاهتزاز حتى عند قفل الشاشة. على الويب، أبقِ تبويب المتصفح مفتوحًا.',
        67: 'هل يمكنني تخصيص تنبيهات مختلفة لعطلات نهاية الأسبوع؟',
        68: 'نعم! استخدم أزرار اختيار الأيام أعلاه لإنشاء أوقات استيقاظ منفصلة لأيام العمل وعطلة نهاية الأسبوع.',
        69: 'هل تُحفظ تنبيهاتي عند إغلاق الصفحة؟',
        70: 'نعم، تُحفظ جميع التنبيهات المُعدّة بشكل آمن على جهازك.',
        72: 'استيقظ!',
        73: 'إيقاف المنبّه',
        74: 'غفوة (',
        76: 'دقيقة)',
        77: 'TimerHaven Pro',
        78: 'عزّز تركيزك اليومي وإتقان روتينك.',
        79: 'ارتقِ من خطتنا المجانية لفتح أدوات قوية مصممة لمن ينامون بعمق وللطلاب ومحترفي العمل المركز:',
        80: 'تنبيهات نشطة غير محدودة',
        81: '(مقابل 1 في الخطة المجانية)',
        82: 'إيقاف بحل مسائل رياضية',
        83: '(استيقاظ مضمون)',
        84: 'أكثر من 15 مشهدًا صوتيًا عالي الدقة',
        85: '(موجات دماغية ولو-فاي)',
        86: 'تحليلات تركيز أسبوعية وخرائط حرارية',
        87: 'سمة سوداء بالكامل AMOLED',
        88: 'وأيقونات تطبيق مخصصة',
        89: 'نسخ احتياطي سحابي',
        90: 'ومزامنة عبر الأجهزة',
        91: 'وصول الداعمين الأوائل',
        93: '/ شهريًا',
        94: 'أو',
        96: 'لمرة واحدة',
        97: 'خالٍ من الإعلانات 100% وتحديثات مضمونة',
        98: 'احصل على TimerHaven Pro',
        99: 'المنبّه الأول عبر الإنترنت بلا تشتيت',
        103: 'تركيب صوتي مخصص',
        104: 'باستخدام واجهة Web Audio الحديثة، تولّد تنبيهاتنا نغمات متناسقة نقية ولطيفة مباشرة داخل جهازك دون أي تأخير في تحميل الملفات الصوتية.',
        105: 'مزامنة كاملة مع الهاتف',
        106: 'يتكامل TimerHaven بسلاسة مع تطبيقاتنا على iOS وAndroid، ويتصل مباشرة بمحركات الاهتزاز في الجهاز وقنوات الإشعارات الأصلية حتى لا تفوّت أي تنبيه.',
        107: '&#8962; الرئيسية',
        108: '&#9201; بومودورو',
        109: '&#9200; مؤقت المهام',
        110: '&#9202; ساعة إيقاف',
    },
    'attrs': {
        'Hour': 'الساعة', 'Minute': 'الدقيقة',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'مثال: الاستيقاظ، عمل مركّز، اجتماع',
        'Test Sound': 'تجربة الصوت', 'Close': 'إغلاق',
        'Home / Back': 'الرئيسية / رجوع', 'Delete Alarm': 'حذف المنبّه',
    },
    'script': [
        ("|| 'Alarm';", "|| 'تنبيه';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];"),
        ("let daysText = 'Once';", "let daysText = 'مرة واحدة';"),
        ("daysText = 'Every Day';", "daysText = 'يوميًا';"),
        ("daysText = 'Weekdays';", "daysText = 'أيام العمل';"),
        ("el.textContent = 'Off';", "el.textContent = 'متوقف';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `بعد ${hours} س ${mins} د`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || 'تنبيه!'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'منبّه TimerHaven'"),
        ("`Time's up! (${timeStr})`", "`انتهى الوقت! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[غفوة] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'تجنّب الأصوات المفاجئة القاسية التي ترفع الكورتيزول. استخدم <em>نغمات لطيفة</em> أو <em>لحن الصباح</em> للاستيقاظ بسلاسة والانتقال فورًا إلى أول جلسة بومودورو لمدة 25 دقيقة.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            'إن <strong>المنبّه عبر الإنترنت</strong> من TimerHaven مصمم لمن يطلبون الالتزام بالمواعيد دون إعلانات مزعجة أو جدران دفع أو تتبّع ينتهاك الخصوصية. سواء احتجت إلى تنبيه لطيف في الصباح، أو تذكير بموعد دواء، أو حدّ صارم لإيقاف جلسات العمل المركز، فإن منبّهنا يوفّر موثوقية عالية داخل متصفحك وعلى هاتفك.',
    },
}

LOC['de'] = {
    'dir': 'ltr', 'locale': 'de_DE',
    'meta': {
        'title': 'Wecker — Online-Wecker mit Ton & Schlummern | TimerHaven',
        'desc': 'Kostenloser Online-Wecker mit anpassbaren Signaltonen, Schlummerfunktion, wiederkehrenden Tagesplänen und Hintergrundbenachrichtigungen. Ablenkungsfrei, zuverlässig und privat.',
        'ogdesc': 'Stelle mehrere tägliche Wecker, wähle sanfte Glocken oder digitale Signaltöne und verpasse kein Aufwachen und keinen Fokusblock. Kostenlos, zuverlässig und privat.',
        'twtitle': 'Wecker — TimerHaven',
        'twdesc': 'Stelle mehrere tägliche Wecker, passe Signaltöne an und verpasse kein Aufwachen und keinen Fokusblock.',
        'ldname': 'TimerHaven Wecker',
        'lddesc': 'Online-Wecker mit anpassbaren Signaltonen, Schlummerfunktion, wiederkehrenden Tagesplänen und Hintergrundbenachrichtigungen.',
    },
    'nodes': {
        0: 'Wecker — Online-Wecker mit Ton & Schlummern | TimerHaven',
        3: 'Werbung',
        4: 'So funktioniert der Wecker',
        5: 'Uhrzeit festlegen:',
        6: 'Wähle Stunde, Minute und AM/PM.',
        7: 'Tage wählen:',
        8: 'Einmalig, werktags oder täglich wiederholen.',
        9: 'Ton anpassen:',
        10: 'Teste und wähle sanfte Glocken, digitale Pieptöne oder Radar-Signale.',
        11: 'Tab geöffnet lassen:',
        12: 'Der Wecker klingelt zuverlässig, auch wenn du den Tab wechselst oder dein Gerät in der App sperrst.',
        13: 'Morgen-Tipp',
        15: 'Sanfte Glocken',
        17: 'Morgenmelodie',
        19: 'Zurück zum Hauptmenü',
        20: 'Wecker',
        21: 'Privat & offline',
        23: 'Aktuelle Uhrzeit wird geladen...',
        24: 'Neuen Wecker stellen',
        30: 'AM',
        31: 'Wecker-Name:',
        32: 'Wiederholungstage:',
        33: 'Einmalig',
        35: 'Werktags',
        37: 'Täglich',
        38: 'So', 39: 'Mo', 40: 'Di', 41: 'Mi', 42: 'Do', 43: 'Fr', 44: 'Sa',
        45: 'Weckton:',
        46: '🔔 Sanfte Glocken',
        47: '⏰ Digitaler Piepton',
        48: '🎵 Morgenmelodie',
        49: '⚡ Energetisches Radar',
        50: '⭐ Binaurale Wellen (Pro)',
        51: '⭐ Lo-Fi-Sonnenaufgang (Pro)',
        52: 'Schlummern:',
        53: '5 Minuten', 54: '10 Minuten', 55: '15 Minuten',
        56: 'Wecker stellen',
        57: 'Deine Wecker (',
        60: 'Kostenlos: 1 aktiver Wecker',
        61: 'Auf TimerHaven Pro upgraden',
        62: 'Unbegrenzte Wecker, Rätsel-Ausschalten, binaurale Klänge und Serien-Diagramme freischalten.',
        63: 'Pro entdecken',
        64: 'Häufige Fragen',
        65: 'Klingelt der Wecker, wenn mein Bildschirm gesperrt ist?',
        66: 'In unserer nativen iOS- und Android-App werden Hintergrundalarme und haptische Benachrichtigungen auch bei gesperrtem Bildschirm ausgelöst. Am Desktop-Web halte den Browser-Tab geöffnet.',
        67: 'Kann ich für Wochenenden andere Wecker einstellen?',
        68: 'Ja! Nutze die Tag-Auswahl oben, um getrennte Weckzeiten für Werktage und Wochenende anzulegen.',
        69: 'Werden meine Wecker gespeichert, wenn ich die Seite schließe?',
        70: 'Ja, alle eingestellten Wecker werden sicher auf deinem Gerät gespeichert.',
        72: 'Aufwachen!',
        73: 'Wecker ausschalten',
        74: 'Schlummern (',
        76: 'Min.)',
        77: 'TimerHaven Pro',
        78: 'Mehr Fokus im Alltag und echte Routinekompetenz.',
        79: 'Hol dir mit dem Upgrade aus dem kostenlosen Tarif Werkzeuge für Tiefschläfer, Studierende und Menschen in konzentrierter Arbeit:',
        80: 'Unbegrenzte aktive Wecker',
        81: '(statt 1 im kostenlosen Tarif)',
        82: 'Ausschalten per Rechenrätsel',
        83: '(garantiertes Aufwachen)',
        84: '15+ HD-Fokus-Klangwelten',
        85: '(binaurale Beats & Lo-Fi)',
        86: 'Wöchentliche Fokus-Analysen & Heatmaps',
        87: 'AMOLED-Pechschwarz-Design',
        88: '& eigene App-Symbole',
        89: 'Cloud-Backup',
        90: '& Synchronisierung über Geräte',
        91: 'Zugang für frühe Unterstützer',
        93: '/ Monat',
        94: 'oder',
        96: 'einmalig',
        97: '100 % werbefrei & garantierte Updates',
        98: 'TimerHaven Pro holen',
        99: 'Der ultimative ablenkungsfreie Online-Wecker',
        103: 'Eigene Klangsynthese',
        104: 'Mit der modernen Web Audio API erzeugen unsere Wecker reine, angenehme Obertöne direkt auf deinem Gerät – ganz ohne Verzögerung beim Laden von Audiodateien.',
        105: 'Vollständige Handy-Synchronisierung',
        106: 'TimerHaven arbeitet nahtlos mit unseren iOS- und Android-Apps zusammen und bindet die Haptikmotoren und nativen Benachrichtigungskanäle des Geräts direkt ein, damit du keinen Alarm verpasst.',
        107: '&#8962; Start',
        108: '&#9201; Pomodoro',
        109: '&#9200; Aufgaben-Timer',
        110: '&#9202; Stoppuhr',
    },
    'attrs': {
        'Hour': 'Stunde', 'Minute': 'Minute',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'z. B. Aufwachen, Deep Work, Meeting',
        'Test Sound': 'Ton testen', 'Close': 'Schließen',
        'Home / Back': 'Start / Zurück', 'Delete Alarm': 'Wecker löschen',
    },
    'script': [
        ("|| 'Alarm';", "|| 'Wecker';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];"),
        ("let daysText = 'Once';", "let daysText = 'Einmalig';"),
        ("daysText = 'Every Day';", "daysText = 'Täglich';"),
        ("daysText = 'Weekdays';", "daysText = 'Werktags';"),
        ("el.textContent = 'Off';", "el.textContent = 'Aus';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `In ${hours} Std. ${mins} Min.`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || 'Wecker!'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'TimerHaven Wecker'"),
        ("`Time's up! (${timeStr})`", "`Zeit abgelaufen! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[Schlummern] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'Vermeide harte, plötzliche Geräusche, die das Cortisol ansteigen lassen. Nutze <em>Sanfte Glocken</em> oder <em>Morgenmelodie</em>, um sanft aufzuwachen und direkt in deinen ersten 25-Minuten-Pomodoro-Block zu starten.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            'Der <strong>Online-Wecker</strong> von TimerHaven ist für Menschen gemacht, die Pünktlichkeit ohne aufdringliche Werbung, lästige Paywalls oder privatsphäreverletzendes Tracking verlangen. Ob sanfter Weckruf am Morgen, Erinnerung an ein Medikament oder ein fester Stopp für deine Deep-Work-Sitzungen: Unser Wecker liefert zuverlässig im Browser und auf dem Handy.',
    },
}

LOC['el'] = {
    'dir': 'ltr', 'locale': 'el_GR',
    'meta': {
        'title': 'Ξυπνητήρι — Διαδικτυακό ξυπνητήρι με ήχο και αναβολή | TimerHaven',
        'desc': 'Δωρεάν διαδικτυακό ξυπνητήρι με προσαρμόσιμους ήχους, επιλογές αναβολής, επαναλαμβανόμενα καθημερινά προγράμματα και ειδοποιήσεις στο παρασκήνιο. Χωρίς περισπασμούς, αξιόπιστο και ιδιωτικό.',
        'ogdesc': 'Ορίστε πολλαπλά καθημερινά ξυπνητήρια, προσαρμόστε απαλές μελωδίες ή ψηφιακά μπιπ και μη χάσετε ποτέ μια αφύπνιση ή ένα διάλειμμα συγκέντρωσης. Δωρεάν, αξιόπιστο και ιδιωτικό.',
        'twtitle': 'Ξυπνητήρι — TimerHaven',
        'twdesc': 'Ορίστε πολλαπλά καθημερινά ξυπνητήρια, προσαρμόστε ήχους και μη χάσετε μια αφύπνιση ή διάλειμμα συγκέντρωσης.',
        'ldname': 'Ξυπνητήρι TimerHaven',
        'lddesc': 'Διαδικτυακό ξυπνητήρι με προσαρμόσιμους ήχους, επιλογές αναβολής, επαναλαμβανόμενα καθημερινά προγράμματα και ειδοποιήσεις στο παρασκήνιο.',
    },
    'nodes': {
        0: 'Ξυπνητήρι — Διαδικτυακό ξυπνητήρι με ήχο και αναβολή | TimerHaven',
        3: 'Διαφήμιση',
        4: 'Πώς να χρησιμοποιήσετε το ξυπνητήρι',
        5: 'Ορίστε την ώρα:',
        6: 'Επιλέξτε ώρα, λεπτά και ΠΜ/ΜΜ.',
        7: 'Επιλέξτε ημέρες:',
        8: 'Μία φορά, καθημερινές ή καθημερινή επανάληψη.',
        9: 'Προσαρμόστε τον ήχο:',
        10: 'Δοκιμάστε και επιλέξτε απαλές μελωδίες, ψηφιακά μπιπ ή ηχητικές προειδοποιήσεις.',
        11: 'Κρατήστε την καρτέλα ανοιχτή:',
        12: 'Το ξυπνητήρι χτυπά αξιόπιστα ακόμη και αν αλλάξετε καρτέλα ή κλειδώσετε τη συσκευή σας στην εφαρμογή.',
        13: 'Συμβουλή πρωινού',
        15: 'Απαλές μελωδίες',
        17: 'Πρωινή μελωδία',
        19: 'Επιστροφή στο κύριο μενού',
        20: 'Ξυπνητήρι',
        21: 'Ιδιωτικό & εκτός σύνδεσης',
        23: 'Φόρτωση τρέχουσας ώρας...',
        24: 'Νέο ξυπνητήρι',
        30: 'ΠΜ',
        31: 'Όνομα ξυπνητηριού:',
        32: 'Ημέρες επανάληψης:',
        33: 'Μία φορά',
        35: 'Καθημερινές',
        37: 'Καθημερινά',
        38: 'Κυρ', 39: 'Δευ', 40: 'Τρι', 41: 'Τετ', 42: 'Πεμ', 43: 'Παρ', 44: 'Σαβ',
        45: 'Ήχος ξυπνητηριού:',
        46: '🔔 Απαλές μελωδίες',
        47: '⏰ Ψηφιακό μπιπ',
        48: '🎵 Πρωινή μελωδία',
        49: '⚡ Δυναμικό ραντάρ',
        50: '⭐ Διανοητικά κύματα (Pro)',
        51: '⭐ Ανατολή Lo-Fi (Pro)',
        52: 'Αναβολή:',
        53: '5 λεπτά', 54: '10 λεπτά', 55: '15 λεπτά',
        56: 'Ορισμός ξυπνητηριού',
        57: 'Τα ξυπνητήρια σας (',
        60: 'Δωρεάν πρόγραμμα: 1 ενεργό ξυπνητήρι',
        61: 'Αναβάθμιση σε TimerHaven Pro',
        62: 'Ξεκλειδώστε απεριόριστα ξυπνητήρια, απενεργοποίηση με γρίφο, διανοητικούς ήχους και γραφήματα σερί.',
        63: 'Εξερευνήστε το Pro',
        64: 'Συχνές ερωτήσεις',
        65: 'Θα χτυπήσει το ξυπνητήρι αν κλειδώσει η οθόνη;',
        66: 'Στην εγγενή εφαρμογή μας για iOS και Android, οι ειδοποιήσεις στο παρασκήνιο και οι απτικές ειδοποιήσεις ενεργοποιούνται ακόμη και με κλειδωμένη οθόνη. Στον υπολογιστή, κρατήστε την καρτέλα του προγράμματος περιήγησης ανοιχτή.',
        67: 'Μπορώ να ορίσω διαφορετικά ξυπνητήρια για το σαββατοκύριακο;',
        68: 'Ναι! Χρησιμοποιήστε τα κουμπιά ημερών παραπάνω για ξεχωριστές ώρες αφύπνισης τις καθημερινές και το σαββατοκύριακο.',
        69: 'Αποθηκεύονται τα ξυπνητήρια όταν κλείσω τη σελίδα;',
        70: 'Ναι, όλα τα ξυπνητήρια που έχετε ορίσει αποθηκεύονται με ασφάλεια στη συσκευή σας.',
        72: 'Ξύπνα!',
        73: 'Διακοπή ξυπνητηριού',
        74: 'Αναβολή (',
        76: 'λεπ.)',
        77: 'TimerHaven Pro',
        78: 'Ενισχύστε την καθημερινή σας συγκέντρωση και την κυριαρχία της ρουτίνας σας.',
        79: 'Περάστε από το δωρεάν πρόγραμμα σε εργαλεία για όσους κοιμούνται βαθιά, φοιτητές και επαγγελματίες βαθιάς εργασίας:',
        80: 'Απεριόριστα ενεργά ξυπνητήρια',
        81: '(αντί για 1 στο δωρεάν)',
        82: 'Απενεργοποίηση με μαθηματικό γρίφο',
        83: '(εγγυημένη αφύπνιση)',
        84: '15+ ηχητικά τοπία HD',
        85: '(διανοητικά beats & Lo-Fi)',
        86: 'Εβδομαδιαία analytics συγκέντρωσης & heatmaps',
        87: 'AMOLED απόλυτο μαύρο θέμα',
        88: '& προσαρμοσμένα εικονίδια',
        89: 'Εφεδρική αποθήκευση cloud',
        90: '& συγχρονισμός συσκευών',
        91: 'Πρόσβαση πρώιμων υποστηρικτών',
        93: '/ μήνα',
        94: 'ή',
        96: 'εφ’ όρου ζωής',
        97: '100% χωρίς διαφημίσεις & εγγυημένες ενημερώσεις',
        98: 'Αποκτήστε το TimerHaven Pro',
        99: 'Το απόλυτο διαδικτυακό ξυπνητήρι χωρίς περισπασμούς',
        103: 'Προσαρμοσμένη σύνθεση ήχου',
        104: 'Με το σύγχρονο Web Audio API, τα ξυπνητήρια μας παράγουν καθαρούς, ευχάριστους αρμονικούς τόνους απευθείας στη συσκευή σας, χωρίς καθυστέρηση φόρτωσης αρχείων ήχου.',
        105: 'Πλήρης συγχρονισμός κινητού',
        106: 'Το TimerHaven συνεργάζεται απρόσκοπτα με τις εφαρμογές μας για iOS και Android, συνδέοντας απευθείας τους απτικούς κινητήρες και τα εγγενή κανάλια ειδοποιήσεων της συσκευής, ώστε να μη χάνετε καμία ειδοποίηση.',
        107: '&#8962; Αρχική',
        108: '&#9201; Pomodoro',
        109: '&#9200; Χρονόμετρο εργασιών',
        110: '&#9202; Χρονόμετρο',
    },
    'attrs': {
        'Hour': 'Ώρα', 'Minute': 'Λεπτό',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'π.χ. Αφύπνιση, Βαθιά εργασία, Συνάντηση',
        'Test Sound': 'Δοκιμή ήχου', 'Close': 'Κλείσιμο',
        'Home / Back': 'Αρχική / Πίσω', 'Delete Alarm': 'Διαγραφή ξυπνητηριού',
    },
    'script': [
        ("|| 'Alarm';", "|| 'Ξυπνητήρι';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['Κυρ', 'Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ'];"),
        ("let daysText = 'Once';", "let daysText = 'Μία φορά';"),
        ("daysText = 'Every Day';", "daysText = 'Καθημερινά';"),
        ("daysText = 'Weekdays';", "daysText = 'Καθημερινές';"),
        ("el.textContent = 'Off';", "el.textContent = 'Ανενεργό';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `Σε ${hours} ώ ${mins} λ`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || 'Ξυπνητήρι!'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'Ξυπνητήρι TimerHaven'"),
        ("`Time's up! (${timeStr})`", "`Ο χρόνος τελείωσε! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[Αναβολή] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'Αποφύγετε τους απότομους δυνατούς θορύβους που ανεβάζουν την κορτιζόλη. Χρησιμοποιήστε <em>Απαλές μελωδίες</em> ή <em>Πρωινή μελωδία</em> για να ξυπνήσετε ομαλά και να περάσετε αμέσως στο πρώτο σας μπλοκ Pomodoro των 25 λεπτών.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            'Το <strong>διαδικτυακό ξυπνητήρι</strong> του TimerHaven είναι σχεδιασμένο για όσους απαιτούν συνέπεια χωρίς ενοχλητικές διαφημίσεις, χωρίς paywalls και χωρίς παρακολούθηση που παραβιάζει την ιδιωτικότητα. Είτε χρειάζεστε ένα απαλό πρωινό ξύπνημα, είτε υπενθύμιση φαρμάκου, είτε ένα αυστηρό όριο για τις συνεδρίες βαθιάς εργασίας, το ξυπνητήρι μας προσφέρει σταθερή αξιοπιστία στο πρόγραμμα περιήγησης και στο κινητό.',
    },
}

LOC['es'] = {
    'dir': 'ltr', 'locale': 'es_ES',
    'meta': {
        'title': 'Despertador — Despertador online con sonido y posposición | TimerHaven',
        'desc': 'Despertador online gratuito con alertas de sonido personalizables, opciones de posposición, horarios diarios recurrentes y notificaciones en segundo plano. Sin distracciones, fiable y privado.',
        'ogdesc': 'Configura varias alarmas diarias, elige campanillas suaves o pitidos digitales y no te pierdas un despertar ni un intervalo de concentración. Gratis, fiable y privado.',
        'twtitle': 'Despertador — TimerHaven',
        'twdesc': 'Configura varias alarmas diarias, personaliza los sonidos y no te pierdas un despertar ni un intervalo de concentración.',
        'ldname': 'Despertador TimerHaven',
        'lddesc': 'Despertador online con alertas de sonido personalizables, opciones de posposición, horarios diarios recurrentes y notificaciones en segundo plano.',
    },
    'nodes': {
        0: 'Despertador — Despertador online con sonido y posposición | TimerHaven',
        3: 'Publicidad',
        4: 'Cómo usar el despertador',
        5: 'Elige la hora:',
        6: 'Selecciona la hora, los minutos y AM/PM.',
        7: 'Elige los días:',
        8: 'Selecciona una vez, días laborables o repetición diaria.',
        9: 'Personaliza el sonido:',
        10: 'Prueba y elige entre campanillas suaves, pitidos digitales o alertas de radar.',
        11: 'Mantén la pestaña abierta:',
        12: 'Las alarmas suenan de forma fiable aunque cambies de pestaña o bloquees el dispositivo en la app móvil.',
        13: 'Consejo matinal',
        15: 'Campanillas suaves',
        17: 'Melodía matinal',
        19: 'Volver al menú principal',
        20: 'Despertador',
        21: 'Privado y sin conexión',
        23: 'Cargando la hora actual...',
        24: 'Crear nueva alarma',
        30: 'AM',
        31: 'Nombre de la alarma:',
        32: 'Días de repetición:',
        33: 'Una vez',
        35: 'Laborables',
        37: 'Diario',
        38: 'Dom', 39: 'Lun', 40: 'Mar', 41: 'Mié', 42: 'Jue', 43: 'Vie', 44: 'Sáb',
        45: 'Sonido de alarma:',
        46: '🔔 Campanillas suaves',
        47: '⏰ Pitido digital',
        48: '🎵 Melodía matinal',
        49: '⚡ Radar energético',
        50: '⭐ Ondas binaurales (Pro)',
        51: '⭐ Amanecer Lo-Fi (Pro)',
        52: 'Posponer:',
        53: '5 minutos', 54: '10 minutos', 55: '15 minutos',
        56: 'Crear alarma',
        57: 'Tus alarmas (',
        60: 'Plan gratis: 1 alarma activa',
        61: 'Mejorar a TimerHaven Pro',
        62: 'Desbloquea alarmas ilimitadas, descarte con puzles, sonidos binaurales y gráficos de rachas.',
        63: 'Descubrir Pro',
        64: 'Preguntas frecuentes',
        65: '¿Sonará la alarma si se bloquea la pantalla?',
        66: 'En nuestra app nativa para iOS y Android, las alertas en segundo plano y las notificaciones hápticas se activan aunque la pantalla esté bloqueada. En la web de escritorio, mantén la pestaña del navegador abierta.',
        67: '¿Puedo configurar alarmas distintas para los fines de semana?',
        68: '¡Sí! Usa los botones de días de arriba para crear horas de despertar distintas entre semana y el fin de semana.',
        69: '¿Se guardan mis alarmas si cierro la página?',
        70: 'Sí, todas las alarmas configuradas se guardan de forma segura en tu dispositivo.',
        72: '¡Despierta!',
        73: 'Detener alarma',
        74: 'Posponer (',
        76: 'min)',
        77: 'TimerHaven Pro',
        78: 'Impulsa tu concentración diaria y el dominio de tu rutina.',
        79: 'Mejora desde nuestro plan gratuito para desbloquear herramientas pensadas para quien duerme profundo, estudiantes y profesionales del trabajo concentrado:',
        80: 'Alarmas activas ilimitadas',
        81: '(frente a 1 en el plan gratis)',
        82: 'Descarte con puzle matemático',
        83: '(despertar garantizado)',
        84: 'Más de 15 paisajes sonoros HD',
        85: '(binaurales y Lo-Fi)',
        86: 'Análisis semanal de concentración y mapas de calor',
        87: 'Tema negro absoluto AMOLED',
        88: 'y iconos de app personalizados',
        89: 'Copia de seguridad en la nube',
        90: 'y sincronización entre dispositivos',
        91: 'Acceso de primeros seguidores',
        93: '/ mes',
        94: 'o',
        96: 'de por vida',
        97: '100 % sin anuncios y con actualizaciones garantizadas',
        98: 'Obtener TimerHaven Pro',
        99: 'El despertador online definitivo sin distracciones',
        103: 'Síntesis de sonido personalizada',
        104: 'Con la moderna API Web Audio, nuestras alarmas generan tonos armónicos puros y agradables directamente en tu dispositivo, sin demoras de carga de archivos de audio.',
        105: 'Sincronización móvil completa',
        106: 'TimerHaven se integra sin problemas con nuestras apps para iOS y Android, conectando directamente con los motores hápticos y los canales de notificación nativos del dispositivo para que no te pierdas ninguna alerta.',
        107: '&#8962; Inicio',
        108: '&#9201; Pomodoro',
        109: '&#9200; Temporizador de tareas',
        110: '&#9202; Cronómetro',
    },
    'attrs': {
        'Hour': 'Hora', 'Minute': 'Minuto',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'p. ej. Despertar, Trabajo profundo, Reunión',
        'Test Sound': 'Probar sonido', 'Close': 'Cerrar',
        'Home / Back': 'Inicio / Atrás', 'Delete Alarm': 'Eliminar alarma',
    },
    'script': [
        ("|| 'Alarm';", "|| 'Alarma';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];"),
        ("let daysText = 'Once';", "let daysText = 'Una vez';"),
        ("daysText = 'Every Day';", "daysText = 'Diario';"),
        ("daysText = 'Weekdays';", "daysText = 'Laborables';"),
        ("el.textContent = 'Off';", "el.textContent = 'Apagada';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `En ${hours} h ${mins} min`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || '¡Alarma!'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'Alarma TimerHaven'"),
        ("`Time's up! (${timeStr})`", "`¡Se acabó el tiempo! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[Posponer] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'Evita los ruidos bruscos y repentinos que disparan el cortisol. Usa <em>Campanillas suaves</em> o <em>Melodía matinal</em> para despertarte sin sobresaltos y pasar de inmediato a tu primer bloque Pomodoro de 25 minutos.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            'El <strong>despertador online</strong> de TimerHaven está pensado para quienes exigen puntualidad sin publicidad intrusiva, sin muros de pago molestos y sin seguimiento que vulnere la privacidad. Ya necesites un despertar suave, un recordatorio de medicación o un tope firme para tus sesiones de trabajo profundo, nuestro despertador ofrece una fiabilidad sólida en tu navegador y en el móvil.',
    },
}

LOC['fr'] = {
    'dir': 'ltr', 'locale': 'fr_FR',
    'meta': {
        'title': 'Réveil — Réveil en ligne avec sonnerie et répétition | TimerHaven',
        'desc': 'Réveil en ligne gratuit avec sonneries personnalisables, option de répétition, horaires quotidiens récurrents et notifications en arrière-plan. Sans distraction, fiable et respectueux de votre vie privée.',
        'ogdesc': 'Programmez plusieurs alarmes quotidiennes, choisissez des carillons doux ou des bips numériques et ne manquez plus un réveil ni un intervalle de concentration. Gratuit, fiable et privé.',
        'twtitle': 'Réveil — TimerHaven',
        'twdesc': 'Programmez plusieurs alarmes quotidiennes, personnalisez les sonneries et ne manquez plus un réveil ni un intervalle de concentration.',
        'ldname': 'Réveil TimerHaven',
        'lddesc': 'Réveil en ligne avec sonneries personnalisables, option de répétition, horaires quotidiens récurrents et notifications en arrière-plan.',
    },
    'nodes': {
        0: 'Réveil — Réveil en ligne avec sonnerie et répétition | TimerHaven',
        3: 'Publicité',
        4: 'Comment utiliser le réveil',
        5: 'Choisir l’heure :',
        6: 'Sélectionnez l’heure, les minutes et AM/PM.',
        7: 'Choisir les jours :',
        8: 'Choisissez une fois, les jours ouvrés ou une répétition quotidienne.',
        9: 'Personnaliser le son :',
        10: 'Testez et choisissez parmi des carillons doux, des bips numériques ou des alertes radar.',
        11: 'Garder l’onglet ouvert :',
        12: 'L’alarme sonne de façon fiable même si vous changez d’onglet ou verrouillez votre appareil dans l’application mobile.',
        13: 'Astuce du matin',
        15: 'Carillons doux',
        17: 'Mélodie du matin',
        19: 'Retour au menu principal',
        20: 'Réveil',
        21: 'Privé et hors ligne',
        23: 'Chargement de l’heure actuelle...',
        24: 'Créer une nouvelle alarme',
        30: 'AM',
        31: 'Nom de l’alarme :',
        32: 'Jours de répétition :',
        33: 'Une fois',
        35: 'Jours ouvrés',
        37: 'Tous les jours',
        38: 'Dim', 39: 'Lun', 40: 'Mar', 41: 'Mer', 42: 'Jeu', 43: 'Ven', 44: 'Sam',
        45: 'Son de l’alarme :',
        46: '🔔 Carillons doux',
        47: '⏰ Bip numérique',
        48: '🎵 Mélodie du matin',
        49: '⚡ Radar énergique',
        50: '⭐ Ondes binaurales (Pro)',
        51: '⭐ Aube Lo-Fi (Pro)',
        52: 'Répétition :',
        53: '5 minutes', 54: '10 minutes', 55: '15 minutes',
        56: 'Régler l’alarme',
        57: 'Vos alarmes (',
        60: 'Offre gratuite : 1 alarme active',
        61: 'Passer à TimerHaven Pro',
        62: 'Débloquez des alarmes illimitées, la désactivation par énigme, les sons binauraux et les graphiques de séries.',
        63: 'Découvrir Pro',
        64: 'Questions fréquentes',
        65: 'L’alarme sonne-t-elle si mon écran se verrouille ?',
        66: 'Dans notre application native iOS et Android, les alertes en arrière-plan et les notifications haptiques se déclenchent même écran verrouillé. Sur le web, gardez l’onglet du navigateur ouvert.',
        67: 'Puis-je configurer des alarmes différentes le week-end ?',
        68: 'Oui ! Utilisez les sélecteurs de jours ci-dessus pour créer des heures de réveil distinctes en semaine et le week-end.',
        69: 'Mes alarmes sont-elles conservées si je ferme la page ?',
        70: 'Oui, toutes les alarmes configurées sont stockées en sécurité sur votre appareil.',
        72: 'Debout !',
        73: 'Arrêter l’alarme',
        74: 'Répéter (',
        76: 'min)',
        77: 'TimerHaven Pro',
        78: 'Boostez votre concentration quotidienne et la maîtrise de votre routine.',
        79: 'Passez de notre offre gratuite à des outils conçus pour les gros dormeurs, les étudiants et les professionnels du travail profond :',
        80: 'Alarmes actives illimitées',
        81: '(contre 1 en offre gratuite)',
        82: 'Désactivation par énigme mathématique',
        83: '(réveil garanti)',
        84: 'Plus de 15 paysages sonores HD',
        85: '(binaural et Lo-Fi)',
        86: 'Analyses hebdomadaires de concentration et cartes de chaleur',
        87: 'Thème noir absolu AMOLED',
        88: 'et icônes d’application personnalisées',
        89: 'Sauvegarde cloud',
        90: 'et synchronisation multi-appareils',
        91: 'Accès aux premiers soutiens',
        93: '/ mois',
        94: 'ou',
        96: 'à vie',
        97: '100 % sans publicité et mises à jour garanties',
        98: 'Obtenir TimerHaven Pro',
        99: 'Le réveil en ligne ultime sans distraction',
        103: 'Synthèse sonore personnalisée',
        104: 'Grâce à l’API Web Audio moderne, nos alarmes génèrent des tonalités harmoniques pures et agréables directement dans votre appareil, sans aucun délai de chargement de fichier audio.',
        105: 'Synchronisation mobile complète',
        106: 'TimerHaven s’intègre parfaitement à nos applications iOS et Android, en se connectant directement aux moteurs haptiques et aux canaux de notification natifs de l’appareil pour que vous ne manquiez aucune alerte.',
        107: '&#8962; Accueil',
        108: '&#9201; Pomodoro',
        109: '&#9200; Minuteur de tâches',
        110: '&#9202; Chronomètre',
    },
    'attrs': {
        'Hour': 'Heure', 'Minute': 'Minute',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'ex. Réveil, Travail profond, Réunion',
        'Test Sound': 'Tester le son', 'Close': 'Fermer',
        'Home / Back': 'Accueil / Retour', 'Delete Alarm': 'Supprimer l’alarme',
    },
    'script': [
        ("|| 'Alarm';", "|| 'Alarme';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['Dim', 'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam'];"),
        ("let daysText = 'Once';", "let daysText = 'Une fois';"),
        ("daysText = 'Every Day';", "daysText = 'Tous les jours';"),
        ("daysText = 'Weekdays';", "daysText = 'Jours ouvrés';"),
        ("el.textContent = 'Off';", "el.textContent = 'Inactive';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `Dans ${hours} h ${mins} min`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || 'Alarme !'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'Réveil TimerHaven'"),
        ("`Time's up! (${timeStr})`", "`Temps écoulé ! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[Répéter] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'Évitez les bruits brusques et soudains qui font grimper le cortisol. Utilisez <em>Carillons doux</em> ou <em>Mélodie du matin</em> pour vous réveiller en douceur et enchaîner immédiatement sur votre premier bloc Pomodoro de 25 minutes.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            'Le <strong>réveil en ligne</strong> de TimerHaven est conçu pour celles et ceux qui exigent de la ponctualité sans publicité intrusive, sans paywalls pénibles et sans traçage attentatoire à la vie privée. Qu’il s’agisse d’un réveil en douceur, d’un rappel de médicament ou d’une limite ferme pour vos sessions de travail profond, notre réveil offre une fiabilité à toute épreuve dans votre navigateur et sur mobile.',
    },
}

LOC['ru'] = {
    'dir': 'ltr', 'locale': 'ru_RU',
    'meta': {
        'title': 'Будильник — онлайн-будильник со звуком и отложенным сигналом | TimerHaven',
        'desc': 'Бесплатный онлайн-будильник с настраиваемыми звуками, отложенным сигналом, повторяющимися расписаниями и фоновыми уведомлениями. Без отвлечений, надёжно и приватно.',
        'ogdesc': 'Ставьте несколько будильников в день, выбирайте мягкие перезвоны или цифровые сигналы и не пропускайте подъём или блок концентрации. Бесплатно, надёжно и приватно.',
        'twtitle': 'Будильник — TimerHaven',
        'twdesc': 'Ставьте несколько будильников в день, настраивайте звуки и не пропускайте подъём или блок концентрации.',
        'ldname': 'Будильник TimerHaven',
        'lddesc': 'Онлайн-будильник с настраиваемыми звуками, отложенным сигналом, повторяющимися расписаниями и фоновыми уведомлениями.',
    },
    'nodes': {
        0: 'Будильник — онлайн-будильник со звуком и отложенным сигналом | TimerHaven',
        3: 'Реклама',
        4: 'Как пользоваться будильником',
        5: 'Укажите время:',
        6: 'Выберите часы, минуты и AM/PM.',
        7: 'Выберите дни:',
        8: 'Один раз, по будням или ежедневно.',
        9: 'Настройте звук:',
        10: 'Проверьте и выберите мягкие перезвоны, цифровые сигналы или радарные оповещения.',
        11: 'Оставьте вкладку открытой:',
        12: 'Будильник срабатывает надёжно, даже если вы переключите вкладку или заблокируете устройство в мобильном приложении.',
        13: 'Утренний совет',
        15: 'Мягкие перезвоны',
        17: 'Утренняя мелодия',
        19: 'Назад в главное меню',
        20: 'Будильник',
        21: 'Приватно и офлайн',
        23: 'Загрузка текущего времени...',
        24: 'Создать новый будильник',
        30: 'AM',
        31: 'Название:',
        32: 'Дни повтора:',
        33: 'Один раз',
        35: 'По будням',
        37: 'Ежедневно',
        38: 'Вс', 39: 'Пн', 40: 'Вт', 41: 'Ср', 42: 'Чт', 43: 'Пт', 44: 'Сб',
        45: 'Звук будильника:',
        46: '🔔 Мягкие перезвоны',
        47: '⏰ Цифровой сигнал',
        48: '🎵 Утренняя мелодия',
        49: '⚡ Энергичный радар',
        50: '⭐ Бинуральные волны (Pro)',
        51: '⭐ Lo-Fi рассвет (Pro)',
        52: 'Отложить:',
        53: '5 минут', 54: '10 минут', 55: '15 минут',
        56: 'Поставить будильник',
        57: 'Ваши будильники (',
        60: 'Бесплатный план: 1 активный будильник',
        61: 'Перейти на TimerHaven Pro',
        62: 'Откройте безлимитные будильники, отключение через головоломку, бинуральные звуки и графики серий.',
        63: 'Узнать о Pro',
        64: 'Частые вопросы',
        65: 'Сработает ли будильник, если экран заблокирован?',
        66: 'В нашем нативном приложении для iOS и Android фоновые и тактильные уведомления срабатывают даже при заблокированном экране. В веб-версии держите вкладку браузера открытой.',
        67: 'Можно ли задать отдельные будильники на выходные?',
        68: 'Да! Используйте кнопки выбора дней выше, чтобы задать отдельное время подъёма для будней и выходных.',
        69: 'Сохраняются ли будильники при закрытии страницы?',
        70: 'Да, все настроенные будильники надёжно хранятся на вашем устройстве.',
        72: 'Просыпайтесь!',
        73: 'Выключить будильник',
        74: 'Отложить (',
        76: 'мин)',
        77: 'TimerHaven Pro',
        78: 'Усильте ежедневную концентрацию и освоение рутины.',
        79: 'Перейдите с бесплатного тарифа на инструменты для тех, кто крепко спит, студентов и специалистов глубокой работы:',
        80: 'Безлимитные активные будильники',
        81: '(против 1 в бесплатном плане)',
        82: 'Отключение через математическую головоломку',
        83: '(гарантированный подъём)',
        84: '15+ HD звуковых пространств',
        85: '(бинуральные биты и Lo-Fi)',
        86: 'Недельная аналитика концентрации и тепловые карты',
        87: 'AMOLED тема «абсолютно чёрный»',
        88: 'и свои иконки приложения',
        89: 'Облачная резервная копия',
        90: 'и синхронизация между устройствами',
        91: 'Доступ для ранних сторонников',
        93: '/ месяц',
        94: 'или',
        96: 'навсегда',
        97: '100% без рекламы и гарантированные обновления',
        98: 'Получить TimerHaven Pro',
        99: 'Лучший онлайн-будильник без отвлечений',
        103: 'Настраиваемый синтез звука',
        104: 'Благодаря современному Web Audio API наши будильники создают чистые, приятные гармонические тоны прямо на вашем устройстве — без задержек на загрузку аудиофайлов.',
        105: 'Полная синхронизация с телефоном',
        106: 'TimerHaven тесно интегрируется с нашими приложениями для iOS и Android и напрямую подключается к тактильным двигателям и системным каналам уведомлений устройства, чтобы вы не пропустили сигнал.',
        107: '&#8962; Главная',
        108: '&#9201; Pomodoro',
        109: '&#9200; Таймер задач',
        110: '&#9202; Секундомер',
    },
    'attrs': {
        'Hour': 'Часы', 'Minute': 'Минуты',
        'e.g. Morning Wake-Up, Deep Work, Meeting': 'напр. Подъём, Глубокая работа, Встреча',
        'Test Sound': 'Проверить звук', 'Close': 'Закрыть',
        'Home / Back': 'Главная / Назад', 'Delete Alarm': 'Удалить будильник',
    },
    'script': [
        ("|| 'Alarm';", "|| 'Будильник';"),
        ("const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];",
         "const dayNames = ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];"),
        ("let daysText = 'Once';", "let daysText = 'Один раз';"),
        ("daysText = 'Every Day';", "daysText = 'Ежедневно';"),
        ("daysText = 'Weekdays';", "daysText = 'По будням';"),
        ("el.textContent = 'Off';", "el.textContent = 'Выкл.';"),
        ("el.textContent = `In ${hours}h ${mins}m`;", "el.textContent = `Через ${hours} ч ${mins} мин`;"),
        ("alarm.label || 'Alarm!'", "alarm.label || 'Будильник!'"),
        ("alarm.label || 'TimerHaven Alarm'", "alarm.label || 'Будильник TimerHaven'"),
        ("`Time's up! (${timeStr})`", "`Время вышло! (${timeStr})`"),
        ("`[Snooze] ${activeRingingAlarm.label}`", "`[Отложить] ${activeRingingAlarm.label}`"),
    ],
    'paras': {
        'style="font-size: 0.9rem; line-height: 1.6; color: #475569;"':
            'Избегайте резких громких звуков, которые повышают кортизол. Используйте <em>Мягкие перезвоны</em> или <em>Утреннюю мелодию</em>, чтобы просыпаться плавно и сразу переходить к первому 25-минутному блоку Pomodoro.',
        'style="line-height: 1.8; color: #4b5563; font-size: 1.05rem;"':
            '<strong>Онлайн-будильник</strong> TimerHaven создан для тех, кому важна пунктуальность без навязчивой рекламы, надоедливых пейволов и слежки, нарушающей приватность. Нужен ли вам мягкий утренний подъём, напоминание о лекарстве или жёсткая граница для сессий глубокой работы — наш будильник работает надёжно в браузере и на телефоне.',
    },
}


# --------------------------------------------------------------------------
def text_nodes(html):
    """(parts, [(node_index, part_index)], blocks) for a stashed document.

    Indexing counts every non-empty non-tag part, including the @@B<n>@@ markers,
    so the numbers match the list the translations were authored against.
    """
    blocks = []

    def stash(m):
        blocks.append(m.group(0))
        return f'@@B{len(blocks) - 1}@@'

    tmp = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', stash, html, flags=re.S | re.I)
    parts = re.split(r'(<[^>]*>)', tmp)
    out = []
    for i, p in enumerate(parts):
        if p.startswith('<') or not p.strip():
            continue
        out.append((len(out), i))
    return parts, out, blocks


def node_texts(html):
    """{node_index: raw text} for a document."""
    parts, nodes, _ = text_nodes(html)
    return {idx: parts[pi] for idx, pi in nodes}


def unstash(html, blocks):
    for n, b in enumerate(blocks):
        html = html.replace(f'@@B{n}@@', b)
    if '@@B' in html:
        raise SystemExit('unrestored block marker remains')
    return html


def localize(src, lang):
    cfg = LOC[lang]
    html = src

    # 1. head: canonical, lang attribute, title, description, social + schema
    html = html.replace(
        '<link rel="canonical" href="https://timerhaven.com/alarm.html" />',
        f'<link rel="canonical" href="https://timerhaven.com/alarm-{lang}.html" />')
    html = html.replace(
        '<meta property="og:url" content="https://timerhaven.com/alarm.html">',
        f'<meta property="og:url" content="https://timerhaven.com/alarm-{lang}.html">')
    html = html.replace('<html lang="en">', f'<html lang="{lang}" dir="{cfg["dir"]}">')
    if cfg['dir'] == 'rtl':
        html = html.replace('dir="ltr"', 'dir="rtl"')

    html = re.sub(r'<title>.*?</title>',
                  lambda m: f'<title>{cfg["meta"]["title"]}</title>', html, count=1, flags=re.S)
    html = re.sub(r'(<meta name="description"\s*\n?\s*content=").*?(">)',
                  lambda m: m.group(1) + cfg['meta']['desc'] + '"/>', html, count=1, flags=re.S)
    html = re.sub(r'(<meta property="og:title" content=").*?(">)',
                  lambda m: m.group(1) + cfg['meta']['title'] + '">',
                  html, count=1)
    html = re.sub(r'(<meta property="og:description" content=").*?(">)',
                  lambda m: m.group(1) + cfg['meta']['ogdesc'] + '">', html, count=1)
    html = re.sub(r'(<meta property="og:locale" content=").*?(">)',
                  lambda m: m.group(1) + cfg['locale'] + '">', html, count=1)
    html = re.sub(r'(<meta name="twitter:title" content=").*?(">)',
                  lambda m: m.group(1) + cfg['meta']['twtitle'] + '">', html, count=1)
    html = re.sub(r'(<meta name="twitter:description" content=").*?(">)',
                  lambda m: m.group(1) + cfg['meta']['twdesc'] + '">', html, count=1)
    html = html.replace('"name": "TimerHaven Alarm Clock"', f'"name": "{cfg["meta"]["ldname"]}"')
    html = html.replace(
        '"description": "Online alarm clock with customizable sound alerts, snooze options, recurring daily schedules, and background notifications."',
        f'"description": "{cfg["meta"]["lddesc"]}"')
    html = html.replace('"operatingSystem": "Web, iOS, Android"',
                        '"operatingSystem": "Web, iOS, Android"')

    # 2. attributes
    for eng, loc in cfg['attrs'].items():
        html = html.replace(f'placeholder="{eng}"', f'placeholder="{loc}"')
        html = html.replace(f'aria-label="{eng}"', f'aria-label="{loc}"')
        html = html.replace(f'title="{eng}"', f'title="{loc}"')

    # 3. script literals (done before node splitting so markers stay intact)
    for old, new in cfg['script']:
        if old not in html:
            raise SystemExit(f'[{lang}] script literal not found: {old!r}')
        html = html.replace(old, new)

    # 4. text nodes, by index
    parts, nodes, blocks = text_nodes(html)
    by_idx = {idx: pi for idx, pi in nodes}
    missing = [i for i in cfg['nodes'] if i not in by_idx]
    if missing:
        raise SystemExit(f'[{lang}] node indices out of range: {missing}')
    replaced = 0
    for idx, text in cfg['nodes'].items():
        pi = by_idx[idx]
        p = parts[pi]
        lead = p[:len(p) - len(p.lstrip())]
        trail = p[len(p.rstrip()):]
        parts[pi] = lead + text + trail
        replaced += 1
    html = unstash(''.join(parts), blocks)

    # every authored node must have landed exactly where intended
    landed = node_texts(html)
    if len(landed) != len(nodes):
        raise SystemExit(f'[{lang}] node count changed: {len(nodes)} -> {len(landed)}')
    for idx, text in cfg['nodes'].items():
        if landed[idx].strip() != text.strip():
            raise SystemExit(
                f'[{lang}] node {idx} did not apply: {landed[idx].strip()!r}')

    # 5. whole paragraphs that wrap <em>/<strong> mid-sentence
    for style, body in cfg['paras'].items():
        pat = re.compile(r'(<p\s+' + re.escape(style) + r'>)\s*.*?\s*(</p>)', re.S)
        html, n = pat.subn(lambda m: m.group(1) + '\n            ' + body + '\n          ' + m.group(2),
                           html, count=1)
        if n != 1:
            raise SystemExit(f'[{lang}] paragraph not replaced: {style}')

    return html, replaced


def main():
    path = os.path.join(G.ROOT, SRC)
    with io.open(path, encoding='utf-8', newline='') as fh:
        src = fh.read()

    for lang in LANGS:
        html, n = localize(src, lang)
        out = os.path.join(G.ROOT, f'alarm-{lang}.html')
        if DRY:
            print(f'[dry-run] alarm-{lang}.html  nodes={n}  bytes={len(html)}')
            continue
        with io.open(out, 'w', encoding='utf-8', newline='') as fh:
            fh.write(html)
        print(f'wrote alarm-{lang}.html  nodes={n}  bytes={len(html)}')


if __name__ == '__main__':
    main()
