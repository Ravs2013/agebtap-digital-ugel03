import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { AuthProvider } from './context/AuthContext'
import './styles/globals.css'
import './styles/plataforma.css'

// Al publicar una versión, los archivos de la anterior dejan de existir. Si una pestaña abierta
// pide uno de ellos, se limpia la caché y se recarga la página una sola vez.
const cleanCacheAndReload = async () => {
  try {
    if ('serviceWorker' in navigator) {
      const registrations = await navigator.serviceWorker.getRegistrations();
      for (const reg of registrations) {
        await reg.unregister();
      }
    }
    if ('caches' in window) {
      const keys = await caches.keys();
      for (const key of keys) {
        await caches.delete(key);
      }
    }
  } catch (err) {
    console.warn('Error al limpiar caché:', err);
  }
  const url = new URL(window.location.href);
  url.searchParams.set('_v', Date.now().toString());
  window.location.href = url.toString();
};

const esFalloDeModulo = (mensaje = '') =>
  mensaje.includes('Failed to fetch dynamically imported module') || mensaje.includes('Importing a module script failed');

const recargarPorVersionNueva = () => {
  const ultima = Number(sessionStorage.getItem('last_auto_reload') || 0);
  if (Date.now() - ultima <= 10000) return;
  sessionStorage.setItem('last_auto_reload', Date.now().toString());
  cleanCacheAndReload();
};

window.addEventListener('vite:preloadError', recargarPorVersionNueva);
window.addEventListener('error', ({ message, target }) => {
  const esScript = target?.tagName === 'SCRIPT' && target.src?.includes('/assets/');
  if (esScript || esFalloDeModulo(message)) recargarPorVersionNueva();
}, true);
window.addEventListener('unhandledrejection', ({ reason }) => {
  if (esFalloDeModulo(reason?.message)) recargarPorVersionNueva();
});

class GlobalErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('GlobalErrorBoundary capturó un error:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          fontFamily: "'DM Sans', sans-serif",
          background: '#F5F5F5',
          color: '#2B2B2B',
          padding: 24,
          textAlign: 'center'
        }}>
          <div style={{
            background: '#FFFFFF',
            borderRadius: 12,
            border: '1px solid #DADADA',
            padding: '36px 32px',
            maxWidth: 520,
            width: '100%',
            boxShadow: '0 8px 30px rgba(26, 26, 26,0.08)'
          }}>
            <img src="/logo.png" alt="AGEBATP" style={{ width: 64, height: 64, borderRadius: 10, marginBottom: 16, objectFit: 'cover' }} />
            <h2 style={{ fontFamily: "'DM Serif Display', Georgia, serif", fontSize: 22, color: '#3C3C3C', marginBottom: 8 }}>
              No se pudo mostrar esta pantalla
            </h2>
            <p style={{ fontSize: 13, color: '#6B6B6B', lineHeight: 1.6, marginBottom: 20 }}>
              Puede deberse a una versión nueva del planificador. Actualice la página y, si el problema continúa, comunique este mensaje al administrador.
            </p>
            {this.state.error?.message && (
              <div style={{
                background: '#FEF2F2',
                border: '1px solid #FECACA',
                color: '#991B1B',
                padding: '10px 14px',
                borderRadius: 6,
                fontSize: 12,
                fontFamily: 'monospace',
                textAlign: 'left',
                marginBottom: 20,
                wordBreak: 'break-word',
                maxHeight: 120,
                overflowY: 'auto'
              }}>
                {this.state.error.message}
              </div>
            )}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <button
                onClick={cleanCacheAndReload}
                style={{
                  background: 'linear-gradient(180deg, #585858 0%, #3C3C3C 100%)',
                  color: '#FFFFFF',
                  border: 'none',
                  padding: '12px 20px',
                  borderRadius: 8,
                  fontSize: 14,
                  fontWeight: 600,
                  cursor: 'pointer',
                  boxShadow: '0 2px 8px rgba(60, 60, 60,0.25)'
                }}
              >
                Actualizar a la Última Versión
              </button>
              <button
                onClick={() => {
                  try { localStorage.clear(); sessionStorage.clear(); } catch { /* El navegador bloquea el almacenamiento. */ }
                  cleanCacheAndReload();
                }}
                style={{
                  background: 'transparent',
                  color: '#6B6B6B',
                  border: '1px solid #DADADA',
                  padding: '10px 16px',
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 500,
                  cursor: 'pointer'
                }}
              >
                Limpiar Datos de Sesión y Reiniciar
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <GlobalErrorBoundary>
      <AuthProvider>
        <App />
      </AuthProvider>
    </GlobalErrorBoundary>
  </React.StrictMode>
)
