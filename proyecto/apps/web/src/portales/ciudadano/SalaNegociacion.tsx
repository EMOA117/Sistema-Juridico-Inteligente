// P4 · Sala de negociación (ruta ODR). Todo lo de esta pantalla es confidencial.
import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AvisoConfidencial, Cargando, Estado, Folio, MensajeError, t, tonoDe } from '@/compartido/componentes';
import { EncabezadoCiudadano } from '@/compartido/componentes/Layouts';
import { contieneLenguajeViolento, MENSAJE_LENGUAJE_VIOLENTO } from '@/compartido/moderacion';
import { odr } from '@/compartido/servicios';
import { intentar, useDatos } from '@/compartido/servicios/useDatos';
import type { EstadoPropuesta } from '@/compartido/tipos';
import { PanelSugerencia, PanelMediador } from './sala/Paneles';

const textos: Record<EstadoPropuesta, string> = { PENDIENTE: '◷ Pendiente', ACEPTADA: '✓ Aceptada', RECHAZADA: '✕ Rechazada' };
const ABIERTA = ['EN_NEGOCIACION', 'CON_MEDIADOR'];
const CHAT_ABIERTO = ['EN_NEGOCIACION', 'CON_MEDIADOR', 'PENDIENTE_FORMALIZACION'];

export default function SalaNegociacion() {
  const { id = '' } = useParams();
  const navegar = useNavigate();
  const { datos: m, error: errorCarga, recargar } = useDatos(() => odr.detalle(id), [id]);
  const [tipo, setTipo] = useState<'mensaje' | 'propuesta'>('mensaje');
  const [texto, setTexto] = useState('');
  const [copiado, setCopiado] = useState(false);
  const [error, setError] = useState('');

  async function responder(pid: string, estado: 'ACEPTADA' | 'RECHAZADA') {
    if (!confirm(`¿Confirmas ${estado === 'ACEPTADA' ? 'aceptar' : 'rechazar'} esta propuesta?`)) return;
    if (await intentar(() => odr.responder(pid, estado), setError)) recargar();
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!texto.trim()) return;
    if (contieneLenguajeViolento(texto)) {
      setError(MENSAJE_LENGUAJE_VIOLENTO);
      return;
    }
    const ok = await intentar(() => (tipo === 'mensaje' ? odr.mensaje(id, texto) : odr.propuesta(id, texto)), setError);
    if (ok) { setTexto(''); recargar(); }
  }

  async function terminar() {
    if (!confirm('¿Terminar la mediación sin acuerdo? Después podrás decidir si continúas por la vía judicial.')) return;
    if (await intentar(() => odr.terminar(id, 'SIN_ACUERDO'), setError)) navegar('/ciudadano');
  }

  if (!m) return <div className="pagina"><EncabezadoCiudadano titulo="Sala de negociación" volverA="/ciudadano" />
    <div className="contenedor">{errorCarga ? <MensajeError>{errorCarga}</MensajeError> : <Cargando />}</div></div>;

  const abierta = ABIERTA.includes(m.estado);
  const chatAbierto = CHAT_ABIERTO.includes(m.estado);
  const envioActual = abierta ? tipo : 'mensaje';
  const lenguajeInapropiado = contieneLenguajeViolento(texto);
  const convenioFirmado = ['ACUERDO_TOTAL', 'ACUERDO_PARCIAL'].includes(m.resultado ?? '');
  const otra = m.partes.map((p) => p.nombre).join(' · ');

  return (
    <div className="pagina">
      <EncabezadoCiudadano titulo="Sala de negociación" etiqueta="RUTA ODR" volverA="/ciudadano" />
      <div className="contenedor">
        <div className="tarjeta" style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', padding: '16px 24px' }}>
          <span style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
            <Folio ruta="odr">{m.folio}</Folio>
            <Estado tono={tonoDe(m.resultado ?? m.estado)}>{t(m.resultado ?? m.estado)}</Estado>
            <span className="texto-2">{t(m.materia)} · {otra}</span>
          </span>
          {m.invitacion && m.estado === 'INVITACION_ENVIADA' && (
            <span>Invitación vigente hasta <strong>{new Date(m.invitacion.fecha_limite + 'T12:00').toLocaleDateString('es-MX')}</strong></span>
          )}
        </div>

        <AvisoConfidencial>
          <strong>Espacio confidencial y libre de violencia.</strong> Mensajes y propuestas se moderan para mantener un diálogo respetuoso y nunca se transfieren al expediente judicial si deciden ir a juicio.
        </AvisoConfidencial>
        <MensajeError>{error}</MensajeError>
        {m.estado === 'INVITACION_ENVIADA' && (
          <div className="aviso-confidencial">
            <div className="columna" style={{ gap: 8 }}>
              <span>Esperamos a que la otra parte acepte la invitación para abrir la conversación.</span>
              {m.enlace_invitacion_demo && (
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <span className="pequeno"><strong>Enlace de invitación (demo en nube):</strong> <code className="mono">{`${window.location.origin}${m.enlace_invitacion_demo}`}</code></span>
                  <button type="button" className="boton secundario" style={{ minHeight: 34, padding: '0 10px', fontSize: 13 }}
                    onClick={() => { navigator.clipboard?.writeText(`${window.location.origin}${m.enlace_invitacion_demo}`); setCopiado(true); setTimeout(() => setCopiado(false), 2500); }}>
                    {copiado ? '✓ Copiado' : 'Copiar enlace'}
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="fila">
          <section className="tarjeta" aria-labelledby="h-conv" style={{ flex: '2 1 520px', minWidth: 0 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <h2 id="h-conv" className="titulo-serif" style={{ fontSize: 24 }}>Conversación</h2>
              <span className="pequeno texto-2">Filtro de lenguaje pacífico activo</span>
            </div>
            <div className="columna" aria-live="polite">
              {m.mensajes.length === 0 && <p className="texto-2">Aún no hay mensajes.</p>}
              {m.mensajes.map((x) => (
                <div key={x.id} style={{ alignSelf: x.autor === 'yo' ? 'flex-end' : 'flex-start', maxWidth: '75%' }}>
                  <p style={{ padding: '10px 14px', borderRadius: 8, background: x.autor === 'yo' ? 'var(--jade-tinte)' : x.autor === 'mediador' ? 'var(--laton-tinte)' : 'var(--gris-suave)' }}>{x.texto}</p>
                  <span className="pequeno texto-2">{x.autor === 'yo' ? 'Tú' : x.nombre} · {new Date(x.fecha).toLocaleString('es-MX')}</span>
                </div>
              ))}
            </div>
            {chatAbierto && (
              <form onSubmit={enviar} className="columna">
                <div className="pestanas" role="tablist" aria-label="Tipo de envío">
                  <button type="button" role="tab" aria-selected={envioActual === 'mensaje'} onClick={() => setTipo('mensaje')}>Mensaje</button>
                  {abierta && !m.soy_mediador && <button type="button" role="tab" aria-selected={envioActual === 'propuesta'} onClick={() => setTipo('propuesta')}>Propuesta formal</button>}
                </div>
                {lenguajeInapropiado && <MensajeError>{MENSAJE_LENGUAJE_VIOLENTO}</MensajeError>}
                <div style={{ display: 'flex', gap: 8 }}>
                  <label htmlFor="msg" className="solo-lector">{envioActual === 'mensaje' ? 'Escribe tu mensaje' : 'Describe tu propuesta'}</label>
                  <input id="msg" value={texto} maxLength={2000} onChange={(e) => { setTexto(e.target.value); if (error) setError(''); }}
                    placeholder={envioActual === 'mensaje' ? 'Escribe tu mensaje con respeto…' : 'Ej. $10,000 al firmar y $5,000 a 60 días'}
                    style={{ flex: 1, minHeight: 48, padding: '0 14px', border: `1.5px solid ${lenguajeInapropiado ? 'var(--error, #b91c1c)' : 'var(--borde-campo)'}`, borderRadius: 4, minWidth: 0 }} />
                  <button type="submit" className="boton jade" disabled={!texto.trim() || lenguajeInapropiado}>Enviar</button>
                </div>
              </form>
            )}
          </section>

          <aside className="columna" style={{ flex: '1 1 340px', gap: 16 }}>
            <section className="tarjeta" aria-labelledby="h-mesa">
              <h2 id="h-mesa" className="titulo-seccion">Mesa de propuestas</h2>
              {m.propuestas.length === 0 && <p className="texto-2">Sin propuestas todavía.</p>}
              {[...m.propuestas].reverse().map((p) => (
                <div key={p.id} className="columna" style={{ gap: 6, paddingBottom: 12, borderBottom: '1px solid var(--linea)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                    <span><strong>{p.resumen}</strong><br /><span className="pequeno texto-2">#{p.numero} · {p.autor === 'yo' ? 'tuya' : 'de la otra parte'}</span></span>
                    <Estado tono={tonoDe(p.estado)}>{textos[p.estado]}</Estado>
                  </div>
                  {abierta && p.estado === 'PENDIENTE' && p.autor === 'otra_parte' && !m.soy_mediador && (
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      <button type="button" className="boton jade" onClick={() => responder(p.id, 'ACEPTADA')}>Aceptar</button>
                      <button type="button" className="boton secundario" onClick={() => { setTipo('propuesta'); setTexto(p.resumen); }}>Contraproponer</button>
                      <button type="button" className="boton peligro" onClick={() => responder(p.id, 'RECHAZADA')}>Rechazar</button>
                    </div>
                  )}
                </div>
              ))}
            </section>

            {abierta && !m.soy_mediador && <PanelSugerencia mediacionId={m.id} usar={(s) => { setTipo('propuesta'); setTexto(s); }} />}

            <section className="tarjeta">
              {m.estado === 'PENDIENTE_FORMALIZACION' && <Link className="boton jade" to={`/ciudadano/convenio/${m.id}`}>Revisar convenio</Link>}
              {convenioFirmado && (
                <>
                  <span className="titulo-seccion">Acuerdo formalizado</span>
                  <p className="pequeno texto-2">Este asunto concluyó mediante {t(m.resultado).toLowerCase()} firmado electrónicamente.</p>
                  <Link className="boton jade" to={`/ciudadano/convenio/${m.id}`}>Ver convenio firmado</Link>
                </>
              )}
              {(abierta || m.mediador) && !m.soy_mediador && <PanelMediador mediacion={m} alCambiar={recargar} alError={setError} />}
              {m.estado === 'CONCLUIDA' && !convenioFirmado && (
                <p className="pequeno texto-2">La mediación concluyó con resultado: <strong>{t(m.resultado)}</strong>.</p>
              )}
              {abierta && !m.soy_mediador && <button type="button" className="boton peligro" onClick={terminar}>Terminar sin acuerdo</button>}
            </section>
          </aside>
        </div>
      </div>
    </div>
  );
}
