import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { fileURLToPath } from 'node:url'

// El entorno local sustituye Firebase por una versión en memoria. Con VITE_DATOS_LOCALES=false se usa el proyecto real.
const simulado = (nombre) => fileURLToPath(new URL(`./src/local/firebase/${nombre}.js`, import.meta.url))
const ALIAS_LOCAL = Object.fromEntries(
  ['app', 'app-check', 'auth', 'firestore', 'functions', 'storage'].map((n) => [`firebase/${n}`, simulado(n)])
)

export default defineConfig(({ mode }) => {
  const local = loadEnv(mode, process.cwd()).VITE_DATOS_LOCALES !== 'false'
  return {
  resolve: { alias: local ? ALIAS_LOCAL : {} },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.png', 'logo.png'],
      manifest: {
        name: 'Planificador AGEBATP',
        short_name: 'Planificador AGEBATP',
        description: 'Planificación, monitoreo pedagógico y concursos escolares',
        theme_color: '#0C1929',
        background_color: '#F5F6FA',
        display: 'standalone',
        scope: '/',
        start_url: '/',
        icons: [
          {
            src: 'logo-192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: 'logo-512.png',
            sizes: '512x512',
            type: 'image/png'
          },
          {
            src: 'logo-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any maskable'
          }
        ]
      },
      workbox: {
        skipWaiting: true,
        clientsClaim: true,
        globPatterns: ['**/*.{js,css,ico,png,svg,jpg,jpeg}'],
        navigateFallback: null,
        cleanupOutdatedCaches: true,
        maximumFileSizeToCacheInBytes: 15 * 1024 * 1024
      }
    })
  ],
  server: {
    port: 3001,
    host: true
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    minify: 'esbuild',
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom'],
          ...(local ? {} : { 'vendor-firebase': ['firebase/app', 'firebase/auth', 'firebase/firestore', 'firebase/storage'] }),
          'vendor-office': ['xlsx']
        }
      }
    }
  }
}})
