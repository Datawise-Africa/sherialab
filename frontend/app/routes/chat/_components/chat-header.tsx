import {
  Download,
  Edit3,
  Menu,
  PanelLeft,
  Settings,
  Trash2,
} from 'lucide-react';
import { Button } from '~/components/ui/button';

interface ChatHeaderProps {
  title: string | undefined;
  messagesCount: number;
  hasSession: boolean;
  hasMessages: boolean;
  onToggleSidebar: () => void;
  onToggleMobileSidebar: () => void;
  onToggleSettings: () => void;
  onExportChat: () => void;
  onStartRename: () => void;
  onStartDelete: () => void;
}

export function ChatHeader({
  title,
  messagesCount,
  hasSession,
  hasMessages,
  onToggleSidebar,
  onToggleMobileSidebar,
  onToggleSettings,
  onExportChat,
  onStartRename,
  onStartDelete,
}: Readonly<ChatHeaderProps>) {
  return (
    <div className="sticky top-0 z-10 border-b border-brand-900/10 bg-white/90 px-4 py-3 backdrop-blur sm:px-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-2 sm:space-x-4">
          <Button
            variant="ghost"
            size="sm"
            onClick={onToggleMobileSidebar}
            /* `lg:hidden`, not `md:hidden`: the rail only appears at `lg`, so
               a `md` breakpoint here left 768–1024px with no rail *and* no way
               to open one. */
            className="h-8 w-8 p-0 text-brand-900/70 transition-colors hover:bg-brand-500/10 hover:text-brand-950 lg:hidden"
            aria-label="Open navigation"
          >
            <Menu className="h-4 w-4" />
          </Button>

          {/* Was a Settings gear at `md`, on a page whose rail only exists at
              `lg` — the wrong icon in the wrong place for "collapse the rail". */}
          <Button
            variant="ghost"
            size="sm"
            onClick={onToggleSidebar}
            aria-label="Toggle navigation rail"
            title="Toggle navigation rail"
            className="hidden h-8 w-8 p-0 text-brand-900/70 transition-colors hover:bg-brand-500/10 hover:text-brand-950 lg:inline-flex"
          >
            <PanelLeft className="h-4 w-4" />
          </Button>

          <div className="min-w-0 flex-1">
            <h1 className="text-base sm:text-lg font-light text-black">
              {/* The title is the rename control on every screen: the Rename
                  button beside it only exists from `md` up, which left phones
                  with no way to rename the chat they were in. */}
              {hasSession ? (
                <button
                  type="button"
                  onClick={onStartRename}
                  title="Rename chat"
                  aria-label={`Rename chat: ${title || 'New Chat'}`}
                  className="group/title -mx-1.5 flex max-w-full items-center gap-1.5 rounded-md px-1.5 text-left transition-colors hover:bg-brand-500/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30"
                >
                  <span className="truncate">{title || 'New Chat'}</span>
                  <Edit3
                    aria-hidden="true"
                    className="h-3.5 w-3.5 shrink-0 text-brand-900/50 opacity-100 transition-opacity md:opacity-0 md:group-hover/title:opacity-100 md:group-focus-visible/title:opacity-100"
                  />
                </button>
              ) : (
                <span className="font-light">
                  New <span className="font-bold">Chat</span>
                </span>
              )}
            </h1>
            <p className="text-xs sm:text-sm text-black/60">
              {messagesCount} message{messagesCount !== 1 ? 's' : ''}
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-1 sm:space-x-2">
          <div className="flex md:hidden space-x-1">
            <Button
              variant="ghost"
              size="sm"
              onClick={onToggleSettings}
              className="h-8 w-8 p-0 text-black/60 hover:text-black hover:bg-black/5 transition-all duration-300"
            >
              <Settings className="h-4 w-4" />
            </Button>
          </div>

          <div className="hidden md:flex items-center space-x-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={onExportChat}
              disabled={!hasSession || !hasMessages}
              className="text-black/60 hover:text-black hover:bg-black/5 disabled:opacity-30 transition-all duration-300 group"
            >
              <Download className="h-4 w-4 mr-2 transition-transform duration-300 group-hover:-translate-y-0.5" />
              <span className="hidden sm:inline">Export</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={onStartDelete}
              disabled={!hasSession}
              className="text-black/60 hover:text-black hover:bg-black/5 disabled:opacity-30 transition-all duration-300"
            >
              <Trash2 className="h-4 w-4 mr-2" />
              <span className="hidden sm:inline">Clear</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={onStartRename}
              disabled={!hasSession}
              className="text-black/60 hover:text-black hover:bg-black/5 disabled:opacity-30 transition-all duration-300"
            >
              <Edit3 className="h-4 w-4 mr-2" />
              <span className="hidden sm:inline">Rename</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={onToggleSettings}
              className="text-black/60 hover:text-black hover:bg-black/5 transition-all duration-300"
            >
              <Settings className="h-4 w-4 mr-2" />
              <span className="hidden sm:inline">Settings</span>
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
