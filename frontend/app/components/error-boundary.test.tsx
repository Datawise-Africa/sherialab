import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { ErrorBoundary } from '~/components/error-boundary';

const ThrowError = () => {
  throw new Error('Test error');
};

const renderWithRouter = (element: React.ReactNode) => {
  const router = createMemoryRouter(
    [
      {
        path: '/',
        element,
        ErrorBoundary,
      },
    ],
    { initialEntries: ['/'] }
  );
  return render(<RouterProvider router={router} />);
};

describe('ErrorBoundary', () => {
  let consoleSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    consoleSpy.mockRestore();
  });

  it('renders children when there is no error', () => {
    renderWithRouter(<div>Test content</div>);
    expect(screen.getByText('Test content')).toBeInTheDocument();
  });

  it('renders error UI when a route throws', () => {
    renderWithRouter(<ThrowError />);
    expect(screen.getByText('Something went wrong')).toBeInTheDocument();
    expect(screen.getByText('Reload page')).toBeInTheDocument();
  });
});
