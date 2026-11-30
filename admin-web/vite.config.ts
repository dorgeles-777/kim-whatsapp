import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    // 127.0.0.1 : l'écran admin n'est visible que depuis cette machine.
//    Passer à '0.0.0.0' uniquement pour tester depuis un téléphone du réseau local.
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': {target: 'http://127.0.0.1:8000', changeOrigin: true},
    },
  },
  build: {outDir: 'dist', sourcemap: false},
});
