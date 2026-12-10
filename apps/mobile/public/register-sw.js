// Service workers run only on HTTPS or localhost. Skip Metro development.
window.addEventListener("load", () => {
  const development = [...document.scripts].some((script) =>
    /[?&]dev=true(?:&|$)/.test(script.src),
  );
  if (!development && window.isSecureContext && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      console.warn(
        "Offline fallback could not be enabled. Online access is still available.",
      );
    });
  }
});
