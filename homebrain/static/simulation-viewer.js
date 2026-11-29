/* Prefix adaptation only. Physics, rendering, models and camera controls remain upstream. */
(() => {
  const prefix = new URL('.', document.currentScript.src).pathname;
  const rootPaths = /^\/(model|state|ui|drop)(\/|$)|^\/(assets|web_client)/;
  const rewrite = value => {
    const url = new URL(String(value), location.href);
    if (url.host === location.host && rootPaths.test(url.pathname)) url.pathname = prefix + url.pathname.slice(1);
    return url.href;
  };
  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input, init) => nativeFetch(input instanceof Request ? new Request(rewrite(input.url), input) : rewrite(input), init);
  const NativeSocket = window.WebSocket;
  window.WebSocket = class extends NativeSocket {
    constructor(url, protocols) { super(rewrite(url), protocols); }
  };
})();
