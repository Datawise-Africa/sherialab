import { useState, useRef, useEffect } from 'react';
import { useSearchParams } from 'react-router';
import type { ChangeEvent, FormEvent } from 'react';
import ChatSettings from '~/components/chat-settings';
import { cn } from '~/lib/utils';
import { DEFAULT_CHAT_TITLE, generateChatTitle } from '~/lib/utils/chat-title';
import { AppSidebarBody } from '~/components/layout/app-sidebar';
import {
  useChatStore,
  useCurrentSession,
  useCurrentSessionMessagesCount,
  useIsLoading,
  useShowSettings,
} from '~/store/chat-store';
import { useAppDispatch, useAppSelector } from '~/store/hooks';
import { setMessageFeedback } from '~/store/slices/chat-slice';
import {
  FeedbackAlreadySubmittedError,
  useSubmitFeedbackMutation,
} from '~/features/admin';
import type { Message } from '~/store/chat-store';
import { ChatHeader } from './_components/chat-header';
import { ChatEmptyState } from './_components/chat-empty-state';
import { MessageBubble, TypingIndicator } from './_components/message-bubble';
import { ChatInput } from './_components/chat-input';
import { RenameDialog, DeleteDialog } from './_components/chat-dialogs';
import { MobileSidebar } from './_components/mobile-sidebar';

export default function Chatbot() {
  const {
    streamMessage,
    setLoading,
    toggleSettings,
    deleteSession,
    renameSession,
    loadConversations,
    createNewChat,
    currentSessionId,
  } = useChatStore();

  const isAuthenticated = useAppSelector((s) => s.auth.isAuthenticated);
  const dispatch = useAppDispatch();
  const submitFeedback = useSubmitFeedbackMutation();
  const [pendingFeedbackId, setPendingFeedbackId] = useState<string | null>(
    null
  );
  // Tied to one answer so the notice points at the thumbs that were clicked.
  const [feedbackNotice, setFeedbackNotice] = useState<{
    interactionId: string;
    text: string;
  } | null>(null);

  const handleFeedback = async (interactionId: string, liked: boolean) => {
    if (!isAuthenticated) {
      setFeedbackNotice({ interactionId, text: 'Sign in to rate responses.' });
      return;
    }
    setPendingFeedbackId(interactionId);
    setFeedbackNotice(null);
    try {
      await submitFeedback.mutateAsync({ interactionId, liked });
      dispatch(setMessageFeedback({ interactionId, liked }));
    } catch (err) {
      if (err instanceof FeedbackAlreadySubmittedError) {
        dispatch(setMessageFeedback({ interactionId }));
        setFeedbackNotice({
          interactionId,
          text: 'You have already rated this response.',
        });
      } else {
        setFeedbackNotice({
          interactionId,
          text:
            err instanceof Error ? err.message : 'Could not submit feedback.',
        });
      }
    } finally {
      setPendingFeedbackId(null);
    }
  };
  const currentSession = useCurrentSession();
  const messagesCount = useCurrentSessionMessagesCount();
  const isLoading = useIsLoading();
  const showSettings = useShowSettings();

  // `useChatStore()` rebuilds its action objects on every render, so
  // `loadConversations` is a new function identity each time. Depending on it
  // here meant: effect runs → store updates → re-render → new identity →
  // effect runs again. It was firing hundreds of requests a minute at the
  // conversations endpoint, which is what made this screen look broken.
  const conversationsRequested = useRef(false);

  useEffect(() => {
    if (!isAuthenticated) {
      conversationsRequested.current = false;
      return;
    }
    if (conversationsRequested.current) return;
    conversationsRequested.current = true;
    loadConversations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  // ── Local state ─────────────────────────────────────────────────────────────

  const [searchParams, setSearchParams] = useSearchParams();
  const [inputValue, setInputValue] = useState('');
  const [showSidebar, setShowSidebar] = useState(true);
  const [showMobileSidebar, setShowMobileSidebar] = useState(false);
  const [attachments, setAttachments] = useState<File[]>([]);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);
  const [showRenameDialog, setShowRenameDialog] = useState(false);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [renameValue, setRenameValue] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const displayMessages = currentSession?.messages || [];

  // ── Effects ─────────────────────────────────────────────────────────────────

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messagesCount]);

  // Signing out with files already picked must not leave them queued: the
  // backend refuses uploads from signed-out visitors.
  useEffect(() => {
    if (!isAuthenticated) setAttachments([]);
  }, [isAuthenticated]);

  useEffect(() => {
    if (currentSessionId && messagesCount === 0) {
      setInputValue('');
      setAttachments([]);
    }
  }, [currentSessionId, messagesCount]);

  // A question handed over from another surface — "Ask Sheria Lab about this case"
  // on a judgment, for one. Prefilled rather than sent, so the person can add
  // to it before committing; sending it for them removes that choice.
  const seededQuestion = searchParams.get('q');
  useEffect(() => {
    if (!seededQuestion) return;
    setInputValue(seededQuestion);
    // Dropped from the URL once it is in the box: a refresh should not refill
    // a question the user has since deleted.
    setSearchParams(
      (params) => {
        params.delete('q');
        return params;
      },
      { replace: true }
    );
  }, [seededQuestion, setSearchParams]);

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 768) {
        setShowMobileSidebar(false);
      }
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // ── Handlers ────────────────────────────────────────────────────────────────

  const send = async (messageContent: string) => {
    const selectedAttachments = attachments;
    setInputValue('');
    setAttachments([]);
    setAttachmentError(null);
    setLoading(true);

    try {
      let sessionId = currentSessionId;
      if (!sessionId) {
        // Named in the create request itself, so the title is saved with the
        // chat rather than patched on after it.
        const session = await createNewChat(generateChatTitle(messageContent));
        sessionId = session.id;
      }
      if (sessionId) {
        await streamMessage(sessionId, messageContent, selectedAttachments);
      }
    } catch (error) {
      console.error('Error sending message:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim()) return;
    void send(inputValue.trim());
  };

  const handleFileSelect = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    const allowed = new Set(['pdf', 'docx', 'txt']);
    const invalid = files.find(
      (file) => !allowed.has(file.name.split('.').pop()?.toLowerCase() ?? '')
    );
    if (invalid) {
      setAttachmentError('Upload PDF, DOCX, or TXT files only.');
      e.target.value = '';
      return;
    }
    if (files.some((file) => file.size > 5 * 1024 * 1024)) {
      setAttachmentError('Each attachment must be 5 MB or smaller.');
      e.target.value = '';
      return;
    }
    if (attachments.length + files.length > 3) {
      setAttachmentError('Attach no more than 3 documents per message.');
      e.target.value = '';
      return;
    }
    setAttachmentError(null);
    setAttachments((prev) => [...prev, ...files]);
    e.target.value = '';
  };

  const handleExportChat = () => {
    if (!currentSession || displayMessages.length === 0) return;
    const chatData = {
      title: currentSession.title || 'chat',
      messages: displayMessages.map((msg: Message) => ({
        role: msg.role,
        content: msg.content,
        timestamp: msg.timestamp,
        caseReferences: msg.caseReferences,
      })),
    };
    const blob = new Blob([JSON.stringify(chatData, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(currentSession.title || 'chat').replace(/[^a-z0-9]/gi, '_').toLowerCase()}_chat.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleStartRename = () => {
    if (currentSession) {
      setRenameValue(currentSession.title || DEFAULT_CHAT_TITLE);
      setShowRenameDialog(true);
    }
  };

  const handleSaveRename = () => {
    if (currentSessionId && renameValue.trim()) {
      renameSession(currentSessionId, renameValue.trim());
      setShowRenameDialog(false);
      setRenameValue('');
    }
  };

  const handleDeleteConfirm = () => {
    if (currentSessionId) {
      deleteSession(currentSessionId);
      setShowDeleteDialog(false);
    }
  };

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="min-h-screen bg-white text-black">
      <div className="flex h-screen">
        {/* Collapsed, not hidden: the rail is the only way off this page, so
            the toggle narrows it to icons rather than removing it. */}
        <div
          className={cn(
            'hidden flex-shrink-0 transition-[width] duration-200 lg:block',
            showSidebar ? 'w-64' : 'w-16'
          )}
        >
          <AppSidebarBody collapsed={!showSidebar} />
        </div>

        {/* `min-w-0`: without it this column's automatic minimum is the width of
            its widest child, so a wide markdown table in one answer refused to
            shrink and pushed the whole page sideways — the table's own
            `overflow-x-auto` never got the chance to scroll. */}
        <div className="flex min-w-0 flex-1 flex-col bg-gradient-to-b from-white to-gray-50/50">
          <ChatHeader
            title={currentSession?.title}
            messagesCount={messagesCount}
            hasSession={!!currentSession}
            hasMessages={displayMessages.length > 0}
            onToggleSidebar={() => setShowSidebar((p) => !p)}
            onToggleMobileSidebar={() => setShowMobileSidebar((p) => !p)}
            onToggleSettings={toggleSettings}
            onExportChat={handleExportChat}
            onStartRename={handleStartRename}
            onStartDelete={() => setShowDeleteDialog(true)}
          />

          {/* Messages Area */}
          <div className="min-w-0 flex-1 overflow-y-auto p-3 sm:p-6">
            <div className="mx-auto min-w-0 max-w-4xl space-y-3 sm:space-y-4">
              {displayMessages.length === 0 ? (
                <ChatEmptyState onAsk={(question) => void send(question)} />
              ) : (
                displayMessages.map((message: Message, index) => (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    index={index}
                    onFeedback={handleFeedback}
                    pendingFeedbackId={pendingFeedbackId}
                    feedbackNotice={
                      feedbackNotice &&
                      feedbackNotice.interactionId === message.interactionId
                        ? feedbackNotice.text
                        : null
                    }
                    onDismissFeedbackNotice={() => setFeedbackNotice(null)}
                  />
                ))
              )}

              {/* `isLoading` also covers loading the conversation list, so
                  without the message check a "Thinking…" bubble floats under
                  the suggestions of a chat nobody has spoken in yet. Once an
                  answer starts streaming the bubble carries its own state, so
                  this is only for the gap before it exists. */}
              {isLoading &&
                displayMessages.length > 0 &&
                !displayMessages.at(-1)?.streaming && <TypingIndicator />}

              <div ref={messagesEndRef} />
            </div>
          </div>

          <ChatInput
            inputValue={inputValue}
            isLoading={isLoading}
            attachments={attachments}
            attachmentError={attachmentError}
            onDismissAttachmentError={() => setAttachmentError(null)}
            canAttach={isAuthenticated}
            onAttachBlocked={() =>
              setAttachmentError('Sign in to upload documents.')
            }
            onInputChange={setInputValue}
            onSubmit={handleSubmit}
            onFileSelect={handleFileSelect}
            onRemoveAttachment={(i) =>
              setAttachments((prev) => prev.filter((_, idx) => idx !== i))
            }
          />
        </div>
      </div>

      <MobileSidebar
        open={showMobileSidebar}
        onClose={() => setShowMobileSidebar(false)}
      />

      {showSettings && <ChatSettings onClose={toggleSettings} />}

      <RenameDialog
        open={showRenameDialog}
        value={renameValue}
        onValueChange={setRenameValue}
        onSave={handleSaveRename}
        onCancel={() => {
          setShowRenameDialog(false);
          setRenameValue('');
        }}
        onOpenChange={setShowRenameDialog}
      />

      <DeleteDialog
        open={showDeleteDialog}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setShowDeleteDialog(false)}
        onOpenChange={setShowDeleteDialog}
      />
    </div>
  );
}
