import { env } from '~/lib/env';

export const loader = () => {
  const origin = env.VITE_SITE_URL;

  const body = `# Sheria Lab

> AI-powered legal research platform for exploring Kenyan case law and legal questions. Built by Datawise Africa.

## About

Sheria Lab is a Kenyan legal intelligence platform for finding and analysing Kenyan case law, the Constitution and versioned legislation. Its legal-research workspace combines indexed search, source-aware filters, saved authority sets and a conversational assistant grounded in verifiable records.

## Key Pages

- [Home](${origin}/): Platform overview — ask a question, search case law, get cited answers
- [Legal Research](${origin}/search): Search Kenyan case law, the Constitution and legislation, save authorities and analyse selected sources
- [AI Legal Assistant](${origin}/chatbot): Instant AI-powered answers to Kenyan legal questions, available 24/7
- [Register](${origin}/register): Create a free account
- [Login](${origin}/login): Sign in to save chats and searches

## Organization

Sheria Lab is built by [Datawise Africa](https://datawiseafrica.com), a research and development company based in Nairobi, Kenya, building trusted data systems, AI solutions, and critical infrastructure for Africa.

## Contact

- Email: info@datawiseafrica.com
- Address: Highway Heights, Marcus Garvey Rd, Kilimani, Nairobi, Kenya
- LinkedIn: https://www.linkedin.com/company/datawise-africa

## Optional

- For the full detailed content of this site, see [llms-full.txt](${origin}/llms-full.txt)
`;

  return new Response(body, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
    },
  });
};
