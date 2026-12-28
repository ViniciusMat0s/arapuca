import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const configuredApiBase = process.env.VITE_API_BASE_URL?.trim() || '/api';
const apiBase = configuredApiBase.replace(/\/+$/, '');
if (!apiBase.startsWith('/') || apiBase.startsWith('//') || /[?#\\]/.test(apiBase) || apiBase.length === 0) {
  throw new Error('VITE_API_BASE_URL must be a same-origin path without query or fragment.');
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      [apiBase]: {
        target: process.env.AUTHLAB_DEV_API_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
      '/health': {
        target: process.env.AUTHLAB_DEV_API_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: true,
    clearMocks: true,
    restoreMocks: true,
  },
});
