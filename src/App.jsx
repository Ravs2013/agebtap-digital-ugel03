import { lazy, Suspense, useState, useCallback, useMemo, useEffect } from 'react';
import { useAuth } from './context/AuthContext';
import { plataformaActiva } from './api/plataforma';
import { destinoDeEnlace } from './api/eventos';
import Icon from './components/Icon';
import LoginScreen from './components/LoginScreen';
import FileAttachment from './components/FileAttachment';
import { STAFF, priorityConfig, statusConfig, typeConfig, monthNames, dayNames, getDaysInMonth, getFirstDayOfMonth, fmtDate, todayStr } from './data/constants';
import { calcularSLA } from './utils/slaCalculator';
import { subscribeActividades, addActividad, updateActividad, subscribeEvidencias, addEvidencia, subscribeUsuarios } from './firebase/db';
import { uploadAdjunto, uploadEvidenciaDrive } from './firebase/storage';

import PanelAvisos from './components/plataforma/PanelAvisos';
import { PERMISO, usePlataforma } from './components/plataforma/usePlataforma';
import ChangePasswordScreen from './components/ChangePasswordScreen';
import { esCorreoJuradoCYE } from './data/creaEmprendeJurados';
import { esCorreoJuradoCOPAE } from './data/copaeJurados';

// Cada módulo se descarga al abrirlo.
const MonitoreoModule = lazy(() => import('./components/MonitoreoModule'));
const EsinadExpedientes = lazy(() => import('./components/EsinadExpedientes'));
const DirectorioModule = lazy(() => import('./components/DirectorioModule'));
const JuegosFloralesModule = lazy(() => import('./components/JuegosFloralesModule'));
const EurekaModule = lazy(() => import('./components/eureka/EurekaModule'));
const CreaEmprendeModule = lazy(() => import('./components/creayemprende/CreaEmprendeModule'));
const COPAEModule = lazy(() => import('./components/copae/COPAEModule'));
const Asistente = lazy(() => import('./components/plataforma/Asistente'));
const AccesosPersonal = lazy(() => import('./components/plataforma/AccesosPersonal'));
const Reclamos = lazy(() => import('./components/plataforma/Reclamos'));

function Cargando() {
    return <p role="status" style={{ padding: 40, textAlign: 'center', fontSize: 13, color: '#64748B' }}>Cargando...</p>;
}

export default function App() {
    const { user, logout, isRole, mustChangePassword } = useAuth();

    const [currentMonth, setCurrentMonth] = useState(new Date().getMonth());
    const [currentYear, setCurrentYear] = useState(new Date().getFullYear());
    const [activities, setActivities] = useState([]);
    const [selectedDay, setSelectedDay] = useState(null);
    const [activeTab, setActiveTab] = useState('calendario');
    const [showAddModal, setShowAddModal] = useState(false);
    const [showNotifPanel, setShowNotifPanel] = useState(false);
    const [selectedActivity, setSelectedActivity] = useState(null);
    const [searchTerm, setSearchTerm] = useState('');
    const [staffFilter, setStaffFilter] = useState('todos');
    const [toasts, setToasts] = useState([]);
    const [addLoading, setAddLoading] = useState(false);
    const [dataLoading, setDataLoading] = useState(true);
    const [newActivity, setNewActivity] = useState({ title: '', type: 'estrategica', date: '', endDate: '', timeStart: '', timeEnd: '', location: '', priority: 'media', assigned: [], description: '', actions: [''] });
    const [activityFiles, setActivityFiles] = useState([]);
    const [evidenceFiles, setEvidenceFiles] = useState([]);
    const [evidenceLoading, setEvidenceLoading] = useState(false);
    const [existingEvidence, setExistingEvidence] = useState([]);
    const [dbStaff, setDbStaff] = useState([]);
    const { perfil, puede, bandeja, actualizarAvisos } = usePlataforma(user?.uid);
    const [destino, setDestino] = useState(() => destinoDeEnlace(window.location.search));

    // Keep selected activity details dynamically synced with Firestore
    const activeSelectedActivity = useMemo(() => {
        if (!selectedActivity) return null;
        return activities.find(a => a.id === selectedActivity.id) || selectedActivity;
    }, [activities, selectedActivity]);

    // Active staff list (Firestore users with staffId, fallback to constants STAFF)
    const staff = useMemo(() => {
        return dbStaff.length > 0 ? dbStaff : STAFF;
    }, [dbStaff]);
    // Quien está de baja conserva su nombre en lo que registró, pero ya no recibe actividades.
    const activeStaff = useMemo(() => staff.filter(s => s.activo !== false), [staff]);

    // Cargar personal desde Firestore
    useEffect(() => {
        if (!user) return;
        const unsubscribe = subscribeUsuarios((users) => {
            const staffList = users
                .filter(u => u.staffId != null && u.nombre)
                .map(u => ({
                    id: parseInt(u.staffId),
                    name: u.nombre,
                    role: u.cargo || u.rol || 'Personal',
                    email: u.email,
                    phone: u.telefono || '',
                    activo: u.activo !== false,
                    initials: u.nombre.split(' ').filter(w => w.length > 2).slice(0, 2).map(w => w[0].toUpperCase()).join('') || u.nombre.substring(0, 2).toUpperCase()
                }));
            setDbStaff(staffList);
        });
        return () => unsubscribe();
    }, [user]);

    // Subscripción en tiempo real a actividades de Firestore
    useEffect(() => {
        if (!user) {
            setDataLoading(false);
            return;
        }
        setDataLoading(true);
        const unsubscribe = subscribeActividades((list) => {
            setActivities(list || []);
            setDataLoading(false);
        });
        return () => unsubscribe();
    }, [user]);




    // Fetch evidencias en tiempo real al abrir modal de Actividad
    useEffect(() => {
        if (activeSelectedActivity) {
            const unsubscribe = subscribeEvidencias(activeSelectedActivity.id, (evs) => {
                setExistingEvidence(evs || []);
            });
            return () => unsubscribe();
        } else {
            setExistingEvidence([]);
        }
    }, [selectedActivity]);



    const today = todayStr();
    const daysInMonth = getDaysInMonth(currentYear, currentMonth);
    const firstDay = getFirstDayOfMonth(currentYear, currentMonth);

    const addToast = (msg, type = 'info') => {
        const id = Date.now();
        setToasts(p => [...p, { id, msg, type }]);
        setTimeout(() => setToasts(p => p.filter(t => t.id !== id)), 4000);
    };

    const getActivitiesForDay = useCallback((day) => {
        const ds = fmtDate(currentYear, currentMonth, day);
        return activities.filter(a => a.date <= ds && (a.endDate || a.date) >= ds);
    }, [activities, currentMonth, currentYear]);

    const filteredActivities = useMemo(() => {
        let f = [...activities];
        if (searchTerm) f = f.filter(a => a.title.toLowerCase().includes(searchTerm.toLowerCase()));
        if (staffFilter !== 'todos') f = f.filter(a => a.assigned.includes(parseInt(staffFilter)));
        return f.sort((a, b) => {
            const aComplete = a.progress >= 100 ? 1 : 0;
            const bComplete = b.progress >= 100 ? 1 : 0;
            if (aComplete !== bComplete) return aComplete - bComplete;
            const dc = a.date.localeCompare(b.date);
            if (dc !== 0) return dc;
            const tA = (a.time || '').split('-')[0]?.trim() || '99:99';
            const tB = (b.time || '').split('-')[0]?.trim() || '99:99';
            return tA.localeCompare(tB);
        });
    }, [activities, searchTerm, staffFilter]);

    const stats = useMemo(() => ({ total: activities.length, completadas: activities.filter(a => a.status === 'completado').length, enProceso: activities.filter(a => a.status === 'en_proceso').length, pendientes: activities.filter(a => a.status === 'pendiente').length }), [activities]);

    const updateProgressAndStatus = async (activityId, checklist, evidencesCount, totalActions) => {
        const checklistCount = Object.values(checklist || {}).filter(Boolean).length;
        const maxCompleted = Math.max(checklistCount, evidencesCount);
        const progress = Math.min(100, Math.round((maxCompleted / totalActions) * 100));
        const status = progress >= 100 ? 'completado' : progress > 0 ? 'en_proceso' : 'pendiente';
        
        await updateActividad(activityId, {
            checklist,
            progress, progreso: progress,
            status, estado: status
        });
    };

    const handleAddActivity = async () => {
        if (!newActivity.title || !newActivity.date) { addToast('Complete titulo y fecha', 'error'); return; }
        const validActions = newActivity.actions.filter(a => a.trim());
        if (validActions.length === 0) { addToast('Debe agregar al menos 1 acción estratégica', 'error'); return; }
        const actId = `ACT-${Date.now()}`;
        setAddLoading(true);
        try {
            const uploadedAttachments = [];
            for (const file of activityFiles) {
                const url = await uploadAdjunto({ actividadId: actId, actividadNombre: newActivity.title, fecha: newActivity.date, file });
                uploadedAttachments.push({ name: file.name, url });
            }

            const actData = {
                ...newActivity,
                id: actId,
                status: 'pendiente',
                progress: 0,
                endDate: newActivity.endDate || newActivity.date,
                time: newActivity.timeStart && newActivity.timeEnd ? `${newActivity.timeStart} - ${newActivity.timeEnd}` : newActivity.timeStart || '',
                actions: newActivity.actions.filter(a => a.trim()),
                created_by: user?.nombre || 'Admin',
                checklist: {},
                attachments: uploadedAttachments
            };

            await addActividad(actData);

            setNewActivity({ title: '', type: 'estrategica', date: '', endDate: '', timeStart: '', timeEnd: '', location: '', priority: 'media', assigned: [], description: '', actions: [''] });
            setActivityFiles([]);
            setShowAddModal(false);
            addToast(perfil ? 'Actividad creada. El personal asignado recibirá un aviso en unos minutos.' : 'Actividad creada.', 'success');
        } catch (err) {
            addToast('Error al crear la actividad: ' + err.message, 'error');
        }
        setAddLoading(false);
    };

    const handleUploadEvidence = async (activity) => {
        if (evidenceFiles.length === 0) { addToast('Seleccione al menos un archivo', 'error'); return; }
        setEvidenceLoading(true);
        try {
            const uploadPromises = [];
            for (const file of evidenceFiles) {
                const enlace = await uploadEvidenciaDrive({
                    actividadNombre: activity.title,
                    fecha: activity.date || today,
                    file,
                });
                const evidenciaData = {
                    url: enlace,
                    name: file.name || 'Evidencia',
                    linkDrive: enlace,
                    uploadedBy: user?.nombre || 'Personal',
                    uploadedById: user?.uid || 'admin',
                };

                uploadPromises.push(addEvidencia(activity.id, evidenciaData));
            }
            await Promise.all(uploadPromises);

            const newEvidenceCount = existingEvidence.length + evidenceFiles.length;
            const totalActions = activity.actions?.length || 4;
            await updateProgressAndStatus(activity.id, activity.checklist || {}, newEvidenceCount, totalActions);

            addToast(`${evidenceFiles.length} evidencia(s) subida(s) correctamente`, 'success');
            setEvidenceFiles([]);
        } catch (err) {
            addToast('Error al subir evidencia: ' + err.message, 'error');
        }
        setEvidenceLoading(false);
    };

    const updateProgress = async (actId, progress) => {
        const status = progress >= 100 ? 'completado' : progress > 0 ? 'en_proceso' : 'pendiente';
        await updateActividad(actId, { progress, progreso: progress, status, estado: status });
    };

    const exportToCSV = () => {
        const sep = '\t';
        const h = ['N', 'Actividad', 'Tipo', 'Fecha Inicio', 'Fecha Fin', 'Horario', 'Lugar', 'Prioridad', 'Estado', 'Avance', 'Personal', 'Descripcion'];
        const r = activities.map((a, i) => [i + 1, a.title, typeConfig[a.type]?.label || a.type, a.date, a.endDate || a.date, a.time, a.location, priorityConfig[a.priority]?.label || a.priority, statusConfig[a.status]?.label || a.status, `${a.progress || 0}%`, a.assigned.map(id => staff.find(s => s.id === id)?.name || '').join('; '), a.description]);
        const csv = [h, ...r].map(row => row.map(c => `"${String(c || '').replace(/"/g, '""')}"`).join(sep)).join('\r\n');
        const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = `Planificador_AGEBATP_${monthNames[currentMonth]}_${currentYear}.csv`; link.click();
    };

    const unreadNotifs = bandeja.sin_leer;
    const isUserAdminCYE = Boolean(user && (user.rol === 'admin_cye' || (user.rol === 'admin' && (user.soloModulo === 'creayemprende' || user.modulo === 'creayemprende'))));
    const canCreate = !isUserAdminCYE && user && (isRole('admin') || isRole('jefatura') || isRole('personal'));
    const canExport = !isUserAdminCYE && (!user || isRole('admin') || isRole('jefatura') || isRole('personal'));

    const isUserJuradoEureka = !isUserAdminCYE && Boolean(user && (user.modulo === 'eureka' || (user.email && user.email.toLowerCase().startsWith('eureka'))));
    const isUserJuradoCYE = !isUserAdminCYE && Boolean(user && (user.modulo === 'creayemprende' || esCorreoJuradoCYE(user.email)));
    const isUserJuradoCOPAE = !isUserAdminCYE && Boolean(user && (user.modulo === 'copae' || esCorreoJuradoCOPAE(user.email)));
    const isUserJurado = !isUserAdminCYE && !isUserJuradoCOPAE && !isUserJuradoEureka && !isUserJuradoCYE && Boolean(user && (user.rol === 'jurado' || user.disciplinaId || (user.cargo && user.cargo.includes('Jurado'))));

    const ROLE_PERMS = {
        admin: ["juegosflorales", "eureka", "creayemprende", "copae", "calendario", "actividades", "personal", "expedientes", "monitoreo", "directorio"],
        admin_cye: ["creayemprende"],
        jefatura: ["juegosflorales", "eureka", "creayemprende", "copae", "calendario", "actividades", "personal", "expedientes", "monitoreo", "directorio"],
        personal: ["juegosflorales", "eureka", "creayemprende", "copae", "calendario", "actividades", "expedientes", "monitoreo", "directorio"],
        jurado: ["juegosflorales", "eureka", "creayemprende", "copae"],
        director: ["directorio"],
        publico: ["calendario"]
    };
    const perms = (isUserAdminCYE || isUserJuradoCYE)
        ? ["creayemprende"]
        : (isUserJuradoCOPAE
            ? ["copae"]
            : (isUserJuradoEureka
                ? ["eureka"]
                : (isUserJurado ? ["juegosflorales"] : (user ? [...(ROLE_PERMS[user.rol] || [])] : []))));

    const allTabs = [
        { id: 'juegosflorales', label: 'Juegos Florales', icon: 'clipboard' },
        { id: 'eureka', label: 'Eureka', icon: 'graduationCap' },
        { id: 'creayemprende', label: 'Crea y Emprende', icon: 'award' },
        { id: 'copae', label: 'COPAE', icon: 'award' },
        { id: 'calendario', label: 'Calendario', icon: 'calendar' },
        { id: 'actividades', label: 'Actividades', icon: 'list' },
        { id: 'personal', label: 'Personal', icon: 'users' },
        { id: 'expedientes', label: 'Expedientes', icon: 'folder' },
        { id: 'monitoreo', label: 'Monitoreo', icon: 'barChart' },
        { id: 'directorio', label: 'Directorio', icon: 'users' },
        { id: 'reclamos', label: 'Reclamos', icon: 'alert' }
    ];
    if (perfil && perfil.rol !== 'director') perms.push('reclamos');
    const tabs = allTabs.filter(t => perms.includes(t.id));

    // Abre lo que indica el enlace de un aviso cuando sus datos ya llegaron.
    useEffect(() => {
        if (!destino || !user || !perms.includes(destino.pestana)) return;
        if (destino.actividad && dataLoading) return;
        setActiveTab(destino.pestana);
        if (destino.actividad) {
            const actividad = activities.find(a => a.id === destino.actividad);
            if (actividad) setSelectedActivity(actividad);
            else addToast('Esa actividad ya no existe.', 'error');
        }
        if (destino.pestana !== 'monitoreo') setDestino(null);
        window.history.replaceState({}, '', window.location.pathname);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [destino, user, perfil, dataLoading]);

    useEffect(() => {
        if (!user) return;
        if (isUserAdminCYE || isUserJuradoCYE) {
            if (!perms.includes(activeTab)) {
                setActiveTab('creayemprende');
            }
        } else if (isUserJuradoCOPAE) {
            if (!perms.includes(activeTab)) {
                setActiveTab('copae');
            }
        } else if (isUserJuradoEureka) {
            if (!perms.includes(activeTab)) {
                setActiveTab('eureka');
            }
        } else if (isUserJurado) {
            if (!perms.includes(activeTab)) {
                setActiveTab('juegosflorales');
            }
        } else if (!perms.includes(activeTab) && tabs.length > 0) {
            setActiveTab(tabs[0].id);
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [activeTab, user, isUserJurado, isUserJuradoCYE, isUserJuradoEureka, isUserJuradoCOPAE, isUserAdminCYE]);


    if (!user) {
        return <LoginScreen />;
    }

    if (mustChangePassword) {
        return <ChangePasswordScreen />;
    }

    // Inline styles
    const S = {
        card: { background: '#FFFFFF', border: '1px solid #D6DCE8', borderRadius: 8, padding: 20, boxShadow: '0 1px 3px rgba(15,23,42,0.06)' },
        sectionTitle: { fontSize: 13, fontWeight: 700, color: '#122240', textTransform: 'uppercase', letterSpacing: 0.6, paddingBottom: 14, marginBottom: 16, borderBottom: '2px solid #F1F5F9', display: 'flex', alignItems: 'center', gap: 10 },
        badge: (bg, color, border) => ({ fontSize: 10, fontWeight: 700, padding: '3px 10px', borderRadius: 4, background: bg, color, border: `1px solid ${border || color + '30'}`, letterSpacing: 0.3 }),
        input: { width: '100%', padding: '10px 14px', borderRadius: 6, border: '1px solid #D6DCE8', background: '#FFFFFF', color: '#1E293B', fontFamily: "'DM Sans'", fontSize: 13 },
        label: { fontSize: 11, fontWeight: 700, color: '#475569', marginBottom: 6, display: 'block', textTransform: 'uppercase', letterSpacing: 0.6 },
        btn: (bg, color, border) => ({ padding: '8px 16px', borderRadius: 6, border: `1px solid ${border || bg}`, background: bg, color, cursor: 'pointer', fontFamily: "'DM Sans'", fontSize: 12, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 7, transition: 'all 0.15s' }),
        progressBar: (pct) => ({ height: 6, background: '#F1F5F9', borderRadius: 3, overflow: 'hidden', children: { height: '100%', borderRadius: 3, width: `${pct}%`, background: pct < 30 ? '#B91C1C' : pct < 70 ? '#B45309' : '#15803D', transition: 'width 0.3s' } })
    };

    return (
        <div style={{ minHeight: '100vh', background: '#F5F6FA', fontFamily: "'DM Sans',sans-serif", color: '#1E293B' }}>
            {/* TOASTS */}
            <div className="toast-container">
                {toasts.map(t => <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>)}
            </div>

            <header style={{ background: 'linear-gradient(180deg,#0C1929 0%,#122240 100%)', borderBottom: '3px solid #CA8A04', position: 'sticky', top: 0, zIndex: 50 }}>
                <div style={{ maxWidth: 1400, margin: '0 auto', padding: '14px 28px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                        <img src="/logo.png" alt="AGEBATP" style={{ width: 46, height: 46 }} />
                        <div>
                            <div style={{ fontFamily: "'DM Serif Display',Georgia,serif", fontSize: 22, color: '#FFFFFF', letterSpacing: 0.2 }}>Planificador AGEBATP</div>
                            <div style={{ fontSize: 11, color: '#94A3B8', fontWeight: 500, marginTop: 2 }}>UGEL San Aurelio · Educación Básica Alternativa y Técnico-Productiva</div>
                        </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        {canExport && <button onClick={exportToCSV} style={S.btn('rgba(255,255,255,0.06)', '#E2E8F0', 'rgba(255,255,255,0.15)')}><Icon name="download" size={14} />Exportar</button>}
                        {canCreate && <button onClick={() => setShowAddModal(true)} style={S.btn('#1E4D7B', '#FFFFFF', '#2563A0')}><Icon name="plus" size={14} />Nueva Actividad</button>}
                        {perfil && <div style={{ position: 'relative' }}>
                            <button onClick={() => setShowNotifPanel(!showNotifPanel)} style={{ padding: '8px 10px', borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'rgba(255,255,255,0.06)', color: '#E2E8F0', cursor: 'pointer', display: 'flex', alignItems: 'center' }} aria-label={`Avisos, ${unreadNotifs} sin leer`}>
                                <Icon name="bell" size={14} />
                                {unreadNotifs > 0 && <span style={{ position: 'absolute', top: -3, right: -3, width: 18, height: 18, borderRadius: '50%', background: '#B91C1C', color: 'white', fontSize: 10, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px solid #0C1929' }}>{unreadNotifs > 99 ? '99+' : unreadNotifs}</span>}
                            </button>
                        </div>}
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                            <div style={{ width: 32, height: 32, borderRadius: 6, background: '#1B3A5C', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 10, fontWeight: 700 }}>{(user.nombre || '').split(' ').map(n => n[0] || '').slice(0, 2).join('')}</div>
                            <div className="hide-mobile"><div style={{ fontSize: 11, color: '#E2E8F0', fontWeight: 600 }}>{(user.nombre || '').split(' ').slice(0, 2).join(' ')}</div><div style={{ fontSize: 9, color: '#94A3B8', textTransform: 'uppercase' }}>{user.rol}</div></div>
                            <button onClick={logout} style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid rgba(255,255,255,0.15)', background: 'transparent', color: '#E2E8F0', cursor: 'pointer' }}><Icon name="logOut" size={14} /></button>
                        </div>
                    </div>
                </div>
                <nav style={{ maxWidth: 1400, margin: '0 auto', padding: '0 28px', display: 'flex', gap: 0, borderTop: '1px solid rgba(255,255,255,0.06)', overflowX: 'auto' }}>
                    {tabs.map(tab => (
                        <button key={tab.id} onClick={() => setActiveTab(tab.id)}
                            style={{ padding: '11px 20px', fontSize: 12, fontWeight: 600, color: activeTab === tab.id ? '#CA8A04' : '#94A3B8', cursor: 'pointer', border: 'none', background: 'transparent', fontFamily: "'DM Sans'", borderBottom: activeTab === tab.id ? '2px solid #CA8A04' : '2px solid transparent', whiteSpace: 'nowrap', display: 'flex', alignItems: 'center', gap: 7, letterSpacing: 0.3 }}>
                            <Icon name={tab.icon} size={14} />{tab.label}
                        </button>
                    ))}
                </nav>
            </header>

            {/* NOTIF PANEL */}
            {perfil && showNotifPanel && (
                <PanelAvisos bandeja={bandeja} alActualizar={actualizarAvisos} alCerrar={() => setShowNotifPanel(false)}
                    alAbrir={(d) => { setShowNotifPanel(false); setDestino(d); }} />
            )}


            {/* MAIN */}
            <main style={{ maxWidth: 1400, margin: '0 auto', padding: '24px 28px' }}>
                <Suspense fallback={<Cargando />}>
                {/* STATS / WELCOME BANNER */}
                {activeTab === 'creayemprende' ? (
                    <div style={{
                        background: 'linear-gradient(135deg, #0C1929 0%, #1E3A5F 50%, #122240 100%)',
                        border: '1px solid #334155',
                        borderLeft: '5px solid #CA8A04',
                        borderRadius: 10,
                        padding: '18px 24px',
                        marginBottom: 24,
                        boxShadow: '0 4px 14px rgba(12,25,41,0.15)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        flexWrap: 'wrap',
                        gap: 16
                    }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
                            <div>
                                <h2 style={{ fontFamily: "'DM Serif Display', Georgia, serif", fontSize: 22, color: '#FFFFFF', margin: 0, letterSpacing: 0.5 }}>
                                    CONCURSO NACIONAL CREA Y EMPRENDE 2026
                                </h2>
                                <div style={{ fontSize: 12, color: '#FDE047', fontWeight: 700, marginTop: 4, letterSpacing: 0.5 }}>
                                    Etapa UGEL San Aurelio &nbsp;·&nbsp; Evaluación: 16 de setiembre de 2026 &nbsp;·&nbsp; Expoferia presencial
                                </div>
                                <div style={{ fontSize: 11, color: '#94A3B8', marginTop: 3 }}>
                                    Bases Específicas 2026 — Anexo D &nbsp;·&nbsp; Comisión Organizadora UGEL San Aurelio
                                </div>
                            </div>
                        </div>
                    </div>
                ) : activeTab === 'eureka' ? (
                    <div style={{
                        background: 'linear-gradient(135deg, #0C1929 0%, #1E3A5F 50%, #122240 100%)',
                        border: '1px solid #334155',
                        borderLeft: '5px solid #16A34A',
                        borderRadius: 10,
                        padding: '18px 24px',
                        marginBottom: 24,
                        boxShadow: '0 4px 14px rgba(12,25,41,0.15)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        flexWrap: 'wrap',
                        gap: 16
                    }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
                            <img src="/logo-eureka.png" alt="Logo Eureka" style={{ height: 64, width: 'auto', objectFit: 'contain', background: '#FFFFFF', padding: 6, borderRadius: 8, boxShadow: '0 2px 8px rgba(0,0,0,0.2)' }} />
                            <div>
                                <h2 style={{ fontFamily: "'DM Serif Display', Georgia, serif", fontSize: 22, color: '#FFFFFF', margin: 0, letterSpacing: 0.5 }}>
                                    FERIA ESCOLAR NACIONAL DE CIENCIA Y TECNOLOGÍA EUREKA 2026
                                </h2>
                                <div style={{ fontSize: 12, color: '#FDE047', fontWeight: 700, marginTop: 4, letterSpacing: 0.5 }}>
                                    Etapa UGEL San Aurelio &nbsp;·&nbsp; DRE San Aurelio &nbsp;·&nbsp; "Ciencia, tecnología e innovación para el desarrollo"
                                </div>
                                <div style={{ fontSize: 11, color: '#94A3B8', marginTop: 3 }}>
                                    R.V.M. N.° 097-2024-MINEDU &nbsp;·&nbsp; Comisión Organizadora AGEBATP UGEL San Aurelio
                                </div>
                            </div>
                        </div>
                    </div>
                ) : activeTab === 'juegosflorales' ? (
                    <div style={{
                        background: 'linear-gradient(135deg, #0C1929 0%, #1E3A5F 50%, #122240 100%)',
                        border: '1px solid #334155',
                        borderLeft: '5px solid #CA8A04',
                        borderRadius: 10,
                        padding: '18px 24px',
                        marginBottom: 24,
                        boxShadow: '0 4px 14px rgba(12,25,41,0.15)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        flexWrap: 'wrap',
                        gap: 16
                    }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
                            <img src="/logo-juegos-florales.png" alt="Logo Juegos Florales" style={{ height: 64, width: 'auto', objectFit: 'contain', background: '#FFFFFF', padding: 6, borderRadius: 8, boxShadow: '0 2px 8px rgba(0,0,0,0.2)' }} />
                            <div>
                                <h2 style={{ fontFamily: "'DM Serif Display', Georgia, serif", fontSize: 22, color: '#FFFFFF', margin: 0, letterSpacing: 0.5 }}>
                                    JUEGOS FLORALES ESCOLARES NACIONALES 2026
                                </h2>
                                <div style={{ fontSize: 12, color: '#FDE047', fontWeight: 700, marginTop: 4, letterSpacing: 0.5 }}>
                                    Eje Temático 2026: "Sentir, pensar y crear para convivir" &nbsp;·&nbsp; Etapa UGEL San Aurelio
                                </div>
                                <div style={{ fontSize: 11, color: '#94A3B8', marginTop: 3 }}>
                                    RVM N.° 106-2026-MINEDU &nbsp;·&nbsp; Comunicado 01 — Comisión Organizadora UGEL San Aurelio
                                </div>
                            </div>
                        </div>
                    </div>
                ) : activeTab === 'copae' ? (
                    <div style={{
                        background: 'linear-gradient(135deg, #0C1929 0%, #1E3A8A 50%, #172554 100%)',
                        border: '1px solid #334155',
                        borderLeft: '5px solid #F59E0B',
                        borderRadius: 10,
                        padding: '18px 24px',
                        marginBottom: 24,
                        boxShadow: '0 4px 14px rgba(12,25,41,0.15)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        flexWrap: 'wrap',
                        gap: 16
                    }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
                            <div style={{ background: '#FFFFFF', padding: 8, borderRadius: 10, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 2px 8px rgba(0,0,0,0.2)' }}>
                                <Icon name="award" size={40} color="#1E3A8A" />
                            </div>
                            <div>
                                <h2 style={{ fontFamily: "'DM Serif Display', Georgia, serif", fontSize: 22, color: '#FFFFFF', margin: 0, letterSpacing: 0.5 }}>
                                    PRECONGRESO DE COPAE – UGEL San Aurelio
                                </h2>
                                <div style={{ fontSize: 12, color: '#FDE047', fontWeight: 700, marginTop: 4, letterSpacing: 0.5 }}>
                                    Consejo de Participación Escolar &nbsp;·&nbsp; «Mi voz, mi propuesta» &nbsp;·&nbsp; Educación Básica Alternativa
                                </div>
                                <div style={{ fontSize: 11, color: '#94A3B8', marginTop: 3 }}>
                                    Área de Gestión de la Educación Básica Alternativa y Técnico-Productiva (AGEBATP) &nbsp;·&nbsp; UGEL San Aurelio
                                </div>
                            </div>
                        </div>
                    </div>
                ) : (
                    <div className="stats-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(180px,1fr))', gap: 14, marginBottom: 24 }}>
                        {[
                            { n: stats.total, label: 'Total Actividades', color: '#1E4D7B' },
                            { n: stats.completadas, label: 'Completadas', color: '#15803D' },
                            { n: stats.enProceso, label: 'En Proceso', color: '#B45309' },
                            { n: stats.pendientes, label: 'Pendientes', color: '#B91C1C' },
                        ].map((s, i) => (
                            <div key={i} style={{ ...S.card, padding: '18px 20px', position: 'relative', overflow: 'hidden', animation: `fadeIn 0.3s ease ${i * 0.05}s both` }}>
                                <div style={{ position: 'absolute', top: 0, left: 0, width: 4, height: '100%', background: s.color }} />
                                <div style={{ fontFamily: "'JetBrains Mono'", fontSize: 30, fontWeight: 600, letterSpacing: -1, lineHeight: 1, color: s.color }}>{s.n}</div>
                                <div style={{ fontSize: 11, color: '#64748B', fontWeight: 600, textTransform: 'uppercase', letterSpacing: 0.8, marginTop: 6 }}>{s.label}</div>
                            </div>
                        ))}
                    </div>
                )}

                {/* TAB CONTENT: CALENDARIO */}
                {activeTab === 'calendario' && (
                    <div className="grid-calendar" style={{ display: 'grid', gridTemplateColumns: '1fr 380px', gap: 20, alignItems: 'start' }}>
                        <div>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 18, flexWrap: 'wrap', gap: 12 }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                                    <button onClick={() => { if (currentMonth === 0) { setCurrentMonth(11); setCurrentYear(y => y - 1) } else setCurrentMonth(m => m - 1) }} style={{ width: 34, height: 34, borderRadius: 6, border: '1px solid #D6DCE8', background: '#FFFFFF', color: '#334155', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}><Icon name="chevronLeft" size={16} /></button>
                                    <span style={{ fontFamily: "'DM Serif Display',Georgia,serif", fontSize: 24, color: '#122240' }}>{monthNames[currentMonth]} {currentYear}</span>
                                    <button onClick={() => { if (currentMonth === 11) { setCurrentMonth(0); setCurrentYear(y => y + 1) } else setCurrentMonth(m => m + 1) }} style={{ width: 34, height: 34, borderRadius: 6, border: '1px solid #D6DCE8', background: '#FFFFFF', color: '#334155', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}><Icon name="chevronRight" size={16} /></button>
                                </div>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7,1fr)', gap: 3 }}>
                                {dayNames.map(d => <div key={d} style={{ padding: '10px 4px', textAlign: 'center', fontSize: 11, fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: 1, background: '#F8FAFC', borderRadius: 4 }}>{d}</div>)}
                                {Array.from({ length: firstDay }, (_, i) => <div key={`e${i}`} style={{ minHeight: 36, background: '#F8FAFC', borderRadius: 4 }} />)}
                                {Array.from({ length: daysInMonth }, (_, i) => {
                                    const day = i + 1, ds = fmtDate(currentYear, currentMonth, day), acts = getActivitiesForDay(day), isToday = ds === today, isSel = selectedDay === day;
                                    return (
                                        <div key={day} onClick={() => setSelectedDay(isSel ? null : day)}
                                            style={{ minHeight: 96, background: isSel ? '#FEF9C3' : '#FFFFFF', border: `1px solid ${isToday ? '#1E4D7B' : isSel ? '#CA8A04' : '#E8ECF3'}`, borderRadius: 4, padding: '6px 8px', cursor: 'pointer', boxShadow: isToday ? 'inset 0 0 0 1px #1E4D7B' : 'none' }}>
                                            <div style={{ fontFamily: "'JetBrains Mono'", fontSize: 12, fontWeight: 600, color: isToday ? '#FFFFFF' : '#334155', marginBottom: 4, ...(isToday ? { background: '#1B3A5C', width: 24, height: 24, borderRadius: '50%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' } : {}) }}>{day}</div>
                                            {acts.slice(0, 3).map(a => (
                                                <div key={a.id} style={{ fontSize: 9, padding: '2px 5px', borderRadius: 3, fontWeight: 600, marginBottom: 2, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', background: typeConfig[a.type]?.bg, color: typeConfig[a.type]?.color, borderLeft: `2px solid ${typeConfig[a.type]?.color}` }}>{a.title.substring(0, 20)}</div>
                                            ))}
                                            {acts.length > 3 && <div style={{ fontSize: 9, color: '#94A3B8', textAlign: 'center', fontWeight: 600 }}>+{acts.length - 3} mas</div>}
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                        <div>
                            <div style={S.card}>
                                <div style={S.sectionTitle}><Icon name="calendar" size={16} color="#1E4D7B" />{selectedDay ? `${selectedDay} de ${monthNames[currentMonth]}` : 'Próximas Actividades'}</div>
                                {(selectedDay ? getActivitiesForDay(selectedDay) : filteredActivities.slice(0, 5)).map(a => (
                                    <div key={a.id} onClick={() => setSelectedActivity(a)} style={{ ...S.card, borderLeft: `4px solid ${priorityConfig[a.priority]?.color}`, padding: 14, marginBottom: 10, cursor: 'pointer' }}>
                                        <div style={{ fontSize: 14, fontWeight: 700, color: '#122240', marginBottom: 6 }}>{a.title}</div>
                                        <div style={{ fontSize: 11, color: '#64748B', display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}><Icon name="calendar" size={11} />{a.date}</span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}><Icon name="clock" size={11} />{a.time}</span>
                                        </div>
                                        <div style={{ fontSize: 11, color: '#64748B', display: 'flex', gap: 4, alignItems: 'center', marginTop: 4 }}><Icon name="mapPin" size={11} />{a.location}</div>
                                        <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
                                            <span style={S.badge(statusConfig[a.status]?.bg, statusConfig[a.status]?.color)}>{statusConfig[a.status]?.label}</span>
                                            <span style={S.badge(priorityConfig[a.priority]?.bg, priorityConfig[a.priority]?.color, priorityConfig[a.priority]?.border)}>{priorityConfig[a.priority]?.label}</span>
                                        </div>
                                        <div style={{ height: 6, background: '#F1F5F9', borderRadius: 3, marginTop: 10, overflow: 'hidden' }}><div style={{ height: '100%', borderRadius: 3, width: `${a.progress}%`, background: a.progress < 30 ? '#B91C1C' : a.progress < 70 ? '#B45309' : '#15803D', transition: 'width 0.3s' }} /></div>
                                        <div style={{ fontSize: 10, color: '#94A3B8', marginTop: 4, textAlign: 'right', fontFamily: "'JetBrains Mono'", fontWeight: 600 }}>{a.progress}% completado</div>
                                    </div>
                                ))}
                                {selectedDay && getActivitiesForDay(selectedDay).length === 0 && <div style={{ textAlign: 'center', padding: 24, color: '#94A3B8', fontSize: 13 }}>Sin actividades programadas.</div>}
                            </div>
                        </div>
                    </div>
                )}

                {/* ACTIVIDADES */}
                {activeTab === 'actividades' && (
                    <div>
                        <div style={{ display: 'flex', gap: 12, marginBottom: 20, flexWrap: 'wrap' }}>
                            <input placeholder="Buscar actividad..." value={searchTerm} onChange={e => setSearchTerm(e.target.value)} style={{ ...S.input, maxWidth: 320 }} />
                            <select value={staffFilter} onChange={e => setStaffFilter(e.target.value)} style={{ ...S.input, maxWidth: 280 }}>
                                <option value="todos">Todo el personal</option>
                                {activeStaff.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                            </select>
                        </div>
                        {filteredActivities.map(a => (
                            <div key={a.id} onClick={() => setSelectedActivity(a)} style={{ ...S.card, borderLeft: `4px solid ${priorityConfig[a.priority]?.color}`, padding: 16, marginBottom: 12, cursor: 'pointer' }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', gap: 12, flexWrap: 'wrap' }}>
                                    <div style={{ flex: 1, minWidth: 200 }}>
                                        <div style={{ fontSize: 14, fontWeight: 700, color: '#122240', marginBottom: 6 }}>{a.title}</div>
                                        <div style={{ fontSize: 11, color: '#64748B', display: 'flex', gap: 16, flexWrap: 'wrap' }}>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}><Icon name="calendar" size={11} />{a.date}</span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}><Icon name="clock" size={11} />{a.time}</span>
                                            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}><Icon name="mapPin" size={11} />{a.location}</span>
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                                        <span style={S.badge(typeConfig[a.type]?.bg, typeConfig[a.type]?.color)}>{typeConfig[a.type]?.label}</span>
                                        <span style={S.badge(priorityConfig[a.priority]?.bg, priorityConfig[a.priority]?.color, priorityConfig[a.priority]?.border)}>{priorityConfig[a.priority]?.label}</span>
                                        {(() => {
                                            if (a.progress >= 100) return <span style={S.badge('#F0FDF4', '#15803D', '#BBF7D0')}>COMPLETADO</span>;
                                            const sla = calcularSLA(a.endDate || a.date);
                                            const bg = sla === 'danger' ? '#FEF2F2' : sla === 'warning' ? '#FFFBEB' : '#F0FDF4';
                                            const fg = sla === 'danger' ? '#B91C1C' : sla === 'warning' ? '#B45309' : '#15803D';
                                            const border = sla === 'danger' ? '#FECACA' : sla === 'warning' ? '#FDE68A' : '#BBF7D0';
                                            const text = sla === 'danger' ? 'RETRASO CRÍTICO' : sla === 'warning' ? 'ATRASADO' : 'EN PLAZO';
                                            return <span style={S.badge(bg, fg, border)}>{text}</span>;
                                        })()}
                                    </div>
                                </div>
                                {a.description && <div style={{ fontSize: 12, color: '#64748B', marginTop: 8 }}>{a.description}</div>}
                                <div style={{ display: 'flex', gap: 6, marginTop: 10, flexWrap: 'wrap' }}>
                                    {a.assigned.map(id => { const s = staff.find(x => x.id === id); return s ? <div key={id} style={{ display: 'flex', alignItems: 'center', gap: 6, background: '#F8FAFC', border: '1px solid #E8ECF3', padding: '4px 10px', borderRadius: 4, fontSize: 11, fontWeight: 600, color: '#475569' }}><div style={{ width: 20, height: 20, borderRadius: 4, background: '#1B3A5C', color: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 8, fontWeight: 700 }}>{s.initials}</div>{s.name.split(' ').slice(0, 2).join(' ')}</div> : null; })}
                                </div>
                                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 10 }}>
                                    <div style={{ flex: 1, height: 6, background: '#F1F5F9', borderRadius: 3, overflow: 'hidden' }}><div style={{ height: '100%', borderRadius: 3, width: `${a.progress}%`, background: a.progress < 30 ? '#B91C1C' : a.progress < 70 ? '#B45309' : '#15803D' }} /></div>
                                    <span style={{ fontFamily: "'JetBrains Mono'", fontSize: 12, fontWeight: 600, minWidth: 40, textAlign: 'right', color: a.progress < 30 ? '#B91C1C' : a.progress < 70 ? '#B45309' : '#15803D' }}>{a.progress}%</span>
                                    <input type="range" min="0" max="100" value={a.progress} onChange={e => { e.stopPropagation(); updateProgress(a.id, parseInt(e.target.value)); }} onClick={e => e.stopPropagation()} style={{ width: 90, accentColor: '#1E4D7B' }} />
                                </div>
                            </div>
                        ))}
                    </div>
                )}
 
                {/* PERSONAL */}
                {activeTab === 'personal' && puede(PERMISO.PERSONAL) && <AccesosPersonal perfil={perfil} avisar={addToast} />}
                {activeTab === 'personal' && isRole('admin') && !plataformaActiva && (
                    <p className="pl-seccion">Para agregar o dar de baja al personal falta activar AGEBATP Digital.</p>
                )}
                {activeTab === 'personal' && (
                    <div className="grid-personal" style={{ display: 'grid', gridTemplateColumns: '1fr 380px', gap: 20, alignItems: 'start' }}>
                        <div style={S.card}>
                            <div style={{ ...S.sectionTitle, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}><span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Icon name="users" size={16} color="#1E4D7B" />Equipo AGEBATP - Monitoreo Diario</span>
                            </div>
                            {activeStaff.map(s => {
                                const sa = activities.filter(a => a.assigned.includes(s.id));
                                const avg = sa.length ? Math.round(sa.reduce((sum, a) => sum + a.progress, 0) / sa.length) : 0;
                                return (
                                    <div key={s.id} style={{ display: 'flex', alignItems: 'center', gap: 14, padding: 14, ...S.card, marginBottom: 8 }}>
                                        <div style={{ width: 42, height: 42, borderRadius: 6, background: '#1B3A5C', color: '#FFFFFF', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: 13, flexShrink: 0 }}>{s.initials}</div>
                                        <div style={{ flex: 1 }}>
                                            <div style={{ fontSize: 13, fontWeight: 700, color: '#122240' }}>{s.name}</div>
                                            <div style={{ fontSize: 11, color: '#64748B' }}>{s.role} {s.email && <span style={{ marginLeft: 8, color: '#94A3B8' }}>{s.email}</span>}</div>
                                            <div style={{ fontSize: 11, color: '#64748B', marginTop: 4 }}>{sa.length} actividad{sa.length !== 1 ? 'es' : ''} | Avance: {avg}%</div>
                                            <div style={{ height: 6, background: '#F1F5F9', borderRadius: 3, marginTop: 6, overflow: 'hidden' }}><div style={{ height: '100%', borderRadius: 3, width: `${avg}%`, background: avg < 30 ? '#B91C1C' : avg < 70 ? '#B45309' : '#15803D' }} /></div>
                                        </div>
                                        <div style={{ fontFamily: "'JetBrains Mono'", fontSize: 22, fontWeight: 700, color: avg < 30 ? '#B91C1C' : avg < 70 ? '#B45309' : '#15803D' }}>{avg}%</div>
                                    </div>
                                );
                            })}
                        </div>
                        <div style={S.card}>
                            <div style={S.sectionTitle}><Icon name="barChart" size={16} color="#1E4D7B" />Resumen del Equipo</div>
                            <div style={{ textAlign: 'center', padding: 20 }}><div style={{ fontSize: 52, fontWeight: 700, fontFamily: "'JetBrains Mono'", color: '#1B3A5C' }}>{activeStaff.length}</div><div style={{ fontSize: 11, color: '#64748B', fontWeight: 600, textTransform: 'uppercase', letterSpacing: 0.8, marginTop: 6 }}>Personal Activo</div></div>
                        </div>
                    </div>
                )}

                {/* RECLAMOS */}
                {activeTab === 'reclamos' && perfil && <Reclamos puede={puede} personaId={perfil.id} avisar={addToast} />}

                {/* EXPEDIENTES */}
                {activeTab === 'expedientes' && (
                    <EsinadExpedientes />
                )}

                {/* MONITOREO */}
                {activeTab === 'monitoreo' && (
                    <MonitoreoModule destino={destino?.pestana === 'monitoreo' ? destino : null} puedePreparar={puede(PERMISO.INFORMES)} alLlegar={() => setDestino(null)} />
                )}

                {/* DIRECTORIO */}
                {activeTab === 'directorio' && (
                    <DirectorioModule />
                )}

                {/* JUEGOS FLORALES */}
                {activeTab === 'juegosflorales' && (
                    <JuegosFloralesModule />
                )}

                {/* EUREKA — Feria Escolar Nacional de Ciencia y Tecnologia */}
                {activeTab === 'eureka' && (
                    <EurekaModule />
                )}

                {/* CREA Y EMPRENDE — Concurso Nacional Crea y Emprende 2026 */}
                {activeTab === 'creayemprende' && (
                    <CreaEmprendeModule />
                )}

                {/* PRECONGRESO COPAE — «Mi voz, mi propuesta» */}
                {activeTab === 'copae' && (
                    <COPAEModule />
                )}
                </Suspense>
            </main>

            {/* ADD ACTIVITY MODAL */}
            {showAddModal && (
                <div style={{ position: 'fixed', inset: 0, background: 'rgba(12,25,41,0.6)', zIndex: 100, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20, backdropFilter: 'blur(3px)' }} onClick={() => setShowAddModal(false)}>
                    <div style={{ ...S.card, padding: 28, width: '100%', maxWidth: 600, maxHeight: '85vh', overflowY: 'auto', animation: 'fadeIn 0.2s ease' }} onClick={e => e.stopPropagation()}>
                        <div style={{ fontFamily: "'DM Serif Display',serif", fontSize: 20, color: '#122240', marginBottom: 24, paddingBottom: 16, borderBottom: '2px solid #F1F5F9' }}>Registrar Nueva Actividad</div>
                        <div style={{ marginBottom: 16 }}><label style={S.label}>Denominacion de la Actividad</label><input placeholder="Titulo de la actividad" value={newActivity.title} onChange={e => setNewActivity({ ...newActivity, title: e.target.value })} style={S.input} /></div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 16 }}>
                            <div><label style={S.label}>Tipo</label><select value={newActivity.type} onChange={e => setNewActivity({ ...newActivity, type: e.target.value })} style={S.input}>{Object.entries(typeConfig).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select></div>
                            <div><label style={S.label}>Prioridad</label><select value={newActivity.priority} onChange={e => setNewActivity({ ...newActivity, priority: e.target.value })} style={S.input}>{Object.entries(priorityConfig).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select></div>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 16 }}>
                            <div><label style={S.label}>Fecha Inicio</label><input type="date" value={newActivity.date} onChange={e => setNewActivity({ ...newActivity, date: e.target.value })} style={S.input} /></div>
                            <div><label style={S.label}>Fecha Termino</label><input type="date" value={newActivity.endDate} onChange={e => setNewActivity({ ...newActivity, endDate: e.target.value })} style={S.input} /></div>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 16 }}>
                            <div><label style={S.label}>Hora Inicio</label><input type="time" value={newActivity.timeStart} onChange={e => setNewActivity({ ...newActivity, timeStart: e.target.value })} style={S.input} /></div>
                            <div><label style={S.label}>Hora Fin</label><input type="time" value={newActivity.timeEnd} onChange={e => setNewActivity({ ...newActivity, timeEnd: e.target.value })} style={S.input} /></div>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: 14, marginBottom: 16 }}>
                            <div><label style={S.label}>Lugar</label><input placeholder="Ubicacion" value={newActivity.location} onChange={e => setNewActivity({ ...newActivity, location: e.target.value })} style={S.input} /></div>
                        </div>
                        <div style={{ marginBottom: 16 }}><label style={S.label}>Descripcion</label><textarea placeholder="Objetivos de la actividad" value={newActivity.description} onChange={e => setNewActivity({ ...newActivity, description: e.target.value })} style={{ ...S.input, resize: 'vertical', minHeight: 80 }} /></div>
                        <div style={{ marginBottom: 16 }}>
                            <label style={S.label}>Personal Asignado</label>
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
                                {activeStaff.map(s => <label key={s.id} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 10px', borderRadius: 4, cursor: 'pointer', fontSize: 12 }}><input type="checkbox" checked={newActivity.assigned.includes(s.id)} onChange={e => { if (e.target.checked) setNewActivity({ ...newActivity, assigned: [...newActivity.assigned, s.id] }); else setNewActivity({ ...newActivity, assigned: newActivity.assigned.filter(x => x !== s.id) }) }} style={{ accentColor: '#1E4D7B' }} />{s.name.split(' ').slice(0, 3).join(' ')}</label>)}
                            </div>
                        </div>
                        <div style={{ marginBottom: 16 }}>
                            <label style={S.label}>Acciones Estrategicas</label>
                            {newActivity.actions.map((action, idx) => (
                                <div key={idx} style={{ display: 'flex', gap: 8, marginBottom: 6 }}>
                                    <span style={{ fontFamily: "'JetBrains Mono'", fontSize: 12, fontWeight: 600, color: '#94A3B8', padding: '10px 0', minWidth: 24 }}>{String(idx + 1).padStart(2, '0')}</span>
                                    <input placeholder={`Acción ${idx + 1}`} value={action} onChange={e => { const a = [...newActivity.actions]; a[idx] = e.target.value; setNewActivity({ ...newActivity, actions: a }); }} style={{ ...S.input, flex: 1 }} />
                                    {idx === newActivity.actions.length - 1 && <button onClick={() => setNewActivity({ ...newActivity, actions: [...newActivity.actions, ''] })} style={{ padding: '8px 14px', border: '1px solid #D6DCE8', borderRadius: 6, background: '#F8FAFC', cursor: 'pointer', fontSize: 13, fontWeight: 700, color: '#475569' }}>+</button>}
                                </div>
                            ))}
                        </div>
                        {/* File Attachments (optional) */}
                        <div style={{ marginBottom: 16 }}>
                            <FileAttachment
                                files={activityFiles}
                                onChange={setActivityFiles}
                                label="Adjuntar archivos (opcional)"
                                compact
                            />
                        </div>
                        <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 24, paddingTop: 16, borderTop: '1px solid #E8ECF3' }}>
                            <button onClick={() => { setShowAddModal(false); setActivityFiles([]); }} style={S.btn('#FFFFFF', '#475569', '#D6DCE8')}>Cancelar</button>
                            <button onClick={handleAddActivity} disabled={addLoading} style={{ ...S.btn('#1B3A5C', '#FFFFFF', '#1E4D7B'), opacity: addLoading ? 0.7 : 1 }}>
                                {addLoading ? <span className="spinner" /> : 'Guardar Actividad'}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* DETAIL MODAL */}
            {activeSelectedActivity && (
                <div style={{ position: 'fixed', inset: 0, background: 'rgba(12,25,41,0.6)', zIndex: 100, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20, backdropFilter: 'blur(3px)' }} onClick={() => setSelectedActivity(null)}>
                    <div style={{ ...S.card, padding: 28, width: '100%', maxWidth: 600, maxHeight: '85vh', overflowY: 'auto', animation: 'fadeIn 0.2s ease' }} onClick={e => e.stopPropagation()}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: 20 }}>
                            <div>
                                <div style={{ fontSize: 10, fontWeight: 700, color: typeConfig[activeSelectedActivity.type]?.color, textTransform: 'uppercase', letterSpacing: 1 }}>{typeConfig[activeSelectedActivity.type]?.label}</div>
                                <div style={{ fontFamily: "'DM Serif Display',serif", fontSize: 20, color: '#122240', marginTop: 4 }}>{activeSelectedActivity.title}</div>
                            </div>
                            <button onClick={() => setSelectedActivity(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: '#94A3B8' }}><Icon name="x" size={20} /></button>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10, marginBottom: 20 }}>
                            {[{ icon: 'calendar', label: 'Fecha', value: activeSelectedActivity.date }, { icon: 'clock', label: 'Horario', value: activeSelectedActivity.time }, { icon: 'mapPin', label: 'Lugar', value: activeSelectedActivity.location }].map((d, i) => (
                                <div key={i} style={{ background: '#F8FAFC', border: '1px solid #E8ECF3', padding: 12, borderRadius: 6, textAlign: 'center' }}>
                                    <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 4 }}><Icon name={d.icon} size={14} color="#1E4D7B" /></div>
                                    <div style={{ fontSize: 10, color: '#64748B', textTransform: 'uppercase', fontWeight: 600 }}>{d.label}</div>
                                    <div style={{ fontSize: 12, fontWeight: 700, color: '#334155', marginTop: 2 }}>{d.value}</div>
                                </div>
                            ))}
                        </div>
                        {activeSelectedActivity.description && <div style={{ fontSize: 13, color: '#475569', marginBottom: 20, lineHeight: 1.7, padding: 14, background: '#F8FAFC', borderRadius: 6, border: '1px solid #E8ECF3' }}>{activeSelectedActivity.description}</div>}
                        <div style={{ marginBottom: 20 }}>
                            <div style={S.label}>Avance de la Actividad (Evidencia o Checklist)</div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                                <div style={{ flex: 1, height: 10, background: '#F1F5F9', borderRadius: 5, overflow: 'hidden' }}><div style={{ height: '100%', borderRadius: 5, width: `${activeSelectedActivity.progress}%`, background: activeSelectedActivity.progress < 30 ? '#B91C1C' : activeSelectedActivity.progress < 70 ? '#B45309' : '#15803D' }} /></div>
                                <span style={{ fontFamily: "'JetBrains Mono'", fontWeight: 700, fontSize: 18 }}>{activeSelectedActivity.progress}%</span>
                            </div>
                            <div style={{ fontSize: 10, color: '#64748B', marginTop: 6 }}>* El progreso aumenta un {activeSelectedActivity.actions?.length > 0 ? Math.round(100 / Math.max(1, activeSelectedActivity.actions.length)) : 25}% por cada acción completada (checklist o evidencia). {activeSelectedActivity.actions?.length > 0 ? activeSelectedActivity.actions.length : 4} acción(es) para 100%.</div>
                        </div>
                        <div style={{ marginBottom: 20 }}>
                            <div style={S.label}>Personal Asignado</div>
                            {activeSelectedActivity.assigned.map(id => { const s = staff.find(x => x.id === id); return s ? <div key={id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 0', borderBottom: '1px solid #E8ECF3' }}><div style={{ width: 32, height: 32, borderRadius: 6, background: '#1B3A5C', color: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: 10 }}>{s.initials}</div><div><div style={{ fontSize: 13, fontWeight: 700, color: '#122240' }}>{s.name}</div><div style={{ fontSize: 11, color: '#64748B' }}>{s.role}</div></div></div> : null; })}
                        </div>
                        {activeSelectedActivity.actions?.length > 0 && (
                            <div style={{ marginBottom: 20 }}>
                                <div style={{ ...S.label, display: 'flex', alignItems: 'center', gap: 6 }}>Acciones Estrategicas — Checklist <span style={{ fontSize: 9, background: '#1E4D7B', color: 'white', padding: '1px 6px', borderRadius: 3 }}>Click para completar</span></div>
                                {activeSelectedActivity.actions.map((action, idx) => {
                                    const isChecked = !!(activeSelectedActivity.checklist && activeSelectedActivity.checklist[String(idx)]);
                                    return <div key={idx} onClick={async (ev) => {
                                        ev.stopPropagation();
                                        const updatedChecklist = { ...(activeSelectedActivity.checklist || {}) };
                                        updatedChecklist[String(idx)] = !isChecked;

                                        const totalAcciones = activeSelectedActivity.actions.length;
                                        const evidenceCount = existingEvidence.length;
                                        
                                        await updateProgressAndStatus(activeSelectedActivity.id, updatedChecklist, evidenceCount, totalAcciones);
                                    }} style={{ display: 'flex', gap: 10, padding: '10px 8px', fontSize: 13, borderBottom: '1px solid #E8ECF3', color: isChecked ? '#15803D' : '#334155', cursor: 'pointer', background: isChecked ? '#F0FDF4' : 'transparent', borderRadius: 4, transition: 'all 0.15s', alignItems: 'center' }}>
                                        <div style={{ width: 22, height: 22, borderRadius: 4, border: `2px solid ${isChecked ? '#15803D' : '#CBD5E1'}`, background: isChecked ? '#15803D' : 'transparent', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, transition: 'all 0.15s' }}>{isChecked && <Icon name="check" size={14} color="white" />}</div>
                                        <span style={{ fontFamily: "'JetBrains Mono'", fontWeight: 700, color: '#1E4D7B', fontSize: 12, minWidth: 24, flexShrink: 0 }}>{String(idx + 1).padStart(2, '0')}</span>
                                        <span style={{ textDecoration: isChecked ? 'line-through' : 'none', opacity: isChecked ? 0.7 : 1 }}>{action}</span>
                                    </div>;
                                })}
                            </div>
                        )}
                        {/* Evidence Upload Section */}
                        {canCreate && (
                            <div style={{ marginTop: 20, paddingTop: 16, borderTop: '2px solid #F1F5F9' }}>
                                <div style={{ ...S.label, display: 'flex', alignItems: 'center', gap: 6 }}>
                                    <Icon name="upload" size={14} color="#1E4D7B" />
                                    Subir Evidencia de Avance <span style={{ fontSize: 9, background: '#1E4D7B', color: 'white', padding: '1px 5px', borderRadius: 3, marginLeft: 4 }}>OPCIONAL</span>
                                </div>
                                <FileAttachment
                                    files={evidenceFiles}
                                    onChange={setEvidenceFiles}
                                    label=""
                                    compact
                                    multiple={false}
                                />
                                <button
                                    onClick={() => handleUploadEvidence(activeSelectedActivity)}
                                    disabled={evidenceLoading || evidenceFiles.length === 0}
                                    style={{ ...S.btn(evidenceFiles.length > 0 ? '#15803D' : '#94A3B8', '#FFFFFF'), marginTop: 10, width: '100%', justifyContent: 'center', opacity: evidenceLoading ? 0.7 : 1 }}
                                >
                                    {evidenceLoading ? <span className="spinner" /> : <><Icon name="upload" size={14} /> Subir {evidenceFiles.length} Evidencia(s)</>}
                                </button>
                                {existingEvidence.length > 0 && (
                                    <div style={{ marginTop: 12 }}>
                                        <div style={{ fontSize: 11, fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: 0.6, marginBottom: 6 }}>Evidencias Registradas ({existingEvidence.length})</div>
                                        {existingEvidence.map((ev, i) => (
                                            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 10px', background: '#F0FDF4', border: '1px solid #BBF7D0', borderRadius: 6, marginBottom: 4, fontSize: 12, color: '#15803D' }}>
                                                <Icon name="check" size={14} color="#15803D" />
                                                <span style={{ flex: 1 }}>{ev.name || ev.nombre_archivo || ev.filename || `Evidencia ${i + 1}`}</span>
                                                <span style={{ fontSize: 10, color: '#94A3B8' }}>{ev.createdAt ? new Date(ev.createdAt).toLocaleDateString() : ''}</span>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                </div>
            )}




            {/* FOOTER */}
            <footer style={{ borderTop: '3px solid #CA8A04', background: '#0C1929', padding: '16px 28px', textAlign: 'center' }}>
                <div style={{ fontSize: 11, color: '#94A3B8', letterSpacing: 0.5 }}>Planificador AGEBATP · UGEL San Aurelio · {monthNames[currentMonth]} {currentYear}</div>
                <div style={{ fontSize: 10, color: '#94A3B8', marginTop: 4 }}>Todas las personas, instituciones y resultados son ficticios.</div>
            </footer>

            {perfil && <Suspense fallback={null}><Asistente key={perfil.id} perfil={perfil} /></Suspense>}
        </div>
    );
}
