import { defineConfig } from 'vitest/config';
import { replaySave } from './tools/replaySave.mjs';

// base './'：itch.io 网页版把游戏放在子路径里，资源必须用相对路径。
export default defineConfig({
  base: './',
  plugins: [replaySave()],
  server: { port: 5173, strictPort: true },
  build: {
    target: 'es2020',
    assetsInlineLimit: 0,
    chunkSizeWarningLimit: 2000,
  },
  test: {
    include: ['tests/**/*.test.ts'],
    environment: 'node',
  },
});
