/**
 * Chat history.
 *
 * It used to be five stacked bordered blocks — a "Back to Homepage" button, a
 * New Chat block, a search block, a list of `Card`s each carrying *two*
 * timestamps, and a second account menu whose Profile / Settings / Subscription
 * items had no handlers at all. It took a third of the screen and still did not
 * read as history.
 *
 * Now: actions on top, then the threads grouped by recency. The group label
 * carries the date, so the rows do not have to, and a row is a row rather than
 * a card. Home and the account live in the app rail one level up, so neither is
 * repeated here.
 */

import React, { useEffect, useRef, useState } from 'react';
import {
  Check,
  Edit3,
  MessageSquare,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react';

import { Button } from './ui/button';
import { Input } from './ui/input';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from './ui/dialog';
import { groupSessionsByRecency } from '~/lib/utils/group-sessions';
import { useChatStore, useFilteredSessions } from '~/store/chat-store';
import { cn } from '~/lib/utils';

const ChatSidebar: React.FC<{ tone?: 'light' | 'dark' }> = ({
  tone = 'light',
}) => {
  const onDark = tone === 'dark';
  const {
    currentSessionId,
    createNewChat,
    setCurrentSession,
    loadSession,
    deleteSession,
    renameSession,
    searchQuery,
    setSearchQuery,
  } = useChatStore();

  const filteredSessions = useFilteredSessions();
  const groups = groupSessionsByRecency(filteredSessions);

  const [showDeleteConfirm, setShowDeleteConfirm] = useState<string | null>(
    null
  );
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const editInputRef = useRef<HTMLInputElement | null>(null);

  const handleNewChat = async () => {
    try {
      await createNewChat();
    } catch (error) {
      console.error('Failed to create new chat:', error);
    }
  };

  const handleSessionSelect = async (sessionId: string) => {
    setCurrentSession(sessionId);
    try {
      await loadSession(sessionId);
    } catch (error) {
      console.error('Failed to load session:', error);
    }
  };

  const handleDeleteSession = async (sessionId: string) => {
    try {
      await deleteSession(sessionId);
      setShowDeleteConfirm(null);
    } catch (error) {
      console.error('Failed to delete session:', error);
    }
  };

  const handleStartRename = (session: { id: string; title: string }) => {
    setEditingSessionId(session.id);
    setEditTitle(session.title);
  };

  const handleSaveRename = async (sessionId: string) => {
    if (editTitle.trim()) {
      try {
        await renameSession(sessionId, editTitle.trim());
      } catch (error) {
        console.error('Failed to rename session:', error);
      }
    }
    setEditingSessionId(null);
    setEditTitle('');
  };

  const handleCancelRename = () => {
    setEditingSessionId(null);
    setEditTitle('');
  };

  useEffect(() => {
    if (editingSessionId !== null) {
      editInputRef.current?.focus();
      editInputRef.current?.select();
    }
  }, [editingSessionId]);

  return (
    <div
      className={cn(
        'flex h-full w-full flex-col',
        onDark ? 'text-brand-50' : 'bg-white text-brand-950'
      )}
    >
      <div className="flex-shrink-0 space-y-2 p-3">
        <Button
          onClick={handleNewChat}
          className={cn(
            'h-9 w-full justify-start font-medium shadow-none transition-colors',
            onDark
              ? 'border border-brand-200/15 bg-brand-400/10 text-brand-50 hover:bg-brand-400/20'
              : 'bg-brand-700 text-white hover:bg-brand-800'
          )}
          size="sm"
        >
          <Plus className="h-4 w-4" />
          New chat
        </Button>

        <div className="group relative">
          <Search
            className={cn(
              'pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 transition-colors',
              onDark ? 'text-brand-100/70' : 'text-brand-900/65'
            )}
          />
          <Input
            placeholder="Search chats"
            aria-label="Search chats"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className={cn(
              'h-9 pl-9 text-sm shadow-none',
              onDark
                ? 'border-brand-200/15 bg-brand-400/10 text-brand-50 placeholder:text-brand-100/70 focus-visible:border-brand-200/30'
                : 'border-brand-900/10 bg-brand-50/60 placeholder:text-brand-900/65 focus-visible:border-brand-500/40 focus-visible:ring-brand-500/15'
            )}
          />
        </div>
      </div>

      <div className="filter-sidebar-scroll flex-1 overflow-y-auto overscroll-contain px-2 pb-2">
        {filteredSessions.length === 0 ? (
          <div className="px-4 py-12 text-center">
            {searchQuery ? (
              <>
                <Search className="mx-auto mb-3 h-7 w-7 text-brand-900/25" />
                <p className="text-sm text-brand-900/70">
                  No chats match{' '}
                  <span className="font-medium text-brand-950">
                    &quot;{searchQuery}&quot;
                  </span>
                </p>
              </>
            ) : (
              <>
                <MessageSquare className="mx-auto mb-3 h-7 w-7 text-brand-900/25" />
                <p
                  className={
                    onDark
                      ? 'text-sm text-brand-100/80'
                      : 'text-sm text-brand-900/70'
                  }
                >
                  No chats yet
                </p>
                <p className="mt-1 text-xs text-brand-900/65">
                  Ask a question and it will be saved here.
                </p>
              </>
            )}
          </div>
        ) : (
          groups.map((group) => (
            <div key={group.label} className="mb-3 last:mb-0">
              <p
                className={cn(
                  'px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider',
                  onDark ? 'text-brand-100/70' : 'text-brand-900/65'
                )}
              >
                {group.label}
              </p>

              {group.sessions.map((session) => (
                <div
                  key={session.id}
                  className={cn(
                    'group flex items-center gap-1 rounded-lg pr-1 transition-colors',
                    currentSessionId === session.id
                      ? onDark
                        ? 'bg-brand-400/15'
                        : 'bg-brand-50'
                      : onDark
                        ? 'hover:bg-brand-400/10'
                        : 'hover:bg-brand-50/70'
                  )}
                >
                  {editingSessionId === session.id ? (
                    <div className="flex flex-1 items-center gap-1 py-1 pl-2">
                      <Input
                        ref={editInputRef}
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') handleSaveRename(session.id);
                          else if (e.key === 'Escape') handleCancelRename();
                        }}
                        aria-label="Chat title"
                        maxLength={100}
                        className="h-7 border-brand-900/15 bg-white text-xs text-brand-950 shadow-none focus-visible:ring-brand-500/15"
                      />
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label="Save title"
                        className="h-7 w-7 p-0 text-brand-800 hover:bg-brand-100"
                        onClick={() => handleSaveRename(session.id)}
                      >
                        <Check className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label="Cancel rename"
                        className="h-7 w-7 p-0 text-brand-900/65 hover:bg-brand-100"
                        onClick={handleCancelRename}
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => handleSessionSelect(session.id)}
                        aria-current={
                          currentSessionId === session.id ? 'true' : undefined
                        }
                        className={cn(
                          'min-w-0 flex-1 truncate px-3 py-2 text-left text-sm',
                          onDark
                            ? 'text-brand-100/85 hover:text-brand-50'
                            : 'text-brand-900 hover:text-brand-950'
                        )}
                        title={session.title}
                      >
                        {session.title}
                      </button>

                      {/* Revealed on hover, but always reachable by keyboard —
                          opacity, not conditional rendering. Touch screens have
                          no hover, so there they are always shown. */}
                      <div className="flex flex-shrink-0 items-center opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100">
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-7 w-7 p-0 text-brand-900/65 hover:bg-brand-100 hover:text-brand-950"
                          onClick={() => handleStartRename(session)}
                          aria-label={`Rename ${session.title}`}
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-7 w-7 p-0 text-brand-900/65 hover:bg-red-50 hover:text-red-700"
                          onClick={() => setShowDeleteConfirm(session.id)}
                          aria-label={`Delete ${session.title}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </>
                  )}
                </div>
              ))}
            </div>
          ))
        )}
      </div>

      <Dialog
        open={!!showDeleteConfirm}
        onOpenChange={(open) => !open && setShowDeleteConfirm(null)}
      >
        <DialogContent className="border border-brand-900/10 bg-white sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-lg font-semibold text-brand-950">
              Delete chat
            </DialogTitle>
            <DialogDescription className="text-brand-900/70">
              This removes the conversation and its messages. It cannot be
              undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-3 sm:gap-0">
            <Button
              variant="ghost"
              onClick={() => setShowDeleteConfirm(null)}
              className="border border-brand-900/10 text-brand-900/70 hover:bg-brand-50 hover:text-brand-950"
            >
              Cancel
            </Button>
            <Button
              variant="ghost"
              onClick={() =>
                showDeleteConfirm && handleDeleteSession(showDeleteConfirm)
              }
              className="border-0 bg-red-700 text-white hover:bg-red-800"
            >
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ChatSidebar;
