// 跨平台 Electron 启动器
// 清除 ELECTRON_RUN_AS_NODE 环境变量后启动 Electron
// 解决 Windows 下某些环境中该变量被意外设置导致 require('electron') 失效的问题

const { spawn } = require('child_process');
const path = require('path');

const electronPath = require('electron');
const projectRoot = path.resolve(__dirname);

// 复制环境变量，移除 ELECTRON_RUN_AS_NODE
const env = { ...process.env };
delete env.ELECTRON_RUN_AS_NODE;

const child = spawn(electronPath, [projectRoot], {
  stdio: 'inherit',
  env,
});

child.on('exit', (code) => {
  process.exit(code ?? 0);
});
