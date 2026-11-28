// TimerHaven plays its alarm through Web Audio inside WKWebView, and web audio
// follows the app's AVAudioSession. The default category is `ambient`, which the
// iPhone's ring/silent switch mutes - so the alarm was silent on iPhone while it
// rang on iPad, which has no silent switch. Setting the category to `playback`
// makes alarm audio obey the volume slider instead of the switch, which is what
// every alarm clock app does.
const { withAppDelegate } = require('@expo/config-plugins');

const SWIFT_MARKER = 'AVAudioSession.sharedInstance()';
const SWIFT_IMPORT = 'import AVFoundation';

const SWIFT_SETUP = `    // Silence switch must not mute the alarm; see plugins/withAudioSessionPlayback.js
    do {
      let session = AVAudioSession.sharedInstance()
      try session.setCategory(.playback, mode: .default, options: [.duckOthers])
      try session.setActive(true)
    } catch {
      // Never block launch because the session could not be configured.
    }
`;

const OBJC_MARKER = 'AVAudioSession *session = [AVAudioSession sharedInstance]';
const OBJC_IMPORT = '#import <AVFoundation/AVFoundation.h>';

const OBJC_SETUP = `  // Silence switch must not mute the alarm; see plugins/withAudioSessionPlayback.js
  {
    AVAudioSession *session = [AVAudioSession sharedInstance];
    NSError *audioSessionError = nil;
    [session setCategory:AVAudioSessionCategoryPlayback mode:AVAudioSessionModeDefault options:AVAudioSessionCategoryOptionDuckOthers error:&audioSessionError];
    [session setActive:YES error:&audioSessionError];
  }
`;

function insertAfterLaunchSignature(contents, language) {
  if (language === 'swift') {
    const at = contents.indexOf('didFinishLaunchingWithOptions');
    if (at === -1) throw new Error('[withAudioSessionPlayback] no didFinishLaunchingWithOptions in AppDelegate.swift');
    const brace = contents.indexOf('{', at);
    if (brace === -1) throw new Error('[withAudioSessionPlayback] malformed didFinishLaunchingWithOptions');
    // Skip the rest of the line so the snippet lands inside the body.
    const bodyStart = contents.indexOf('\n', brace) + 1;
    return { contents: contents.slice(0, bodyStart) + SWIFT_SETUP + contents.slice(bodyStart), language };
  }

  if (language === 'objc') {
    const at = contents.indexOf('didFinishLaunchingWithOptions');
    if (at === -1) throw new Error('[withAudioSessionPlayback] no didFinishLaunchingWithOptions in AppDelegate.m');
    const brace = contents.indexOf('{', at);
    if (brace === -1) throw new Error('[withAudioSessionPlayback] malformed didFinishLaunchingWithOptions');
    const bodyStart = contents.indexOf('\n', brace) + 1;
    return { contents: contents.slice(0, bodyStart) + OBJC_SETUP + contents.slice(bodyStart), language };
  }

  throw new Error('[withAudioSessionPlayback] unexpected AppDelegate language: ' + language);
}

// Exposed so the transform can be checked against a real AppDelegate template.
withAudioSessionPlayback.applyToContents = insertAfterLaunchSignature;

module.exports = withAudioSessionPlayback;

function withAudioSessionPlayback(config) {
  return withAppDelegate(config, (cfg) => {
    const appDelegate = cfg.modResults;
    const marker = appDelegate.language === 'swift' ? SWIFT_MARKER : OBJC_MARKER;
    if (appDelegate.contents.includes(marker)) return cfg;

    const importLine = appDelegate.language === 'swift' ? SWIFT_IMPORT : OBJC_IMPORT;
    if (!appDelegate.contents.includes(importLine)) {
      appDelegate.contents = importLine + '\n' + appDelegate.contents;
    }

    const patched = insertAfterLaunchSignature(appDelegate.contents, appDelegate.language);
    cfg.modResults = { ...appDelegate, ...patched };
    return cfg;
  });
}
