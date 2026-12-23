import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// base './' lets the built files in dist/ be served from any folder, including by FastAPI.
export default defineConfig({
  plugins: [react()],
  base: './',
  server: {
    port: 5173,
    // When the FastAPI backend runs on port 8000, calls to /api go to it.
    proxy: { '/api': 'http://localhost:8000' },
  },
});
