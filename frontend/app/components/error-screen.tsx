/**
 * The screen behind a 404 or a crash — inside the product, not beside it.
 *
 * The old version was a bare heading on an empty page: no nav, no footer, no
 * link anywhere, so every broken link ended the session. This one renders the
 * normal chrome and offers the handful of destinations that actually recover
 * the visit.
 *
 * It cannot use the route layouts (an error boundary renders outside the route
 * tree that failed), so the header and footer are rebuilt here in miniature —
 * deliberately, and only here.
 */

import { href, Link } from 'react-router';
import { BookOpen, Home, Landmark, MessageCircle, Scale } from 'lucide-react';

import { Footer } from '~/components/layout';
import { useFeatures } from '~/lib/features';

function buildRecoveryLinks(marketplace: boolean) {
  return [
    { to: href('/'), label: 'Home', icon: Home },
    { to: href('/chatbot'), label: 'Ask Sheria Lab', icon: MessageCircle },
    { to: href('/search'), label: 'Legal research', icon: BookOpen },
    { to: href('/constitution'), label: 'Constitution', icon: Landmark },
    ...(marketplace
      ? [{ to: href('/find-legal-help'), label: 'Find a lawyer', icon: Scale }]
      : []),
  ];
}

export function ErrorScreen({
  title,
  details,
  stack,
}: Readonly<{ title: string; details: string; stack?: string }>) {
  const { marketplace } = useFeatures();
  const recoveryLinks = buildRecoveryLinks(marketplace);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-brand-200/10 bg-brand-950">
        <div className="mx-auto flex h-16 max-w-7xl items-center px-4 sm:px-6 lg:px-8">
          <Link to={href('/')} className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-brand-200/15 bg-brand-400/10">
              <Scale className="h-4 w-4 text-brand-100" />
            </span>
            <span className="text-lg font-light tracking-tight text-brand-50">
              Sheria <span className="font-bold text-gold-300">Lab</span>
            </span>
          </Link>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <div className="w-full max-w-xl text-center">
          <h1 className="text-3xl font-semibold text-brand-950">{title}</h1>
          <p className="mt-3 text-brand-900/70">{details}</p>

          <div className="mt-8 flex flex-wrap justify-center gap-2">
            {recoveryLinks.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className="flex items-center gap-2 rounded-lg border border-brand-900/10 bg-white px-3 py-2 text-sm font-medium text-brand-900 transition-colors hover:border-brand-900/20 hover:text-brand-950"
              >
                <item.icon className="h-4 w-4" />
                {item.label}
              </Link>
            ))}
          </div>

          {stack && (
            <pre className="mt-8 max-h-80 w-full overflow-auto rounded-lg bg-brand-950 p-4 text-left text-xs text-brand-100">
              <code>{stack}</code>
            </pre>
          )}
        </div>
      </main>

      <Footer />
    </div>
  );
}
