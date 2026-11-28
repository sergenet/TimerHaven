const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

// The app ships a small static web payload (TimerHaven/assets/app) that a WebView
// loads from file://. Metro only copies files that are require()d, and it needs to
// know that these are assets rather than source modules.
for (const ext of ['woff2', 'woff', 'css', 'asset']) {
  if (!config.resolver.assetExts.includes(ext)) config.resolver.assetExts.push(ext);
}

module.exports = config;
