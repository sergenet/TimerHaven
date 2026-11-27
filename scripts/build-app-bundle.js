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

const SKIP_EXT = new Set(['.mp4', '.mov', '.zip', '.jar']);

const copied = new Set();
const unresolved = [];
const stripped = [];
const inlined = [];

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
    text = rewriteRootRelative(retargetJson(inlineLocalScripts(clean.text)), source);
    fs.writeFileSync(to, text);
  } else if (ext === '.json') {
    // Metro treats .json as a source module, so it cannot be shipped as a file. The
    // copies get an .asset extension (registered in metro.config.js) and the pages'
    // fetch() paths are rewritten to match.
    fs.copyFileSync(from, to + '.asset');
    copied.add(normalised);
    return;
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
      copyFile(path.join(path.dirname(source), clean));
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
 * Metro always treats .js as source, so vendor scripts cannot be shipped as files.
 * They are inlined into the pages that load them instead: same behaviour, and the
 * page no longer depends on a file it cannot reach.
 */
const SCRIPT_TAG = /<script\b([^>]*?)\bsrc\s*=\s*["']([^"']+\.js)(?:\?[^"']*)?["']([^>]*?)>\s*<\/script>/gi;
function inlineLocalScripts(text) {
  return text.replace(SCRIPT_TAG, (tag, pre, src, post) => {
    if (!isLocalRef(src)) return tag;
    const abs = path.join(SRC, safeDecode(src.split('?')[0]));
    if (!fs.existsSync(abs) || !fs.statSync(abs).isFile()) return tag;
    const code = fs.readFileSync(abs, 'utf8').replace(/<\/script/gi, '<\\/script');
    inlined.push(src);
    return '<script' + pre + ' data-inlined="' + src + '"' + post + '>\n' + code + '\n</script>';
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

  const inlineSet = [...new Set(inlined)];
  if (inlineSet.length) {
    log('');
    log('Inlined ' + inlineSet.length + ' local script file(s) into the pages that load them:');
    inlineSet.forEach(s => log('  ' + s));
  }

  process.exitCode = missing.length ? 1 : 0;
}

main();
