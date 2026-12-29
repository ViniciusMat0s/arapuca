import { ChevronRight, House } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

const labels: Record<string, string> = {
  dashboard: 'Dashboard', environments: 'Environments', targets: 'Targets', campaigns: 'Campaigns',
  workers: 'Workers', analysis: 'Analysis', findings: 'Findings', reports: 'Reports',
};

export function Breadcrumbs() {
  const { pathname } = useLocation();
  const current = pathname.split('/').filter(Boolean)[0] ?? 'dashboard';
  return (
    <nav className="breadcrumbs" aria-label="Trilha de navegação">
      <Link to="/dashboard" aria-label="Início"><House size={15} aria-hidden="true" /></Link>
      <ChevronRight size={14} aria-hidden="true" />
      <span aria-current="page">{labels[current] ?? 'Página'}</span>
    </nav>
  );
}
