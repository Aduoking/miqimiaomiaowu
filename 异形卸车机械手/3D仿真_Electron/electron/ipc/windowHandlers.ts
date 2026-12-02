import { IpcMain, BrowserWindow, app } from 'electron';

export function registerWindowHandlers(
  ipcMain: IpcMain,
  getWindow: () => BrowserWindow | null,
): void {
  ipcMain.on('window:minimize', () => {
    const win = getWindow();
    if (win) win.minimize();
  });

  ipcMain.on('window:maximize', () => {
    const win = getWindow();
    if (!win) return;
    if (win.isMaximized()) {
      win.unmaximize();
    } else {
      win.maximize();
    }
  });

  ipcMain.on('window:close', () => {
    const win = getWindow();
    if (win) win.close();
  });

  ipcMain.handle('window:is-maximized', () => {
    const win = getWindow();
    return win ? win.isMaximized() : false;
  });

  ipcMain.handle('app:get-version', () => {
    return app.getVersion();
  });
}