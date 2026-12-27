import {
  Activity, BarChart3, Boxes, ChevronDown, CircleHelp, FileBarChart2, FlaskConical,
  LayoutDashboard, LogOut, Menu, Network, ShieldAlert, ShieldCheck, X,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Brand } from '../components/Brand';
import { Breadcrumbs } from '../components/Breadcrumbs';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';

const navigation = [
  { label: 'Visão geral', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Environments', to: '/environments', icon: FlaskConical },
  { label: 'Targets', to: '/targets', icon: Network },
  { label: 'Campaigns', to: '/campaigns', icon: Boxes },
  { label: 'Workers', to: '/workers', icon: Activity },
  { label: 'Analysis', to: '/analysis', icon: BarChart3 },
  { label: 'Findings', to: '/findings', icon: ShieldAlert },
  { label: 'Reports', to: '/reports', icon: FileBarChart2 },
];

export function AuthenticatedLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const sidebarRef = useRef<HTMLElement | null>(null);
  const menuButtonRef = useRef<HTMLButtonElement | null>(null);
  const { user, logout } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    if (menuOpen) sidebarRef.current?.querySelector<HTMLElement>('.nav-item')?.focus();
  }, [menuOpen]);

  function closeMenu() {
    setMenuOpen(false);
    menuButtonRef.current?.focus();
  }

  async function handleLogout() {
    try {
      await logout();
      navigate('/login', { replace: true });
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Não foi possível sair.', 'error');
    }
  }

  const initials = user?.display_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase() ?? 'OP';

  return (
    <div className="workspace">
      {menuOpen && <button className="mobile-scrim" aria-label="Fechar menu de navegação" onClick={closeMenu} type="button" />}
      <aside className={`sidebar${menuOpen ? ' sidebar-open' : ''}`} aria-label="Navegação principal" id="primary-sidebar" onKeyDown={(event) => { if (event.key === 'Escape') closeMenu(); }} ref={sidebarRef}>
        <div className="sidebar-brand"><Brand /></div>
        <div className="workspace-switcher"><span className="workspace-icon"><ShieldCheck size={16} aria-hidden="true" /></span><span><strong>AuthLab Workspace</strong><small>AMBIENTE CONTROLADO</small></span><ChevronDown size={15} aria-hidden="true" /></div>
        <nav className="side-nav" aria-label="Seções">
          <span className="nav-section-label">PLATAFORMA</span>
          {navigation.map(({ label, to, icon: Icon }) => (
            <NavLink className={({ isActive }) => `nav-item${isActive ? ' nav-item-active' : ''}`} key={to} onClick={closeMenu} to={to}>
              <Icon size={18} strokeWidth={1.8} aria-hidden="true" /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <a className="nav-item" href="https://github.com/ViniciusMat0s/arapuca" rel="noreferrer" target="_blank"><CircleHelp size={18} aria-hidden="true" /><span>Sobre o projeto</span></a>
          <div className="scope-card"><span className="scope-mark"><ShieldCheck size={15} aria-hidden="true" /></span><div><strong>Uso autorizado</strong><p>Operações limitadas a laboratórios próprios e escopos aprovados.</p></div></div>
          <button className="nav-item logout-link" onClick={() => void handleLogout()} type="button"><LogOut size={18} aria-hidden="true" /><span>Sair da conta</span></button>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <button aria-controls="primary-sidebar" aria-expanded={menuOpen} className="icon-button mobile-menu" aria-label={menuOpen ? 'Fechar menu' : 'Abrir menu'} onClick={() => setMenuOpen((open) => !open)} ref={menuButtonRef} type="button">
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <Breadcrumbs />
          <div className="topbar-right"><span className="system-state"><span className="status-dot status-dot-muted" /> Dados aguardando integração</span><div className="user-menu"><span className="avatar" aria-hidden="true">{initials}</span><span className="user-menu-copy"><strong>{user?.display_name}</strong><small>{user?.roles[0] ?? 'operador'}</small></span></div></div>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
