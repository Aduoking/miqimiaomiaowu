// =====================================================
// 全局类型声明
// =====================================================

interface ElectronAPI {
  loadWaypoints: () => Promise<string>;
  saveWaypoints: (data: string) => Promise<boolean>;
  exportData: (data: string, format: string) => Promise<boolean>;
  minimizeWindow: () => void;
  maximizeWindow: () => void;
  closeWindow: () => void;
  isMaximized: () => Promise<boolean>;
  getVersion: () => Promise<string>;
}

declare module '*.css' {
  const content: string;
  export default content;
}

interface Window {
  electronAPI?: ElectronAPI;
}