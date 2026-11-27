import { Sparkles } from 'lucide-react';
import { Link, useLocation } from 'react-router';
import { appendReturnTo } from '~/lib/utils/safe-return';
import { Button } from '~/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '~/components/ui/dialog';
import { useAppModal } from '~/store/slices/modal-slice';

// Type-safe payload for the quota wall (see modal-slice declaration merging).
declare module '~/store/slices/modal-slice' {
  interface ModalRegistry {
    authWall: { feature?: string; limit?: number };
  }
}

const FEATURE_NOUN: Record<string, string> = {
  chat: 'free questions',
  search: 'free searches',
};

/**
 * Shown when the API rejects an anonymous request with
 * `{ reason: 'free_limit_reached' }`. Opened from the axios 403 interceptor via
 * the shared modal store, so it works from anywhere (chat or search) without
 * each call site handling the limit. Dismissible via overlay / Esc; the visible
 * actions drive sign-up.
 */
export function AuthWallModal() {
  const { isOpen, data, close } = useAppModal('authWall');
  const location = useLocation();

  const noun = (data?.feature && FEATURE_NOUN[data.feature]) || 'free uses';
  const limit = data?.limit;

  // Bring the user back to exactly where they were (with their filters /
  // conversation intact, since those live in the in-memory store) after auth.
  const returnTo = `${location.pathname}${location.search}`;
  const loginHref = appendReturnTo('/login', returnTo);
  const registerHref = appendReturnTo('/register', returnTo);

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && close()}>
      <DialogContent
        showCloseButton={false}
        className="sm:max-w-sm gap-0 overflow-hidden rounded-2xl border-white/10 bg-neutral-950 p-0 text-white shadow-2xl"
      >
        <div className="flex flex-col items-center gap-4 px-6 pt-8 pb-6 text-center">
          <span className="flex size-12 items-center justify-center rounded-full bg-primary/15 ring-1 ring-primary/30">
            <Sparkles className="size-5 text-primary" />
          </span>

          <DialogHeader className="items-center gap-2 text-center sm:text-center">
            <DialogTitle className="text-xl font-medium tracking-tight">
              Keep going — it's free
            </DialogTitle>
            <DialogDescription className="text-sm leading-relaxed text-white/75">
              {limit
                ? `You've used all ${limit} ${noun} for today. `
                : `You've reached today's free limit. `}
              Create a free account to continue — your chats and saved cases
              stay with you.
            </DialogDescription>
          </DialogHeader>

          <DialogFooter className="mt-2 flex w-full flex-col gap-2 sm:flex-col">
            <Button asChild size="lg" className="w-full">
              <Link to={registerHref} onClick={close}>
                Create free account
              </Link>
            </Button>
            <Button
              asChild
              variant="ghost"
              className="w-full text-white/75 hover:bg-white/5 hover:text-white"
            >
              <Link to={loginHref} onClick={close}>
                I already have an account
              </Link>
            </Button>
          </DialogFooter>
        </div>
      </DialogContent>
    </Dialog>
  );
}
