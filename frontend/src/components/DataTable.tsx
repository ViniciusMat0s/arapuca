import { ChevronLeft, ChevronRight } from 'lucide-react';
import { EmptyState } from './EmptyState';

export function DataTable({ columns, resource }: { columns: readonly string[]; resource: string }) {
  return (
    <div className="table-card">
      <div className="table-scroll">
        <table>
          <caption className="sr-only">Lista de {resource.toLocaleLowerCase('pt-BR')}</caption>
          <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
          <tbody><tr><td colSpan={columns.length}><EmptyState title={`Nenhum ${resource.toLocaleLowerCase('pt-BR')} cadastrado`} description="A API deste recurso ainda não está disponível. Nenhum dado de exemplo foi carregado." /></td></tr></tbody>
        </table>
      </div>
      <div className="table-footer">
        <span>Sem registros para paginar</span>
        <div className="pagination-controls" aria-label="Paginação">
          <button className="icon-button" aria-label="Página anterior" disabled type="button"><ChevronLeft size={17} /></button>
          <span className="page-indicator">—</span>
          <button className="icon-button" aria-label="Próxima página" disabled type="button"><ChevronRight size={17} /></button>
        </div>
      </div>
    </div>
  );
}
