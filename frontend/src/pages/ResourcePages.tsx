import { useState } from 'react';
import { Database, FileSearch, FlaskConical, Network, PlaySquare, Server, ShieldAlert } from 'lucide-react';
import { DataTable } from '../components/DataTable';
import { FilterBar } from '../components/FilterBar';
import type { PageDefinition } from '../types/domain';

type ResourceKey = 'environments' | 'targets' | 'campaigns' | 'workers' | 'analysis' | 'findings' | 'reports';

const definitions: Record<ResourceKey, PageDefinition> = {
  environments: { eyebrow: 'ESCOPO AUTORIZADO', title: 'Environments', description: 'Gerencie ambientes de laboratório previamente cadastrados e autorizados.', columns: ['Nome', 'Status', 'Targets', 'Última atualização'] },
  targets: { eyebrow: 'INVENTÁRIO DO LAB', title: 'Targets', description: 'Consulte os identificadores internos de alvos permitidos no escopo.', columns: ['Identificador', 'Environment', 'Tipo', 'Status'] },
  campaigns: { eyebrow: 'EXECUÇÃO CONTROLADA', title: 'Campaigns', description: 'Acompanhe cenários defensivos sintéticos autorizados pelo backend.', columns: ['Campaign', 'Environment', 'Status', 'Criada em'] },
  workers: { eyebrow: 'EXECUÇÃO DISTRIBUÍDA', title: 'Workers', description: 'Observe a disponibilidade e o estado reportado pelos workers do laboratório.', columns: ['Worker', 'Estado', 'Fila', 'Último heartbeat'] },
  analysis: { eyebrow: 'CORRELAÇÃO DE EVIDÊNCIAS', title: 'Analysis', description: 'Revise resultados e limitações das análises disponíveis.', columns: ['Execução', 'Eventos', 'Classificação', 'Atualizada em'] },
  findings: { eyebrow: 'RESULTADOS DEFENSIVOS', title: 'Findings', description: 'Consulte observações produzidas por cenários autorizados.', columns: ['Finding', 'Severidade', 'Estado', 'Detectado em'] },
  reports: { eyebrow: 'EVIDÊNCIA E RELATÓRIOS', title: 'Reports', description: 'Acesse relatórios disponíveis para sua identidade e permissões.', columns: ['Relatório', 'Campaign', 'Criado em', 'Formato'] },
};

const icons: Record<ResourceKey, typeof FlaskConical> = { environments: FlaskConical, targets: Network, campaigns: PlaySquare, workers: Server, analysis: FileSearch, findings: ShieldAlert, reports: Database };
const resourceLabels: Record<ResourceKey, string> = { environments: 'ambiente', targets: 'target', campaigns: 'campanha', workers: 'worker', analysis: 'análise', findings: 'finding', reports: 'relatório' };

export function ResourcePage({ resource }: { resource: ResourceKey }) {
  const definition = definitions[resource];
  const Icon = icons[resource];
  const [query, setQuery] = useState('');
  return (
    <div className="page-stack">
      <div className="page-heading-row"><div><span className="eyebrow">{definition.eyebrow}</span><h1>{definition.title}</h1><p>{definition.description}</p></div><span className="page-icon"><Icon size={21} aria-hidden="true" /></span></div>
      <section className="panel resource-panel">
        <div className="resource-toolbar"><div><h2>Todos os registros</h2><p>Resultados sujeitos à autorização validada pela API.</p></div><FilterBar label={definition.title} onChange={setQuery} value={query} /></div>
        <div className="resource-table"><DataTable columns={definition.columns} resource={resourceLabels[resource]} /></div>
        <span className="sr-only" aria-live="polite">{query ? `Nenhum resultado para ${query}` : ''}</span>
      </section>
    </div>
  );
}
