import { useCallback, useEffect, useState } from 'react';
import { Plataforma, plataformaActiva } from '../../api/plataforma';

const CADA_MS = 60_000;
const VACIO = { sin_leer: 0, avisos: { elementos: [] } };

/** Permisos y avisos de la persona conectada. `perfil` queda vacío si no pertenece al equipo o la API no responde. */
export function usePlataforma(uid) {
    const [perfil, setPerfil] = useState(null);
    const [bandeja, setBandeja] = useState(VACIO);

    useEffect(() => {
        setPerfil(null);
        setBandeja(VACIO);
        if (!uid || !plataformaActiva) return undefined;
        let vigente = true;
        Plataforma.perfil()
            .then((datos) => vigente && setPerfil(datos))
            .catch((error) => {
                if (error.codigo !== 403) console.warn('La plataforma no respondió:', error.message);
            });
        return () => { vigente = false; };
    }, [uid]);

    const actualizarAvisos = useCallback(async () => {
        try {
            setBandeja(await Plataforma.avisos());
        } catch (error) {
            console.warn('No se pudieron leer los avisos:', error.message);
        }
    }, []);

    useEffect(() => {
        if (!perfil) return undefined;
        actualizarAvisos();
        const reloj = setInterval(() => !document.hidden && actualizarAvisos(), CADA_MS);
        return () => clearInterval(reloj);
    }, [perfil, actualizarAvisos]);

    const puede = useCallback((permiso) => Boolean(perfil?.permisos.includes(permiso)), [perfil]);
    return { perfil, puede, bandeja, actualizarAvisos };
}

export const PERMISO = {
    PERSONAL: 'dar de alta y de baja al personal',
    INFORMES: 'preparar informes de monitoreo',
    ASIGNAR_RECLAMOS: 'asignar reclamos',
};
