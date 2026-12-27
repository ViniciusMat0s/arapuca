import { ArrowUpRight, Fingerprint, LockKeyhole, Radar } from 'lucide-react';
import { Outlet } from 'react-router-dom';
import { Brand } from '../components/Brand';

export function PublicLayout() {
  return (
    <main className="login-page">
      <section className="login-story" aria-labelledby="login-story-title">
        <Brand />
        <div className="login-story-content">
          <span className="eyebrow"><span className="status-dot" /> LABORATÓRIO DEFENSIVO</span>
          <h1 id="login-story-title">Evidência clara.<br /><span>Pesquisa controlada.</span></h1>
          <p>Uma plataforma para observar controles de autenticação em ambientes próprios, sintéticos ou formalmente autorizados.</p>
          <div className="login-capabilities" aria-label="Princípios da plataforma">
            <div><Fingerprint size={18} aria-hidden="true" /><span>Identidade protegida</span></div>
            <div><LockKeyhole size={18} aria-hidden="true" /><span>Autorização no servidor</span></div>
            <div><Radar size={18} aria-hidden="true" /><span>Escopo de laboratório</span></div>
          </div>
        </div>
        <div className="login-story-footer"><span>AUTHLAB / ACCESS GATE</span><span>v0.1 · <a href="https://github.com/ViniciusMat0s/arapuca" rel="noreferrer" target="_blank">Projeto <ArrowUpRight size={12} aria-hidden="true" /></a></span></div>
      </section>
      <section className="login-panel"><Outlet /></section>
    </main>
  );
}
