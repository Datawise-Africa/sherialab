import { env } from '~/lib/env';

export const loader = () => {
  const origin = env.VITE_SITE_URL;

  const body = `# Sheria Lab — Full Site Content

> AI-powered legal research platform for exploring Kenyan case law and legal questions. Built by Datawise Africa.

Website: ${origin}
Email: info@datawiseafrica.com
Address: Highway Heights, Marcus Garvey Rd, Kilimani, Nairobi, Kenya
LinkedIn: https://www.linkedin.com/company/datawise-africa

---

## About Sheria Lab

Sheria Lab is a Kenyan legal intelligence platform for finding and analysing Kenyan case law, the Constitution and versioned legislation. It combines indexed legal search, reproducible research workspaces and a conversational assistant grounded in source records.

### How It Works

1. **Ask** — Type your question in plain English
2. **Search** — Search the available case law dataset
3. **Analyze** — Get relevant results with citations
4. **Apply** — Use insights in your legal work

---

## Features

### Case Law Search (${origin}/search)

Search case law, constitutional Articles and legislation through one source-aware interface. Researchers can resolve exact citations and statutory locators, apply source-specific filters, read full records, save authorities to a project and ask Sheria Lab to analyse the selected evidence set.

### AI Legal Assistant (${origin}/chatbot)

A conversational chatbot that gives instant AI-powered answers to Kenyan legal questions, available 24/7. Answers are grounded in Kenyan case law with citations to the underlying rulings. Signed-in users can keep a history of their conversations.

### Accounts

Registration is free (${origin}/register). An account lets users save chat history and pick up research where they left off.

---

## Organization

Sheria Lab is built by **Datawise Africa** (https://datawiseafrica.com), a research and development company committed to solving Africa's pressing challenges through data and AI innovation. Based in Nairobi, Kenya, Datawise Africa builds trusted data systems, conducts applied research, and develops critical infrastructure while fostering local research leadership across the continent.

Related Datawise Africa products:

- **Datalab** — https://datalabafrica.com — Open dataset discovery and collaboration platform for African datasets
- **Sheria Corpus** — Legal corpus of Kenyan court rulings, statutes, and regulatory texts that powers Sheria Lab

---

## Contact

For inquiries, partnerships, and general questions:

- **Email**: info@datawiseafrica.com
- **Address**: Highway Heights, Marcus Garvey Rd, Kilimani, Nairobi, Kenya
- **LinkedIn**: https://www.linkedin.com/company/datawise-africa
`;

  return new Response(body, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
    },
  });
};
