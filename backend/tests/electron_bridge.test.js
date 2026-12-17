const assert = require("node:assert/strict");
const { EventEmitter } = require("node:events");

const handlers = new Map();
const app = new EventEmitter();
app.whenReady = () => Promise.resolve();
app.quit = () => app.emit("before-quit");

const ipcMain = {
    handle(channel, listener) {
        handlers.set(channel, listener);
    }
};

class MockBrowserWindow extends EventEmitter {
    constructor() {
        super();
        this.webContents = {
            send() {},
            isDestroyed: () => false
        };
    }

    static fromWebContents() {
        return null;
    }

    setMenuBarVisibility() {}
    loadFile() {}
    isDestroyed() { return false; }
}

const electronPath = require.resolve("electron");
require.cache[electronPath] = {
    id: electronPath,
    filename: electronPath,
    loaded: true,
    exports: {
        app,
        BrowserWindow: MockBrowserWindow,
        Menu: { setApplicationMenu() {} },
        ipcMain,
        nativeImage: { createFromPath: () => ({}) }
    }
};

require("../../main.js");

async function run() {
    try {
        await new Promise((resolve) => setImmediate(resolve));

        const status = await handlers.get("controller:status")();
        assert.equal(status.ok, true);
        assert.equal(status.connected, false);

        const ports = await handlers.get("controller:list-ports")();
        assert.equal(typeof ports.ok, "boolean");
        if (ports.ok) assert.ok(Array.isArray(ports.ports));
        else assert.equal(typeof ports.error, "string");

        const rejectedPid = await handlers.get("controller:send-pid")(null, {});
        assert.equal(rejectedPid.ok, false);
        assert.equal(rejectedPid.connected, false);

        console.log("Electron main/preload JSON IPC bridge smoke check passed");
    } catch (error) {
        console.error(error);
        process.exitCode = 1;
    } finally {
        app.emit("before-quit");
        await new Promise((resolve) => setTimeout(resolve, 150));
    }
}

run();
