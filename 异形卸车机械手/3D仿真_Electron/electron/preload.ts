import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('electronAPI', {
  // 文件操作
  loadWaypoints: (): Promise<string> =>
    ipcRenderer.invoke('file:load-waypoints'),
  saveWaypoints: (data: string): Promise<boolean> =>
    ipcRenderer.invoke('file:save-waypoints', data),
  exportData: (data: string, format: string): Promise<boolean> =>
    ipcRenderer.invoke('file:export-data', data, format),

  // 窗口操作
  minimizeWindow: (): void => ipcRenderer.send('window:minimize'),
  maximizeWindow: (): void => ipcRenderer.send('window:maximize'),
  closeWindow: (): void => ipcRenderer.send('window:close'),
  isMaximized: (): Promise<boolean> => ipcRenderer.invoke('window:is-maximized'),

  // 应用信息
  getVersion: (): Promise<string> => ipcRenderer.invoke('app:get-version'),
});