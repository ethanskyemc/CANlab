'use strict';

let desktop;

function post(path, body) {
  return new Promise((resolve, reject) => {
    if (!desktop) return reject(new Error('Waiting for CANlab'));
    desktop.request(path, JSON.stringify(body), response => {
      const result = JSON.parse(response);
      if (result.error) reject(new Error(result.error));
      else resolve(result);
    });
  });
}

function connectDesktop() {
  new QWebChannel(qt.webChannelTransport, channel => {
    desktop = channel.objects.bench;
    async function refresh() {
      try {
        applyUpdate(await post('update', {}));
      } catch (error) {
        showNotice(error.message, true);
      }
      setTimeout(refresh, document.hidden ? 500 : 100);
    }
    refresh();
  });
}
