import { useState } from 'react';
import { Link } from 'react-router';
import {
  Bot,
  Download,
  FolderPlus,
  Loader2,
  MessageSquareText,
  NotebookPen,
  Plus,
  SearchCheck,
  Trash2,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import MarkdownRenderer from '~/components/markdown-renderer';
import {
  exportResearchProject,
  useCreateResearchIssue,
  useCreateResearchNote,
  useCreateResearchProject,
  useRemoveResearchItem,
  useResearchAssistant,
  useUpdateResearchItem,
} from '~/features/research';
import type {
  LegalSearchResult,
  ResearchItem,
  ResearchProject,
  SavedResearchSearch,
} from '~/lib/types/research';
import { toastUtils } from '~/lib/utils/toast';

interface Props {
  authenticated: boolean;
  projects: ResearchProject[];
  activeProject: ResearchProject | null;
  activeProjectId: string | null;
  selected: LegalSearchResult[];
  onProjectChange: (id: string | null) => void;
  onLoadSearch: (search: SavedResearchSearch) => void;
}

export function ResearchSidebar({
  authenticated,
  projects,
  activeProject,
  activeProjectId,
  selected,
  onProjectChange,
  onLoadSearch,
}: Readonly<Props>) {
  const [tab, setTab] = useState<'assistant' | 'project'>('assistant');
  const [newProject, setNewProject] = useState('');
  const [question, setQuestion] = useState('');
  const [newIssue, setNewIssue] = useState('');
  const [newNote, setNewNote] = useState('');
  const createProject = useCreateResearchProject();
  const assistant = useResearchAssistant();
  const removeItem = useRemoveResearchItem();
  const updateItem = useUpdateResearchItem();
  const createIssue = useCreateResearchIssue();
  const createNote = useCreateResearchNote();

  const analyse = () => {
    if (!question.trim()) return;
    assistant.mutate({
      query: question.trim(),
      projectId: activeProjectId ?? undefined,
      sources: selected,
    });
  };

  const create = () => {
    if (!newProject.trim()) return;
    createProject.mutate(
      { title: newProject.trim() },
      {
        onSuccess: (project) => {
          setNewProject('');
          onProjectChange(project.id);
          toastUtils.success('Research project created');
        },
        onError: () =>
          toastUtils.error('Could not create the research project'),
      }
    );
  };

  const addIssue = () => {
    if (!activeProjectId || !newIssue.trim()) return;
    createIssue.mutate(
      { projectId: activeProjectId, title: newIssue.trim() },
      { onSuccess: () => setNewIssue('') }
    );
  };

  const addNote = () => {
    if (!activeProjectId || !newNote.trim()) return;
    createNote.mutate(
      { projectId: activeProjectId, body: newNote.trim() },
      { onSuccess: () => setNewNote('') }
    );
  };

  const exportProject = async () => {
    if (!activeProjectId) return;
    try {
      const exported = await exportResearchProject(activeProjectId);
      const blob = new Blob([exported.content], { type: 'text/markdown' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = exported.filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch {
      toastUtils.error('Could not export this project');
    }
  };

  if (!authenticated) {
    return (
      <aside className="rounded-2xl border border-brand-900/10 bg-brand-950 p-5 text-brand-50 lg:sticky lg:top-24">
        <Bot className="h-6 w-6 text-gold-400" />
        <h2 className="mt-3 text-lg font-semibold">
          Build a research workspace
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-brand-100/70">
          Sign in to save authorities, create matters, add notes and ask Sheria
          Lab AI to analyse the sources you select.
        </p>
        <Link to="/login?returnTo=/search">
          <Button className="mt-4 w-full bg-gold-400 text-brand-950 hover:bg-gold-300">
            Sign in to continue
          </Button>
        </Link>
      </aside>
    );
  }

  return (
    <aside className="overflow-hidden rounded-2xl border border-brand-900/10 bg-white lg:sticky lg:top-24">
      <div className="grid grid-cols-2 border-b border-brand-900/10 bg-brand-50 p-1">
        <button
          type="button"
          onClick={() => setTab('assistant')}
          className={`rounded-lg px-3 py-2 text-sm font-semibold ${tab === 'assistant' ? 'bg-white text-brand-950 shadow-sm' : 'text-brand-900/60'}`}
        >
          Sheria Lab
        </button>
        <button
          type="button"
          onClick={() => setTab('project')}
          className={`rounded-lg px-3 py-2 text-sm font-semibold ${tab === 'project' ? 'bg-white text-brand-950 shadow-sm' : 'text-brand-900/60'}`}
        >
          Research project
        </button>
      </div>

      {tab === 'assistant' ? (
        <div className="space-y-4 p-4">
          <div>
            <p className="flex items-center gap-2 text-sm font-semibold text-brand-950">
              <MessageSquareText className="h-4 w-4 text-gold-600" /> Analyse
              authorities
            </p>
            <p className="mt-1 text-xs leading-relaxed text-brand-900/60">
              Scope:{' '}
              {selected.length > 0
                ? `${selected.length} selected result${selected.length === 1 ? '' : 's'}`
                : activeProject
                  ? `${activeProject.items.length} saved project source${activeProject.items.length === 1 ? '' : 's'}`
                  : 'select results or choose a project'}
              .
            </p>
          </div>
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Compare the holdings, identify adverse authority, or prepare an issue matrix…"
            rows={5}
            className="w-full resize-y rounded-xl border border-brand-900/15 p-3 text-sm outline-none focus:border-gold-500 focus:ring-2 focus:ring-gold-400/20"
          />
          <Button
            type="button"
            onClick={analyse}
            disabled={
              assistant.isPending ||
              !question.trim() ||
              (selected.length === 0 && !activeProject?.items.length)
            }
            className="w-full bg-brand-800 text-white hover:bg-brand-900"
          >
            {assistant.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Bot className="mr-2 h-4 w-4" />
            )}
            Analyse selected law
          </Button>
          {assistant.isError && (
            <p className="rounded-lg bg-red-50 p-3 text-xs text-red-700">
              Sheria Lab could not complete this analysis. Your search results
              remain available.
            </p>
          )}
          {assistant.data && (
            <div className="max-h-[55vh] overflow-y-auto rounded-xl border border-brand-900/10 bg-brand-50 p-4">
              <p className="mb-3 text-[11px] font-bold uppercase tracking-wider text-brand-900/50">
                Grounded in {assistant.data.selected_source_count} selected
                source{assistant.data.selected_source_count === 1 ? '' : 's'}
              </p>
              <MarkdownRenderer
                content={assistant.data.response}
                className="text-sm"
              />
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-4 p-4">
          <div className="flex gap-2">
            <input
              value={newProject}
              onChange={(event) => setNewProject(event.target.value)}
              onKeyDown={(event) => event.key === 'Enter' && create()}
              placeholder="New matter or topic"
              className="min-w-0 flex-1 rounded-lg border border-brand-900/15 px-3 text-sm"
            />
            <Button
              size="icon"
              onClick={create}
              disabled={createProject.isPending}
              aria-label="Create research project"
            >
              <FolderPlus className="h-4 w-4" />
            </Button>
          </div>

          <label className="block text-xs font-semibold text-brand-900/70">
            Active project
            <select
              value={activeProjectId ?? ''}
              onChange={(event) => onProjectChange(event.target.value || null)}
              className="mt-1.5 h-10 w-full rounded-lg border border-brand-900/15 bg-white px-3 text-sm"
            >
              <option value="">Choose a project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.title}
                </option>
              ))}
            </select>
          </label>

          {activeProject && (
            <>
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-brand-950">
                    {activeProject.title}
                  </p>
                  <p className="text-xs text-brand-900/55">
                    {activeProject.items.length} saved authorities
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void exportProject()}
                >
                  <Download className="mr-1 h-3.5 w-3.5" /> Export
                </Button>
              </div>
              <div className="max-h-[55vh] space-y-2 overflow-y-auto">
                <div className="rounded-xl bg-brand-50 p-3">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-brand-950">
                    <SearchCheck className="h-3.5 w-3.5" /> Saved searches
                  </p>
                  <div className="mt-2 space-y-1">
                    {activeProject.saved_searches.map((saved) => (
                      <button
                        key={saved.id}
                        type="button"
                        onClick={() => onLoadSearch(saved)}
                        className="block w-full rounded-md bg-white px-2 py-1.5 text-left text-xs text-brand-900 hover:text-brand-950"
                      >
                        {saved.name}
                      </button>
                    ))}
                    {activeProject.saved_searches.length === 0 && (
                      <p className="text-[11px] text-brand-900/50">
                        No saved searches yet.
                      </p>
                    )}
                  </div>
                </div>

                <div className="rounded-xl border border-brand-900/10 p-3">
                  <p className="text-xs font-semibold text-brand-950">Issues</p>
                  <div className="mt-2 flex gap-1.5">
                    <input
                      value={newIssue}
                      onChange={(event) => setNewIssue(event.target.value)}
                      onKeyDown={(event) => event.key === 'Enter' && addIssue()}
                      placeholder="Add a research issue"
                      className="min-w-0 flex-1 rounded-md border border-brand-900/10 px-2 text-xs"
                    />
                    <Button
                      size="icon"
                      variant="outline"
                      onClick={addIssue}
                      disabled={createIssue.isPending}
                      aria-label="Add issue"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  {activeProject.issues.length > 0 && (
                    <ul className="mt-2 space-y-1 text-[11px] text-brand-900/65">
                      {activeProject.issues.map((issue) => (
                        <li key={issue.id}>• {issue.title}</li>
                      ))}
                    </ul>
                  )}
                </div>

                {activeProject.items.map((item) => (
                  <ProjectItem
                    key={item.id}
                    item={item}
                    issues={activeProject.issues}
                    onRemove={() =>
                      removeItem.mutate({
                        itemId: item.id,
                        projectId: activeProject.id,
                      })
                    }
                    onUpdate={(payload) =>
                      updateItem.mutate({
                        itemId: item.id,
                        projectId: activeProject.id,
                        ...payload,
                      })
                    }
                  />
                ))}
                {activeProject.items.length === 0 && (
                  <p className="rounded-lg bg-brand-50 p-3 text-xs text-brand-900/60">
                    Save an authority from the results to start this project.
                  </p>
                )}

                <div className="rounded-xl border border-brand-900/10 p-3">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-brand-950">
                    <NotebookPen className="h-3.5 w-3.5" /> Project notes
                  </p>
                  <textarea
                    value={newNote}
                    onChange={(event) => setNewNote(event.target.value)}
                    placeholder="Record a conclusion, question or follow-up…"
                    rows={2}
                    className="mt-2 w-full resize-y rounded-md border border-brand-900/10 p-2 text-xs"
                  />
                  <Button
                    size="sm"
                    variant="outline"
                    className="mt-1 w-full"
                    onClick={addNote}
                    disabled={createNote.isPending || !newNote.trim()}
                  >
                    Add note
                  </Button>
                  {activeProject.notes.map((note) => (
                    <p
                      key={note.id}
                      className="mt-2 rounded-md bg-brand-50 p-2 text-xs text-brand-900/70"
                    >
                      {note.body}
                    </p>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </aside>
  );
}

function ProjectItem({
  item,
  issues,
  onRemove,
  onUpdate,
}: Readonly<{
  item: ResearchItem;
  issues: ResearchProject['issues'];
  onRemove: () => void;
  onUpdate: (payload: {
    stance?: ResearchItem['stance'];
    note?: string;
    issue?: string | null;
  }) => void;
}>) {
  const [note, setNote] = useState(item.note);
  return (
    <div className="rounded-xl border border-brand-900/10 p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="line-clamp-2 text-xs font-semibold text-brand-950">
            {item.citation || item.title}
          </p>
          <p className="mt-1 text-[10px] uppercase tracking-wider text-brand-900/45">
            {item.source_type}
          </p>
        </div>
        <button
          type="button"
          onClick={onRemove}
          aria-label="Remove authority"
          className="text-brand-900/40 hover:text-red-700"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
      <select
        value={item.stance}
        onChange={(event) =>
          onUpdate({ stance: event.target.value as ResearchItem['stance'] })
        }
        className="mt-2 h-8 w-full rounded-md border border-brand-900/10 bg-brand-50 px-2 text-xs"
      >
        <option value="neutral">Neutral</option>
        <option value="supporting">Supporting</option>
        <option value="adverse">Adverse</option>
      </select>
      <select
        value={item.issue ?? ''}
        onChange={(event) => onUpdate({ issue: event.target.value || null })}
        className="mt-2 h-8 w-full rounded-md border border-brand-900/10 bg-brand-50 px-2 text-xs"
        aria-label="Assign authority to issue"
      >
        <option value="">Unassigned issue</option>
        {issues.map((issue) => (
          <option key={issue.id} value={issue.id}>
            {issue.title}
          </option>
        ))}
      </select>
      <textarea
        value={note}
        onChange={(event) => setNote(event.target.value)}
        onBlur={() => note !== item.note && onUpdate({ note })}
        placeholder="Why is this authority relevant?"
        rows={2}
        className="mt-2 w-full resize-y rounded-md border border-brand-900/10 p-2 text-xs"
      />
    </div>
  );
}
