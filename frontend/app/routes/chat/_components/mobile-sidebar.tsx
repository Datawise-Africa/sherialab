/**
 * The chat's navigation on small screens.
 *
 * Renders the same rail as the desktop chat page rather than a chats-only
 * panel: on a phone this was the *only* thing a signed-in person could open
 * from the chat, and it contained no way back to the rest of the product.
 *
 * Built on Sheet, so it comes with a focus trap, Escape-to-close and body
 * scroll lock instead of a hand-rolled overlay.
 */

import { AppSidebarBody } from '~/components/layout/app-sidebar';
import { Sheet, SheetContent, SheetTitle } from '~/components/ui/sheet';

export function MobileSidebar({
  open,
  onClose,
}: Readonly<{ open: boolean; onClose: () => void }>) {
  return (
    <Sheet open={open} onOpenChange={(next) => !next && onClose()}>
      <SheetContent
        side="left"
        showCloseButton={false}
        className="w-72 p-0 sm:max-w-72 lg:hidden"
      >
        <SheetTitle className="sr-only">Navigation and chats</SheetTitle>
        <AppSidebarBody onNavigate={onClose} />
      </SheetContent>
    </Sheet>
  );
}
