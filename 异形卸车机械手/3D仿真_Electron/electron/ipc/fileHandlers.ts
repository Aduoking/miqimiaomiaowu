import { IpcMain, BrowserWindow, dialog } from 'electron';
import * as fs from 'fs';

export function registerFileHandlers(
  ipcMain: IpcMain,
  getWindow: () => BrowserWindow | null,
): void {
  ipcMain.handle('file:load-waypoints', async () => {
    const win = getWindow();
    if (!win) return '';

    const result = await dialog.showOpenDialog(win, {
      title: '加载点位文件',
      filters: [
        { name: 'JSON 点位文件', extensions: ['json'] },
        { name: '所有文件', extensions: ['*'] },
      ],
      properties: ['openFile'],
    });

    if (result.canceled || result.filePaths.length === 0) return '';

    return fs.readFileSync(result.filePaths[0], 'utf-8');
  });

  ipcMain.handle('file:save-waypoints', async (_event, data: string) => {
    const win = getWindow();
    if (!win) return false;

    const result = await dialog.showSaveDialog(win, {
      title: '保存点位文件',
      defaultPath: 'waypoints.json',
      filters: [
        { name: 'JSON 点位文件', extensions: ['json'] },
        { name: '所有文件', extensions: ['*'] },
      ],
    });

    if (result.canceled || !result.filePath) return false;

    fs.writeFileSync(result.filePath, data, 'utf-8');
    return true;
  });

  ipcMain.handle(
    'file:export-data',
    async (_event, data: string, _format: string) => {
      const win = getWindow();
      if (!win) return false;

      const result = await dialog.showSaveDialog(win, {
        title: '导出数据',
        defaultPath: 'export.csv',
        filters: [
          { name: 'CSV 文件', extensions: ['csv'] },
          { name: '所有文件', extensions: ['*'] },
        ],
      });

      if (result.canceled || !result.filePath) return false;

      fs.writeFileSync(result.filePath, data, 'utf-8');
      return true;
    },
  );
}