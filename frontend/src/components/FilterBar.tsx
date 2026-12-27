import { Search, SlidersHorizontal } from 'lucide-react';

export function FilterBar({ label, value, onChange }: { label: string; value: string; onChange(value: string): void }) {
  return (
    <div className="filter-bar">
      <label className="search-field">
        <Search size={17} aria-hidden="true" />
        <span className="sr-only">Buscar {label.toLocaleLowerCase('pt-BR')}</span>
        <input onChange={(event) => onChange(event.target.value)} placeholder={`Buscar ${label.toLocaleLowerCase('pt-BR')}…`} type="search" value={value} />
      </label>
      <button className="button button-quiet filter-button" disabled type="button">
        <SlidersHorizontal size={16} aria-hidden="true" /> Filtros
      </button>
    </div>
  );
}
