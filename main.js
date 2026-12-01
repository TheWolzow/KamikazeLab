
const { app, BrowserWindow, Menu, ipcMain } = require("electron");
const path = require("path");

Menu.setApplicationMenu(null);

ipcMain.handle("window:toggle-fullscreen", (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (window) window.setFullScreen(!window.isFullScreen());
});

ipcMain.handle("window:exit-fullscreen", (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (window?.isFullScreen()) window.setFullScreen(false);
});

function createWindow() {
    const window = new BrowserWindow({
        width: 1440,
        height: 900,
        minWidth: 1000,
        minHeight: 650,
        autoHideMenuBar: true,

        title: "Kamikaze Lab",

        backgroundColor: "#11152B",

        webPreferences: {
            preload: path.join(__dirname, "preload.js"),
            contextIsolation: true,
            nodeIntegration: false
        }
    });

    window.setMenuBarVisibility(false);

    window.loadFile(
        path.join(__dirname, "frontend", "index.html")
    );
}

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
    if (process.platform !== "darwin") {
        app.quit();
    }
});
