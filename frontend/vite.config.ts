import { reactRouter } from '@react-router/dev/vite';
import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';
import tsconfigPaths from 'vite-tsconfig-paths';
import { devtools } from '@tanstack/devtools-vite';
import netlifyReactRouter from '@netlify/vite-plugin-react-router';

const isNetlify = process.env.VITE_NETLIFY === 'true';

export default defineConfig({
  plugins: [
    reactRouter(),
    tsconfigPaths(),
    tailwindcss(),
    isNetlify && netlifyReactRouter(),
    !isNetlify && devtools(),
  ],
  server: {
    port: 3000,
    strictPort: true,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      },
    },
  },
});
