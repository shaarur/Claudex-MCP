import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import fs from 'fs';
import path from 'path';
import { configDefaults, defineConfig } from 'vitest/config';

// Keep the dashboard badge in sync with the repo's VERSION file.
const APP_VERSION = fs.readFileSync('VERSION', 'utf8').trim();

export default defineConfig({
  define: { __APP_VERSION__: JSON.stringify(APP_VERSION) },
  base: '/',
  plugins: [react(), tailwindcss()],
  // Imported design copies under trials/ are not part of this project.
  test: { exclude: [...configDefaults.exclude, 'trials/**'] },
  optimizeDeps: {
    include: ['react', 'react-dom', 'react-dom/client', 'lucide-react'],
  },
  resolve: {
    dedupe: ['react', 'react-dom'],
    alias: {
      '@': path.resolve(import.meta.dirname, '.'),
    },
  },
  server: {
    host: '127.0.0.1',
    port: 3000,
    proxy: {
      '/api': 'http://127.0.0.1:8766',
    },
  },
});
