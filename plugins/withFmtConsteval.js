// Config plugin: make React Native's vendored `fmt` pod compile with current
// Apple clang (Xcode 26 / 27).
//
// fmt 11.0.2 builds format strings in `consteval` contexts, and newer clang
// rejects them: "call to consteval function ... is not a constant expression",
// failing every iOS archive. fmt's `base.h` defines FMT_USE_CONSTEVAL
// unconditionally, so a -D flag or a #define prepended to the header is thrown
// away — the header text itself has to be rewritten.
//
// This runs inside the existing Podfile post_install hook (CocoaPods allows
// only one), after the pods have been downloaded and before xcodebuild runs.
const { withPodfile } = require('@expo/config-plugins');

const MARKER = 'withFmtConsteval';

const SNIPPET = `  # Injected by plugins/withFmtConsteval.js: fmt 11 cannot build with
  # consteval under Xcode 26/27 clang, and base.h redefines the macro, so the
  # headers have to be rewritten in place.
  begin
    fmt_dir = File.join(installer.sandbox.root.to_s, 'fmt', 'include', 'fmt')
    base_h = File.join(fmt_dir, 'base.h')
    format_h = File.join(fmt_dir, 'format.h')
    if File.exist?(base_h)
      src = File.read(base_h)
      fixed = src.gsub('#  define FMT_USE_CONSTEVAL 1', '#  define FMT_USE_CONSTEVAL 0')
      File.write(base_h, fixed) unless fixed == src
    end
    if File.exist?(format_h)
      src = File.read(format_h)
      fixed = src.gsub('#define FMT_STRING(s) FMT_STRING_IMPL(s, fmt::detail::compile_string, )',
                       '#define FMT_STRING(s) s')
      File.write(format_h, fixed) unless fixed == src
    end
    puts '[${MARKER}] patched fmt headers for clang consteval'
  rescue => e
    puts "[${MARKER}] failed to patch fmt headers: #{e}"
  end
`;

function patchPodfile(contents) {
  if (contents.includes(MARKER)) return contents;

  const rnCall = /^([ \t]*)react_native_post_install\(.*\)[ \t]*$/m;
  const match = contents.match(rnCall);
  if (match) {
    return contents.replace(rnCall, `${match[0]}\n${SNIPPET}`);
  }

  const hook = /^([ \t]*)post_install do \|installer\|[ \t]*$/m;
  const hookMatch = contents.match(hook);
  if (hookMatch) {
    return contents.replace(hook, `${hookMatch[0]}\n${SNIPPET}`);
  }

  return `${contents}\n\npost_install do |installer|\n${SNIPPET}end\n`;
}

module.exports = function withFmtConsteval(config) {
  return withPodfile(config, (cfg) => {
    cfg.modResults.contents = patchPodfile(cfg.modResults.contents);
    return cfg;
  });
};

module.exports.patchPodfile = patchPodfile;
