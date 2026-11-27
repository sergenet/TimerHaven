#!/usr/bin/env python3
"""localize_countdown.py — build countdown-fr.html from countdown-en.html.

The full-screen event countdown shipped in six languages; French was never written,
so countdown-ar/de/el/es/ru each published a group with a hole in it and none of
them could name a French twin.

countdown-en.html is the only member on the current revision - the other five are
an older, shorter build (54 text nodes against 71) that predates the author byline,
the Start/Pause controls, the footer and the tool grid. Translating the current page
therefore makes French the most complete member of the group, which is preferable to
copying a stale layout.

Two things are not simple text and are handled explicitly:

  * The page carries a client-side i18n table (countdownTranslations) containing
    English only, and getLang() falls back to a hardcoded 'en'. Left alone, the
    script would repaint a translated page in English as soon as it loaded, so the
    French page gets its own fr entry and resolves its language from <html lang>.

  * The tool grid and the "read full guide" links point at the English pages. The
    German build links its grid to *-de.html, so French follows that convention.

Replacements are keyed to positions in the ordered list of text nodes, so the
repeated "Read full guide", the bare "." and the arrow glyphs cannot be applied to
the wrong place.

Run from the repository root: python scripts/localize_countdown.py [--dry-run]
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _i18n_groups as G

DRY = '--dry-run' in sys.argv
SRC = 'countdown-en.html'
OUT = 'countdown-fr.html'
LANG = 'fr'

# Tool grid: English stem -> existing French page. Only applied inside the grid.
TOOL_HREFS = [
    'timer', 'stopwatch', 'pomodoro', 'unit-converter', 'weather', 'world-clock',
    'calendar', 'clipboard-manager', 'countdown', 'currency', 'focus-music',
    'habit-tracker', 'meeting-planner', 'notes', 'password-generator',
]

META = {
    'title': 'Horloge de compte à rebours plein écran pour événements | TimerHaven',
    'desc': ("Créez de magnifiques comptes à rebours personnalisables pour n’importe quel "
             "événement. Notre horloge de compte à rebours plein écran et soignée est parfaite "
             "pour les salles de classe, les présentations et les lancements de produits."),
    'ogdesc': ("Créez de magnifiques comptes à rebours personnalisables pour n’importe quel "
               "événement. Notre horloge de compte à rebours plein écran et soignée est parfaite "
               "pour les salles de classe, les présentations et les lancements de produits."),
    'twtitle': 'Horloge de compte à rebours plein écran pour événements | TimerHaven',
    'twdesc': ("Créez de magnifiques comptes à rebours personnalisables pour n’importe quel "
               "événement. Notre horloge de compte à rebours plein écran et soignée est parfaite "
               "pour les salles de classe, les présentations et les lancements de produits."),
    'locale': 'fr_FR',
    'ldheadline': 'Minuteur de compte à rebours — minuteurs pour événements et échéances',
    'lddesc': ('Minuteur de compte à rebours pour planifier de courtes tâches, des réunions et '
               'des échéances. Inclut pause/reprise et des commandes simples.'),
}

# Ordered text nodes of countdown-en.html. Keys omitted are left untouched
# (arrow glyphs, the clock placeholder, separators, script markers).
NODES = {
    0: 'Horloge de compte à rebours plein écran pour événements | TimerHaven',
    4: '← Retour au menu principal',
    5: 'Lancer un minuteur rapide —',
    6: 'Lire le guide complet',
    7: 'Minuteur de compte à rebours',
    8: 'Lire le guide complet',
    9: ('Créez l’attente ou gérez le temps avec élégance. Fixez une date ou une durée cible et '
        'affichez une horloge de compte à rebours sobre et soignée pour votre prochaine '
        'présentation, votre sprint ou un grand événement de votre vie.'),
    10: 'Par Serge Shammas',
    11: '· Dernière mise à jour :',
    12: '6 janv. 2026',
    13: 'Minutes :',
    16: 'Secondes :',
    20: 'Démarrer',
    21: 'Pause',
    22: 'Réinitialiser',
    23: 'FAQ',
    25: 'Publicité',
    26: 'TimerHaven est votre destination pour le',
    27: 'minuteur de compte à rebours d’événement',
    28: 'et d’autres',
    29: 'outils de productivité respectueux de la vie privée',
    31: '&copy; 2025 TimerHaven. Tous les outils sont gratuits et respectent votre vie privée.',
    32: 'Politique de confidentialité',
    34: 'Conditions',
    36: 'Tarifs',
    38: 'Contact',
    39: 'Minuteur de compte à rebours',
    40: ('Un outil qui compte à rebours à partir d’une heure ou d’une date précise pour signaler '
         'le début ou la fin d’un événement.'),
    41: 'Histoire',
    42: ('Le décompte à rebours a été popularisé par le réalisateur Fritz Lang dans le film '
         '« Femme sur la Lune » (1929) pour créer une tension dramatique. Il a ensuite été adopté '
         'par la NASA pour les missions Apollo.'),
    43: 'Comment l’utiliser',
    44: 'Définissez la date et l’heure cibles.',
    45: 'Lancez le compte à rebours.',
    46: 'L’outil vous alerte lorsque le temps atteint zéro.',
    47: 'Section Astuce',
    48: '🚀 Astuce :',
    49: ('"Utilisez le décompte « T-Minus » pour les lancements de grands projets afin de '
         'synchroniser les actions de l’équipe dans une séquence minutée."'),
    50: 'Autres outils de productivité gratuits',
    51: 'Minuteur de tâches',
    52: 'Chronomètre',
    53: 'Pomodoro',
    54: 'Convertisseur d’unités',
    55: 'Météo',
    56: 'Horloge mondiale',
    57: 'Calendrier',
    58: 'Presse-papiers',
    59: 'Compte à rebours',
    60: 'Convertisseur de devises',
    61: 'Musique de concentration',
    62: 'Suivi des habitudes',
    63: 'Planificateur de réunions',
    64: 'Notes',
    65: 'Mots de passe',
    66: '&#8962; Accueil',
    67: '&#8592; Retour',
}

FR_TABLE = '''    fr: {
      "back-link": "← Retour au menu principal",
      "tool-title": "Minuteur de compte à rebours",
      "tool-help": "Réglez un compte à rebours pour vos échéances, événements ou réunions.",
      "minutes": "Minutes",
      "seconds": "Secondes",
      "start": "Démarrer",
      "pause": "Pause",
      "resume": "Reprendre",
      "reset": "Réinitialiser",
      "display": "00:00",
      "alert-end": "Temps écoulé !",
      "faq-title": "FAQ",
      "faq-list": `<li><b>Le minuteur continue-t-il si je change d’onglet ?</b> Oui, tant que cette page reste ouverte.</li>
        <li><b>Puis-je régler un minuteur de plusieurs heures ?</b> Saisissez autant de minutes que nécessaire.</li>
        <li><b>Puis-je mettre le minuteur en pause ?</b> Oui, utilisez le bouton « Pause ».</li>`,
      "howto-article-btn": "Lire le guide complet",
      "howto-article-link": "/fr/countdown/countdown-index.html"
    }'''

ALTS = [('ar', 'countdown-ar.html'), ('de', 'countdown-de.html'), ('el', 'countdown-el.html'),
        ('es', 'countdown-es.html'), ('fr', 'countdown-fr.html'), ('ru', 'countdown-ru.html'),
        ('en', 'countdown-en.html')]


def text_nodes(html):
    """(parts, [(node_index, part_index)], blocks); markers count as nodes."""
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


def unstash(html, blocks):
    for n, b in enumerate(blocks):
        html = html.replace(f'@@B{n}@@', b)
    if '@@B' in html:
        raise SystemExit('unrestored block marker remains')
    return html


def node_texts(html):
    parts, nodes, _ = text_nodes(html)
    return {idx: parts[pi] for idx, pi in nodes}


def build(src):
    html = src

    # ---- head -------------------------------------------------------------
    html = html.replace('<html lang="en">', f'<html lang="{LANG}">', 1)
    html = re.sub(r'<title>.*?</title>',
                  lambda m: f'<title>{META["title"]}</title>', html, count=1, flags=re.S)
    html = re.sub(r'(<meta name="description"\s+content=")[^"]*(")',
                  lambda m: m.group(1) + META['desc'] + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                  lambda m: m.group(1) + META['title'] + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
                  lambda m: m.group(1) + META['ogdesc'] + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:url" content=")[^"]*(")',
                  lambda m: m.group(1) + f'https://timerhaven.com/{OUT}' + m.group(2), html, count=1)
    html = re.sub(r'(<meta property="og:locale" content=")[^"]*(")',
                  lambda m: m.group(1) + META['locale'] + m.group(2), html, count=1)
    html = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")',
                  lambda m: m.group(1) + META['twtitle'] + m.group(2), html, count=1)
    html = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")',
                  lambda m: m.group(1) + META['twdesc'] + m.group(2), html, count=1)
    html = html.replace('<link rel="canonical" href="https://timerhaven.com/countdown-en.html" />',
                        f'<link rel="canonical" href="https://timerhaven.com/{OUT}" />')
    html = html.replace('"headline":"Countdown Timer — Set timers for events and deadlines"',
                        f'"headline":"{META["ldheadline"]}"')
    html = html.replace(
        '"description":"Countdown Timer for scheduling short tasks, meetings and deadlines. '
        'Includes pause/resume and simple user controls."',
        f'"description":"{META["lddesc"]}"')
    html = html.replace('"@id":"https://timerhaven.com/countdown-en.html"',
                        f'"@id":"https://timerhaven.com/{OUT}"')

    # ---- links ------------------------------------------------------------
    html = html.replace('/en/countdown-timer/countdown-index.html',
                        '/fr/countdown/countdown-index.html')

    # tool grid only: localise the English tool stems
    gi = html.find('Autres outils') if 'Autres outils' in html else html.find('More Free Productivity Tools')
    if gi < 0:
        raise SystemExit('tool grid anchor not found')
    head, tail = html[:gi], html[gi:]
    for stem in TOOL_HREFS:
        if os.path.exists(os.path.join(G.ROOT, f'{stem}-fr.html')):
            tail = tail.replace(f'href="{stem}.html"', f'href="{stem}-fr.html"')
    html = head + tail

    # ---- script i18n table + language resolution ---------------------------
    # By now the en entry's link has already been localised by the global href
    # replacement above, so this anchor is the tail of the en object.
    anchor = re.compile(
        r'("howto-article-link": "/fr/countdown/countdown-index\.html")\r?\n'
        r'(\s*)\}\r?\n(\s*)\};', re.S)
    html, n = anchor.subn(
        lambda m: m.group(1) + '\n    },\n' + FR_TABLE + '\n  };', html, count=1)
    if n != 1:
        raise SystemExit('countdownTranslations en entry not found')
    html = re.sub(
        r"function getLang\(\)\s*\{\s*try \{ return \(localStorage\.getItem\('timerhavenLang'\) \|\| 'en'\)\.slice\(0,2\); \} catch\(e\) \{ return 'en'; \}\s*\}",
        "function getLang() {\n"
        "    try { return (document.documentElement.lang || 'fr').slice(0,2); } catch(e) { return 'fr'; }\n"
        "  }",
        html, count=1)
    if 'document.documentElement.lang' not in html:
        raise SystemExit('getLang() was not rewritten')

    # ---- text nodes --------------------------------------------------------
    parts, nodes, blocks = text_nodes(html)
    by_idx = {idx: pi for idx, pi in nodes}
    missing = [i for i in NODES if i not in by_idx]
    if missing:
        raise SystemExit(f'node indices out of range: {missing}')
    for idx, text in NODES.items():
        pi = by_idx[idx]
        p = parts[pi]
        lead = p[:len(p) - len(p.lstrip())]
        trail = p[len(p.rstrip()):]
        parts[pi] = lead + text + trail
    html = unstash(''.join(parts), blocks)

    landed = node_texts(html)
    if len(landed) != len(nodes):
        raise SystemExit(f'node count changed: {len(nodes)} -> {len(landed)}')
    for idx, text in NODES.items():
        if landed[idx].strip() != text.strip():
            raise SystemExit(f'node {idx} did not apply: {landed[idx].strip()!r}')

    # ---- hreflang cluster --------------------------------------------------
    html = re.sub(r'[ \t]*<link rel="alternate" hreflang="[^"]+" href="[^"]+">\r?\n?', '', html)
    block = '\n'.join(f'  <link rel="alternate" hreflang="{l}" href="https://timerhaven.com/{u}">'
                      for l, u in ALTS)
    block += '\n  <link rel="alternate" hreflang="x-default" href="https://timerhaven.com/countdown-en.html">'
    i = html.lower().find('</head>')
    html = html[:i].rstrip() + '\n' + block + '\n' + html[i:]

    return html


def main():
    with io.open(os.path.join(G.ROOT, SRC), encoding='utf-8', newline='') as fh:
        src = fh.read()
    html = build(src)
    if DRY:
        print(f'[dry-run] {OUT}  bytes={len(html)}')
        return
    with io.open(os.path.join(G.ROOT, OUT), 'w', encoding='utf-8', newline='') as fh:
        fh.write(html)
    print(f'wrote {OUT}  bytes={len(html)}')


if __name__ == '__main__':
    main()
