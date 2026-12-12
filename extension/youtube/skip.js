// Sicherheitsnetz: Läuft doch ein Werbespot, wird er stummgeschaltet und
// übersprungen.
(() => {
  const api = globalThis.browser ?? globalThis.chrome;
  // Nur kurze Clips vorspulen, damit nie versehentlich das eigentliche Video
  // ans Ende springt (möglich bei Werbung, die im Videostrom selbst steckt).
  const MAX_AD_SECONDS = 180;
  const SKIP_BUTTONS = ".ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern";

  let enabled = true;
  let mutedVideo = null;

  api.storage.onChanged.addListener((changes) => {
    if (changes.enabled) enabled = changes.enabled.newValue;
  });

  function check() {
    const player = document.querySelector(".html5-video-player.ad-showing");
    const video = player?.querySelector("video");

    if (!enabled || !video) {
      if (mutedVideo) mutedVideo.muted = false;
      mutedVideo = null;
      return;
    }
    if (!video.muted) {
      video.muted = true;
      mutedVideo = video;
    }
    if (video.duration <= MAX_AD_SECONDS && video.currentTime < video.duration - 0.1) {
      video.currentTime = video.duration;
    }
    player.querySelector(SKIP_BUTTONS)?.click();
  }

  setInterval(check, 250);
})();
