#!/usr/bin/env node
/**
 * Builds the payload that ships inside the TimerHaven app.
 *
 * The website directory (TimerHaven/assets/www) is 67 MB and contains 484 pages:
 * blog posts, how-to articles, 7 language copies of the marketing site and 20 MB
 * of tutorial video. The app links to none of it. Shipping the whole directory
 * was the reason the download was ~70 MB.
 *
 * This script walks out from the app's entry points and copies only the files the
 * app can actually reach:
 *
 *   index.html + 15 tools x 7 languages + privacy/contact
 *   + every local asset referenced by those pages (recursively, incl. CSS url())
 *   + a small allowlist of data files used at runtime
 *
 * Run: node scripts/build-app-bundle.js
 * Output: TimerHaven/assets/app/  (generated, git-ignored)
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const SRC = path.join(ROOT, 'TimerHaven', 'assets', 'www');
const OUT = path.join(ROOT, 'TimerHaven', 'assets', 'app');

const LANGS = ['en', 'fr', 'es', 'de', 'ru', 'el', 'ar'];
// Entry page stems: each tool needs <stem>-<lang>.html in the source. They have to
// match the real filenames. 'clipboard' kept requiring clipboard-*.html long after
// those pages were renamed to clipboard-manager-*.html, so every build reported
// seven missing entry pages and exited non-zero.
const TOOLS = [
  'alarm', 'calendar', 'clipboard-manager', 'countdown', 'currency', 'focus-music', 'habit-tracker',
  'meeting-planner', 'notes', 'password-generator', 'pomodoro', 'stopwatch',
  'timer', 'unit-converter', 'weather', 'world-clock',
];

// Tools whose English page is not a -en twin. The alarm clock is published as
// alarm.html itself, and alarm-en.html never existed: the seven files once shipped
// under that name were byte-identical copies of the English page, so requiring it
// only ever bundled a duplicate.
const NO_EN_TWIN = new Set(['alarm']);

// Files that are fetched at runtime rather than linked from markup.
const EXTRA = ['world-cities.json'];

// Pages whose bundled copy is taken from a different source file. The app's privacy
// link must open a policy that describes the app (no ads, no analytics, data kept on
// the device), while timerhaven.com keeps its website policy at /privacy.html.
const PAGE_OVERRIDES = { 'privacy.html': 'app-privacy.html' };

// Copied wholesale: small, and their contents are resolved at runtime.
const ALWAYS_COPY_DIRS = ['assets/css', 'assets/js', 'assets/data'];

// Website-only scripts. The site pages are served from timerhaven.com, where ads and
// analytics are legitimate; inside the app they would run from a local file:// origin,
// so they are stripped from the bundled copies (and consent.js is never copied).
const SKIP_FILES = new Set(['assets/js/consent.js']);
const THIRD_PARTY_RE = /googletagmanager|googlesyndication|adsbygoogle|dataLayer|gtag\s*\(|assets\/js\/consent\.js|__timerhaven_ad_client|ca-pub-\d+/i;
const WEBSITE_ONLY_RE = /\/manifests\/[^"']+|\/assets\/css\/install\.css|\/assets\/js\/install\.js|\/assets\/icons\/[^"']+|\/assets\/images\/(?:social-share-image|[a-z-]+-share-image|app-icon)\.webp|\/assets\/css\/tool-directory\.css|\/assets\/js\/tool-directory\.js/i;

// Long-form guides in the locale folders (es/task-timer/task-timer-index.html and
// the hundred-odd siblings) are articles exactly like blog posts: they belong on
// the website, so an in-app link to one lands on app-articles[-lang].html instead
// of a page the payload does not carry.
const GUIDE_RE = /^(?:en|ar|de|el|es|fr|ru)\/[a-z0-9-]+\/[a-z0-9-]+-index\.html$/;
function isArticle(rel) {
  return /(?:^|\/)blog\//.test(rel)
    || rel.startsWith('recommendations/')
    || /-(?:how-to|tips)(?:-[a-z]{2})?\.html$/.test(rel)
    || GUIDE_RE.test(rel);
}

function langOf(rel) {
  const parts = rel.split('/');
  if (parts.length > 1 && LANGS.includes(parts[0])) return parts[0];
  const m = /-(ar|de|el|es|fr|ru)\.html$/.exec(rel);
  return m ? m[1] : 'en';
}

function articlesFor(rel) {
  const lang = langOf(rel);
  return lang === 'en' ? 'app-articles.html' : 'app-articles-' + lang + '.html';
}

/** Site-relative target for a reference on `pageRel`, or null when there is none. */
function resolveRef(pageRel, url) {
  const cut = url.search(/[?#]/);
  const raw = safeDecode(cut === -1 ? url : url.slice(0, cut));
  if (!raw) return null;
  if (raw.startsWith('/')) return raw.replace(/^\/+/, '');
  return path.posix.normalize(path.posix.join(path.posix.dirname(pageRel), raw));
}

function relativeTo(pageRel, target) {
  const dir = path.posix.dirname(pageRel);
  return path.posix.relative(dir === '.' ? '' : dir, target) || path.posix.basename(target);
}

/** Point every link to an article at the in-app articles page. */
function rewriteArticles(text, pageRel) {
  const dest = relativeTo(pageRel, articlesFor(pageRel));
  const one = url => {
    const target = resolveRef(pageRel, url);
    if (!target || !isArticle(target)) return null;
    const cut = url.search(/[?#]/);
    return dest + (cut === -1 ? '' : url.slice(cut));
  };
  text = text.replace(/(<[^>]*?\b(?:href|src)\s*=\s*)(["'])([^"']*)\2/gi,
    (whole, lead, quote, url) => {
      const rel = one(url);
      return rel === null ? whole : lead + quote + rel + quote;
    });
  text = text.replace(/(<[^>]*?\b(?:srcset|imagesrcset)\s*=\s*)(["'])([^"']*)\2/gi,
    (whole, lead, quote, list) => {
      const parts = list.split(',').map(part => {
        const m = part.match(/^(\s*)(\S+)([\s\S]*)$/);
        if (!m) return part;
        const rel = one(m[2]);
        return m[1] + (rel === null ? m[2] : rel) + m[3];
      });
      return lead + quote + parts.join(',') + quote;
    });
  // Article links also live in translation tables, e.g. "howto-article-link".
  text = text.replace(/(["'])([^"'<>\s]*(?:\/(?:[a-z0-9-]+-index)|(?:[a-z0-9-]+-(?:how-to|tips))(?:-[a-z]{2})?)\.html)\1/gi,
    (whole, quote, url) => {
      const target = resolveRef(pageRel, url);
      return target && isArticle(target) ? quote + dest + quote : whole;
    });
  return text;
}

/**
 * Rewrite root-relative paths written as string literals.
 *
 * The attribute passes cannot see fetch('/world-cities.json') or
 * this.src='/assets/images/x.webp', and a leading slash resolves against the
 * device root inside the WebView, so the request failed and the tool quietly
 * fell back to a stub list.
 */
const ROOT_FILES = (() => {
  const names = new Set();
  for (const base of [SRC, OUT]) {
    try {
      for (const n of fs.readdirSync(base)) {
        if (fs.statSync(path.join(base, n)).isFile()) names.add(n);
      }
    } catch (e) { /* not built yet */ }
  }
  return names;
})();

function rewriteScriptLiterals(text, pageRel) {
  return text.replace(/(["'])(\/(?![/*])[^"'<>\s]*)\1/g, (whole, quote, url) => {
    // Server endpoints only exist on the website, so they are made absolute: the
    // in-app newsletter signup then reaches the API instead of the device root.
    if (/^\/api\//.test(url)) return quote + 'https://timerhaven.com' + url + quote;
    const rel = rewriteOneUrl(url, path.posix.dirname(pageRel));
    if (rel !== null) return quote + rel + quote;
    // A leading-slash prefix, as in '/meeting-planner-' + lang + '.html', names
    // files from the site root - the device root in the app.
    if (url.endsWith('-')) {
      const stem = url.slice(1, -1);
      if ([...ROOT_FILES].some(n => n.startsWith(stem))) {
        const dir = path.posix.dirname(pageRel);
        const up = path.posix.relative(dir === '.' ? '' : dir, '.') || '.';
        return quote + (up === '.' ? '' : up + '/') + stem + '-' + quote;
      }
    }
    return whole;
  });
}

// WKWebView refuses fetch() from a file:// origin (Chromium rejects it too), so
// every JSON loader in the tools fell back to its built-in stub. XHR is allowed
// over the granted read access, so local requests are routed through it.
const FETCH_SHIM = `<script data-timerhaven="fetch-shim">
(function () {
  if (window.__thFetchShim || typeof fetch !== 'function') return;
  var native = fetch;
  function isLocal(url) {
    return !!url && !/^(?:[a-z]+:)?\\/\\//i.test(url) && !/^(?:data|blob):/i.test(url);
  }
  window.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    if (!isLocal(url)) return native.apply(window, arguments);
    return new Promise(function (resolve, reject) {
      var x = new XMLHttpRequest();
      try { x.open((init && init.method) || 'GET', url, true); }
      catch (e) { reject(e); return; }
      x.onload = function () {
        var body = x.responseText;
        resolve({
          ok: x.status >= 200 && x.status < 300,
          status: x.status,
          url: url,
          text: function () { return Promise.resolve(body); },
          json: function () { return Promise.resolve(JSON.parse(body)); }
        });
      };
      x.onerror = function () { reject(new TypeError('Failed to fetch')); };
      try { x.send((init && init.body) || null); } catch (e) { reject(e); }
    });
  };
  window.__thFetchShim = true;
})();
</script>
`;

function injectShim(text) {
  if (text.includes('data-timerhaven="fetch-shim"')) return text;
  const head = text.toLowerCase().indexOf('</head>');
  if (head >= 0) return text.slice(0, head) + FETCH_SHIM + text.slice(head);
  return FETCH_SHIM + text;
}

const SKIP_EXT = new Set(['.mp4', '.mov', '.zip', '.jar']);

const copied = new Set();
const unresolved = [];
const stripped = [];
const sharedScripts = new Set();

function log(msg) { process.stdout.write(msg + '\n'); }

function safeDecode(p) {
  try { return decodeURIComponent(p); } catch (e) { return p; }
}

function isLocalRef(ref) {
  if (!ref) return false;
  const r = ref.trim();
  if (!r) return false;
  if (/^(?:[a-z]+:)?\/\//i.test(r)) return false;          // http:, https:, //
  if (/^(?:data|mailto|tel|javascript|blob):/i.test(r)) return false;
  if (r.startsWith('#')) return false;
  return true;
}

/** Collect local references from a file's text, by type. */
function extractRefs(file, text) {
  const refs = [];
  const ext = path.extname(file).toLowerCase();

  if (ext === '.html' || ext === '.htm') {
    const patterns = [
      /(?:href|src)\s*=\s*["']([^"']+)["']/gi,
      // srcset is split into its candidates below; capturing the whole list here
      // reported one bogus ref such as "a.webp 2x, b.webp 3x".
      /url\(\s*['"]?([^'")]+)['"]?\s*\)/gi,
    ];
    for (const re of patterns) {
      let m;
      while ((m = re.exec(text)) !== null) refs.push(m[1]);
    }
    // srcset can hold several comma separated candidates
    const srcset = /(?:srcset|imagesrcset)\s*=\s*["']([^"']+)["']/gi;
    let s;
    while ((s = srcset.exec(text)) !== null) {
      s[1].split(',').forEach(part => {
        const url = part.trim().split(/\s+/)[0];
        if (url) refs.push(url);
      });
    }
  } else if (ext === '.css') {
    const re = /url\(\s*['"]?([^'")]+)['"]?\s*\)/gi;
    let m;
    while ((m = re.exec(text)) !== null) refs.push(m[1]);
  } else if (ext === '.js') {
    // asset paths built as strings, e.g. "assets/images/foo.png"
    const re = /["']([^"']+\.(?:png|jpe?g|gif|svg|webp|json|css|woff2?|ttf))["']/gi;
    let m;
    while ((m = re.exec(text)) !== null) refs.push(m[1]);
  }
  return refs;
}

function toOut(relPath) {
  return path.join(OUT, relPath);
}

/** Drop ad/analytics script blocks and their assets from a page bundled into the app. */
function stripThirdParty(text) {
  let removed = 0;
  text = text.replace(/<script\b[\s\S]*?<\/script>/gi, block => {
    if (!THIRD_PARTY_RE.test(block)) return block;
    removed += 1;
    return '';
  });
  // Website-only plumbing: PWA install prompts, store icons, web manifest and
  // social share artwork. None of it is in the bundle and none of it means
  // anything inside the app, so the tags are dropped rather than left pointing
  // at a file the WebView will never find.
  text = text.replace(/<script\b[^>]*>\s*<\/script>/gi,
    tag => WEBSITE_ONLY_RE.test(tag) ? '' : tag);
  text = text.replace(/<link\b[^>]*>/gi,
    tag => WEBSITE_ONLY_RE.test(tag) ? '' : tag);
  text = text.replace(/<ins\b[^>]*class\s*=\s*["'][^"']*adsbygoogle[^"']*["'][^>]*>[\s\S]*?<\/ins>\s*/gi, '');
  text = text.replace(/<link\b[^>]*href\s*=\s*["']assets\/css\/consent\.css["'][^>]*>\s*/gi, '');
  // The web manifest and the tip jar script only exist on timerhaven.com.
  text = text.replace(/<link\b[^>]*\brel\s*=\s*["']manifest["'][^>]*>\s*/gi, '');
  text = text.replace(/<script\b[^>]*\bsrc\s*=\s*["'][^"']*ko-fi[^"']*["'][^>]*>\s*<\/script>\s*/gi, '');
  // Forms post to endpoints that only exist on the website. Sent to the absolute
  // URL they still work; left relative they submit to a file we do not ship.
  text = text.replace(/(<form\b[^>]*\baction\s*=\s*["'])(?!https?:)\/?([^"']*(?:newsletter|api)\/[^"']*)/gi,
    (whole, lead, rest) => lead + 'https://timerhaven.com/' + rest);
  return { text, removed };
}

/**
 * Rewrite root-relative URLs to paths relative to the page.
 *
 * The WebView loads the bundle over a file:// origin, where "/assets/js/x.js"
 * resolves against the device root rather than the bundle, so root-relative
 * refs silently 404 inside the app - the toolbar script and page stylesheet
 * among them. Only refs whose target the bundle actually ships are rewritten:
 * a link to something missing is equally broken either way, and leaving it
 * absolute keeps the "could not be resolved" warning truthful. The rewrite is
 * scoped to attribute syntax inside a tag so JS string assignments are left
 * alone, and the follow-up ref walk then copies the now-relative target.
 */
/** One root-relative URL made relative to `dir`, or null when it must stay as it is. */
function rewriteOneUrl(url, dir) {
  const cut = url.search(/[?#]/);
  const pathPart = cut === -1 ? url : url.slice(0, cut);
  const tail = cut === -1 ? '' : url.slice(cut);
  const target = safeDecode(pathPart).replace(/^\/+/, '') || 'index.html';
  if (!fs.existsSync(path.join(SRC, target))) return null;
  const rel = path.posix.relative(dir === '.' ? '' : dir, target) || path.posix.basename(target);
  return rel + tail;
}

/**
 * The -en page the website serves for a bare tool page, or null.
 *
 * /weather.html 301s to /weather-en.html on the site. The WebView has no server
 * to redirect, so a bare link opened a retired variant - and the retired
 * variants carry curated stub city lists, which is why the weather and meeting
 * planner pickers showed 36 and 33 entries instead of the full list.
 */
function enTwin(relPath) {
  const normalised = path.posix.normalize(relPath).replace(/^\.\//, '');
  if (normalised.includes('/') || !/^[a-z0-9-]+\.html$/.test(normalised)) return null;
  const stem = normalised.slice(0, -'.html'.length);
  if (!TOOLS.includes(stem) || NO_EN_TWIN.has(stem)) return null;
  const twin = stem + '-en.html';
  return fs.existsSync(path.join(SRC, twin)) ? twin : null;
}

/** Point bare tool links at the page the site actually serves. */
function retargetBareTools(text, sourceRel) {
  const dir = path.posix.dirname(sourceRel.split(path.sep).join('/'));
  // The fragment/query is captured with the path: benefits-of-taking-breaks-en
  // links timer.html#startBtn, and a pattern that stopped at .html skipped it.
  return text.replace(/(<[^>]*?\b(?:href|src)\s*=\s*)(["'])([^"']*\.html(?:[?#][^"']*)?)\2/gi,
    (whole, lead, quote, url) => {
      const cut = url.search(/[?#]/);
      const pathPart = cut === -1 ? url : url.slice(0, cut);
      const tail = cut === -1 ? '' : url.slice(cut);
      const rel = path.posix.normalize(
        path.posix.join(dir === '.' ? '' : dir, safeDecode(pathPart)));
      const twin = enTwin(rel);
      // Nothing that already names a page the bundle does not ship is touched,
      // same rule as the root-relative pass: the warning stays truthful.
      return twin === null ? whole : lead + quote + twin + tail + quote;
    });
}

function rewriteRootRelative(text, sourceRel) {
  const dir = path.posix.dirname(sourceRel.split(path.sep).join('/'));
  const attr = (whole, lead, quote, url) => {
    const rel = rewriteOneUrl(url, dir);
    return rel === null ? whole : lead + quote + rel + quote;
  };
  text = text.replace(/(<[^>]*?\b(?:href|src)\s*=\s*)(["'])(\/[^"']*)\2/gi, attr);
  // srcset holds a comma separated candidate list, each with its own URL and
  // density descriptor. The href/src pattern cannot see those URLs, so a
  // root-relative candidate stayed absolute and the WebView failed to load it
  // (the author avatar on every tool page was the visible symptom).
  text = text.replace(/(<[^>]*?\b(?:srcset|imagesrcset)\s*=\s*)(["'])([^"']*)\2/gi,
    (whole, lead, quote, list) => {
      const parts = list.split(',').map(part => {
        const m = part.match(/^(\s*)(\S+)([\s\S]*)$/);
        if (!m) return part;
        const rel = rewriteOneUrl(m[2], dir);
        return m[1] + (rel === null ? m[2] : rel) + m[3];
      });
      return lead + quote + parts.join(',') + quote;
    });
  return text;
}

function copyFile(relPath) {
  const normalised = path.normalize(relPath).replace(/\\/g, '/');
  if (copied.has(normalised)) return;
  if (SKIP_FILES.has(normalised)) return;
  if (normalised.startsWith('..')) { unresolved.push(normalised); return; }

  // A page loads the .asset copy (see retargetLocalScripts), so a reference to
  // one maps back to the source file Metro needs. This has to happen before the
  // existence check: the .asset path is written at build time, not in the source.
  if (/\.(?:js|json)\.asset$/.test(normalised)) {
    copyFile(normalised.slice(0, -'.asset'.length));
    return;
  }

  const source = PAGE_OVERRIDES[normalised] || normalised;
  const from = path.join(SRC, source);
  const ext = path.extname(normalised).toLowerCase();
  if (SKIP_EXT.has(ext)) return;

  let stat;
  try { stat = fs.statSync(from); } catch (e) { unresolved.push(normalised); return; }
  if (!stat.isFile()) { unresolved.push(normalised); return; }

  const to = toOut(normalised);
  fs.mkdirSync(path.dirname(to), { recursive: true });

  let text = null;
  if (['.html', '.htm'].includes(ext)) {
    const raw = fs.readFileSync(from, 'utf8');
    const clean = stripThirdParty(raw);
    if (clean.removed) {
      stripped.push(normalised + ' (' + clean.removed + ' script block' + (clean.removed === 1 ? '' : 's') + ')');
    }
    text = rewriteScriptLiterals(
      rewriteRootRelative(
        rewriteArticles(retargetJson(clean.text), source), source), source);
    // Both of these run last so they also see refs the root-relative pass just
    // rewrote into relative ones.
    text = retargetLocalScripts(retargetBareTools(text, source));
    text = injectShim(text);
    fs.writeFileSync(to, text);
  } else if (ext === '.json') {
    // Metro treats .json as a source module, so it cannot be shipped as a file. The
    // copies get an .asset extension (registered in metro.config.js) and the pages'
    // fetch() paths are rewritten to match.
    fs.copyFileSync(from, to + '.asset');
    copied.add(normalised);
    return;
  } else if (ext === '.js') {
    // Metro treats .js as a source module too, so a vendor script ships as
    // <name>.js.asset and each page keeps a plain <script src> to that copy.
    // The crawl below still runs, because a script can name images of its own.
    fs.copyFileSync(from, to + '.asset');
  } else {
    fs.copyFileSync(from, to);
  }
  copied.add(normalised);
  if (source !== normalised) copied.add(source);

  if (['.html', '.htm', '.css', '.js'].includes(ext)) {
    if (text === null) text = fs.readFileSync(from, 'utf8');
    for (const ref of extractRefs(from, text)) {
      if (!isLocalRef(ref)) continue;
      const clean = safeDecode(ref.split('#')[0].split('?')[0]);
      if (!clean) continue;
      if (clean.startsWith('/')) {
        // absolute paths cannot resolve under file:// inside the WebView
        unresolved.push(normalised + ' -> ' + ref + ' (absolute path, broken in WebView)');
        continue;
      }
      // 'timer-' and friends are filename prefixes assembled at runtime, not
      // paths; they resolve to nothing and would only be reported as noise.
      if (/^[a-z0-9-]+-$/i.test(clean)) continue;
      const target = path.join(path.dirname(source), clean).replace(/\\/g, '/');
      // Articles are repointed at app-articles*.html, so their own page is never
      // part of the payload (and neither are the pages it links to).
      if (isArticle(path.posix.normalize(target).replace(/^\.\//, ''))) continue;
      copyFile(target);
    }
  }
}

function rmrf(dir) {
  if (!fs.existsSync(dir)) return;
  for (const entry of fs.readdirSync(dir)) {
    const p = path.join(dir, entry);
    if (fs.lstatSync(p).isDirectory()) {
      rmrf(p);
      try { fs.rmdirSync(p); } catch (e) { /* already gone or held */ }
    } else {
      try {
        fs.unlinkSync(p);
      } catch (e) {
        if (e.code === 'EBUSY' || e.code === 'EPERM') {
          log('');
          log('Cannot clear ' + path.relative(ROOT, p) + ' (file in use).');
          log('Stop anything serving that directory - e.g. a dev server or preview - then build again.');
          process.exit(1);
        }
        throw e;
      }
    }
  }
  // The directory itself can stay: an editor or the OS may hold a handle on it.
  try { fs.rmdirSync(dir); } catch (e) { /* empty but held */ }
}

function dirSize(dir) {
  let total = 0;
  let count = 0;
  (function walk(d) {
    for (const entry of fs.readdirSync(d)) {
      const p = path.join(d, entry);
      const st = fs.statSync(p);
      if (st.isDirectory()) walk(p);
      else { total += st.size; count++; }
    }
  })(dir);
  return { bytes: total, files: count };
}

/**
 * Ship each local script once, instead of inlining it into every page.
 *
 * A vendor script cannot be copied as a .js file (Metro would treat it as a
 * source module), but it can ship as <name>.js.asset, which Metro copies like
 * any other asset. WebKit runs a classic <script src> from file:// whatever the
 * extension is - only module scripts enforce a JavaScript MIME type - so the
 * page loads it exactly as before. Inlining duplicated bootstrap, luxon,
 * flatpickr, the icon set and the rest into every page that used them: 50.9 MB
 * of a 58.5 MB payload, 87% of it.
 */
const SCRIPT_TAG = /(<script\b[^>]*?\bsrc\s*=\s*)(["'])([^"']+?\.js)(\?[^"']*)?\2/gi;
function retargetLocalScripts(text) {
  return text.replace(SCRIPT_TAG, (whole, lead, quote, src, query) => {
    if (!isLocalRef(src) || src.startsWith('/')) return whole;
    const rel = safeDecode(src);
    if (!fs.existsSync(path.join(SRC, rel))) return whole;
    sharedScripts.add(rel);
    // The closing quote is the same character as the opening one (the pattern
    // ends in a backreference, which is not a capture group of its own).
    return lead + quote + rel + '.asset' + (query || '') + quote;
  });
}

/** Point the pages' fetch() paths at the .asset copies of the JSON data files. */
const JSON_FETCHES = /(['"])(assets\/data\/cities\.json|world-cities\.json|cities\.json)\1/g;
function retargetJson(text) {
  return text.replace(JSON_FETCHES, (m, q, name) => q + name + '.asset' + q);
}

/**
 * Metro only ships files that are require()d - `assetBundlePatterns` no longer does
 * anything in current SDKs - so every page and runtime file the WebView can reach is
 * listed in a generated manifest. Without this the app shipped index.html alone and
 * every tool tile opened a blank page.
 */
const MANIFEST_EXTS = new Set([
  '.html', '.htm', '.css', '.asset', '.woff2', '.woff', '.ttf', '.otf',
  '.png', '.jpg', '.jpeg', '.svg', '.webp', '.gif',
]);

function writeAssetManifest() {
  const files = [];
  (function walk(dir, rel) {
    for (const entry of fs.readdirSync(dir).sort()) {
      const abs = path.join(dir, entry);
      const next = rel ? rel + '/' + entry : entry;
      if (fs.statSync(abs).isDirectory()) walk(abs, next);
      else if (MANIFEST_EXTS.has(path.extname(entry).toLowerCase())) files.push(next);
    }
  })(OUT, '');

  const body = files.map(f => "  require('./" + f + "'),").join('\n');
  const text = '// AUTO-GENERATED by scripts/build-app-bundle.js - do not edit.\n' +
    '// Metro only bundles assets that are require()d, so every page and runtime\n' +
    '// file reachable from the WebView is registered here.\n' +
    'module.exports = [\n' + body + '\n];\n';
  fs.writeFileSync(path.join(OUT, 'manifest.js'), text);
  return files.length;
}

function main() {
  if (!fs.existsSync(SRC)) {
    log('Source not found: ' + SRC);
    process.exit(1);
  }
  rmrf(OUT);
  fs.mkdirSync(OUT, { recursive: true });

  const entries = ['index.html', 'privacy.html', 'contact.html', 'pricing.html', 'alarm.html'];
  for (const tool of TOOLS) {
    for (const lang of LANGS) {
      if (lang === 'en' && NO_EN_TWIN.has(tool)) continue;
      entries.push(tool + '-' + lang + '.html');
    }
  }
  for (const extra of EXTRA) {
    if (fs.existsSync(path.join(SRC, extra))) entries.push(extra);
  }

  const missing = entries.filter(e => !fs.existsSync(path.join(SRC, e)));
  for (const [out, src] of Object.entries(PAGE_OVERRIDES)) {
    if (!fs.existsSync(path.join(SRC, src))) missing.push(src + ' (source for bundled ' + out + ')');
  }
  entries.forEach(e => copyFile(e));

  for (const dir of ALWAYS_COPY_DIRS) {
    const abs = path.join(SRC, dir);
    if (!fs.existsSync(abs)) continue;
    for (const entry of fs.readdirSync(abs)) {
      const rel = path.join(dir, entry);
      if (fs.statSync(path.join(SRC, rel)).isFile()) copyFile(rel);
    }
  }

  const registered = writeAssetManifest();
  const { bytes, files } = dirSize(OUT);
  const source = dirSize(SRC);

  log('');
  log('App bundle built: ' + path.relative(ROOT, OUT));
  log('  files:    ' + files);
  log('  size:     ' + (bytes / 1048576).toFixed(2) + ' MB');
  log('  excluded: ' + ((source.bytes - bytes) / 1048576).toFixed(2) + ' MB of website content');
  log('  registered for Metro: ' + registered + ' file(s) in manifest.js');

  if (missing.length) {
    log('');
    log('WARNING: entry page missing in source (' + missing.length + '):');
    missing.slice(0, 20).forEach(m => log('  ' + m));
  }

  if (unresolved.length) {
    log('');
    log('WARNING: ' + unresolved.length + ' reference(s) could not be resolved:');
    [...new Set(unresolved)].slice(0, 30).forEach(u => log('  ' + u));
  } else {
    log('All local references resolved.');
  }

  if (stripped.length) {
    log('');
    log('Stripped website-only ad/analytics scripts from ' + stripped.length + ' page(s):');
    stripped.forEach(s => log('  ' + s));
  }

  const overrides = Object.entries(PAGE_OVERRIDES).filter(([out, src]) => copied.has(out) && copied.has(src));
  if (overrides.length) {
    log('');
    log('Bundled pages taken from a different source file:');
    overrides.forEach(([out, src]) => log('  ' + out + '  <-  ' + src));
  }

  if (sharedScripts.size) {
    let bytesShared = 0;
    [...sharedScripts].forEach(s => {
      try { bytesShared += fs.statSync(path.join(SRC, s)).size; } catch (e) { /* gone */ }
    });
    log('');
    log('Shipped ' + sharedScripts.size + ' local script file(s) once each (.'
      + 'js.asset, loaded by every page that needs them):');
    [...sharedScripts].sort().forEach(s => log('  ' + s));
    log('  total: ' + (bytesShared / 1048576).toFixed(2) + ' MB of script with no per-page copies');
  }

  process.exitCode = missing.length ? 1 : 0;
}

main();
