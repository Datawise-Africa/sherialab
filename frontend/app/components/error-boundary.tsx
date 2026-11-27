import { isRouteErrorResponse, useRouteError } from 'react-router';
import { Button } from '~/components/ui/button';

export function ErrorBoundary() {
  const error = useRouteError();

  let title = 'Something went wrong';
  let message = 'An unexpected error occurred. Please try again.';

  if (isRouteErrorResponse(error)) {
    title =
      error.status === 404 ? '404 — Page not found' : `${error.status} Error`;
    message =
      error.status === 404
        ? 'The page you are looking for does not exist.'
        : error.statusText || message;
  } else if (error instanceof Error) {
    message = import.meta.env.DEV ? error.message : message;
  }

  return (
    <div className="flex min-h-[50vh] flex-col items-center justify-center gap-4 p-8 text-center">
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      <p className="max-w-md text-muted-foreground">{message}</p>
      <Button onClick={() => window.location.reload()} variant="outline">
        Reload page
      </Button>
    </div>
  );
}
