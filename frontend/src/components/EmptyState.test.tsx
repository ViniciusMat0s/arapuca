import { render, screen } from '@testing-library/react';
import { axe } from 'jest-axe';
import { describe, expect, it } from 'vitest';
import { EmptyState } from './EmptyState';
import { App } from '../app/App';

describe('EmptyState', () => {
  it('explains that no API data is available without adding sample records', () => {
    render(<EmptyState title="Nenhum target cadastrado" />);
    expect(screen.getByRole('status')).toHaveTextContent('Nenhum target cadastrado');
    expect(screen.getByRole('status')).toHaveTextContent('Os dados aparecerão aqui');
  });

  it('has no basic axe accessibility violations', async () => {
    const { container } = render(<EmptyState />);
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });

  it('keeps the public sign-in landmarks and form controls accessible', async () => {
    window.history.replaceState({}, '', '/login');
    const { container } = render(<App />);
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });
});
