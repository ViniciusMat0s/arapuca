import { Activity, Box, CircleAlert, FlaskConical, Plus, ShieldCheck } from 'lucide-react';
import { lazy, Suspense } from 'react';
import { DataTable } from '../components/DataTable';
import { MetricCard } from '../components/MetricCard';

const ActivityChart = lazy(async () => {
  const module = await import('../components/ActivityChart');
  return { default: module.ActivityChart };
});

export function DashboardPage() {
  return (
    <div className="page-stack">
      <div className="page-heading-row">
        <div><span className="eyebrow">VISÃO DO LABORATÓRIO</span><h1>Dashboard</h1><p>Acompanhe o estado do ambiente autorizado e suas atividades.</p></div>
        <button className="button button-primary" disabled title="A API de campanhas será conectada em uma etapa posterior" type="button"><Plus size={17} aria-hidden="true" /> Nova campaign</button>
      </div>
      <div className="notice notice-info"><ShieldCheck size={18} aria-hidden="true" /><p><strong>Escopo controlado.</strong> A API ainda não fornece métricas de laboratório; nenhum dado sintético de produção está sendo exibido.</p></div>
      <div className="metric-grid">
        <MetricCard icon={FlaskConical} label="Environments" note="Aguardando integração da API" value="—" />
        <MetricCard icon={Activity} label="Campaigns em execução" note="Aguardando integração da API" value="—" />
        <MetricCard icon={CircleAlert} label="Findings abertos" note="Aguardando integração da API" value="—" />
        <MetricCard icon={Box} label="Workers conectados" note="Aguardando integração da API" value="—" />
      </div>
      <Suspense fallback={<section className="panel chart-panel" aria-busy="true"><p className="loading-copy">Carregando visualização…</p></section>}>
        <ActivityChart data={[]} />
      </Suspense>
      <section className="panel">
        <div className="panel-heading"><div><h2>Campaigns recentes</h2><p>Atividade mais recente do laboratório</p></div><span className="subtle-tag">Sem dados</span></div>
        <DataTable columns={['Campaign', 'Environment', 'Status', 'Atualizada em']} resource="campaign" />
      </section>
    </div>
  );
}
