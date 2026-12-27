import { ArrowLeft, CircleHelp } from 'lucide-react';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return <main className="not-found"><CircleHelp size={30} aria-hidden="true" /><span className="eyebrow">404 / PÁGINA NÃO ENCONTRADA</span><h1>Este caminho não existe.</h1><p>Confira o endereço ou volte ao início da plataforma.</p><Link className="button button-quiet" to="/dashboard"><ArrowLeft size={16} aria-hidden="true" /> Ir ao dashboard</Link></main>;
}
