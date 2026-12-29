import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ActivityPoint } from '../types/domain';
import { EmptyState } from './EmptyState';

export function ActivityChart({ data }: { data: ActivityPoint[] }) {
  return (
    <section className="panel chart-panel" aria-labelledby="activity-chart-title">
      <div className="panel-heading">
        <div><h2 id="activity-chart-title">Atividade de findings</h2><p>Eventos registrados ao longo do período</p></div>
        <span className="panel-period">Últimos 30 dias</span>
      </div>
      {data.length === 0 ? (
        <EmptyState title="Sem atividade para exibir" description="O gráfico será preenchido quando a API disponibilizar dados." />
      ) : (
        <div className="chart" role="img" aria-label="Gráfico de atividade de findings">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 12, right: 12, left: -20, bottom: 0 }}>
              <CartesianGrid stroke="#253143" strokeDasharray="4 6" vertical={false} />
              <XAxis dataKey="label" stroke="#8190a3" tickLine={false} axisLine={false} />
              <YAxis allowDecimals={false} stroke="#8190a3" tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ background: '#101a2a', border: '1px solid #2a384a', borderRadius: 10 }} />
              <Line dataKey="findings" name="Findings" stroke="#65d5a2" strokeWidth={2.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
