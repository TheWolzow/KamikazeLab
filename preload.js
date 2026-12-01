const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("electronWindow", {
    toggleFullscreen: () => ipcRenderer.invoke("window:toggle-fullscreen"),
    exitFullscreen: () => ipcRenderer.invoke("window:exit-fullscreen")
});
