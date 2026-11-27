import { Navigation } from '~/components/layout';
import { useAuthStore } from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';

import Chatbot from './chatbot';

export function meta() {
  return generateSEOTags({
    title: 'AI Legal Assistant',
    description:
      'Get instant AI-powered answers to your Kenyan legal questions. Available 24/7.',
  });
}

/**
 * The chat sits outside the app shell because it needs the whole viewport
 * height. Signed in, the navigation rail is rendered inside the page instead,
 * so the rest of the product is one click away; signed out, the marketing
 * header does that job.
 */
export default function ChatbotPage() {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-white">
      {!isAuthenticated && <Navigation />}
      <div className="min-h-0 flex-1">
        <Chatbot />
      </div>
    </div>
  );
}
