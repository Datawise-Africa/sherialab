import type { KeyboardEvent } from 'react';
import { useEffect, useRef } from 'react';
import { Button } from '~/components/ui/button';
import { Input } from '~/components/ui/input';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '~/components/ui/dialog';

interface RenameDialogProps {
  open: boolean;
  value: string;
  onValueChange: (value: string) => void;
  onSave: () => void;
  onCancel: () => void;
  onOpenChange: (open: boolean) => void;
}

export function RenameDialog({
  open,
  value,
  onValueChange,
  onSave,
  onCancel,
  onOpenChange,
}: Readonly<RenameDialogProps>) {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [open]);

  const handleKeyPress = (e: KeyboardEvent) => {
    if (e.key === 'Enter') {
      onSave();
    } else if (e.key === 'Escape') {
      onCancel();
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md bg-black border border-white/10 shadow-2xl">
        <DialogHeader>
          <DialogTitle className="text-white text-lg font-light">
            Rename Chat
          </DialogTitle>
          <DialogDescription className="text-white/75">
            Change the name of your chat session.
          </DialogDescription>
        </DialogHeader>
        <Input
          ref={inputRef}
          value={value}
          onChange={(e) => onValueChange(e.target.value)}
          onKeyDown={handleKeyPress}
          placeholder="Enter new chat name"
          maxLength={100}
          className="mb-4 bg-white/5 border-white/10 text-white placeholder:text-white/75 focus-visible:ring-1 focus-visible:ring-white/20"
        />
        <DialogFooter className="gap-3 sm:gap-0">
          <Button
            variant="ghost"
            onClick={onCancel}
            className="border border-white/10 text-white/75 hover:text-white hover:bg-white/10 transition-all duration-300"
          >
            Cancel
          </Button>
          <Button
            onClick={onSave}
            className="bg-white hover:bg-white/90 text-black transition-all duration-300 hover:scale-[1.02]"
          >
            Save
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

interface DeleteDialogProps {
  open: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  onOpenChange: (open: boolean) => void;
}

export function DeleteDialog({
  open,
  onConfirm,
  onCancel,
  onOpenChange,
}: Readonly<DeleteDialogProps>) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md bg-black border border-white/10 shadow-2xl">
        <DialogHeader>
          <DialogTitle className="text-white text-lg font-light">
            Clear Chat
          </DialogTitle>
          <DialogDescription className="text-white/75">
            Are you sure you want to clear all messages from this chat? This
            action cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="gap-3 sm:gap-0">
          <Button
            variant="ghost"
            onClick={onCancel}
            className="border border-white/10 text-white/75 hover:text-white hover:bg-white/10 transition-all duration-300"
          >
            Cancel
          </Button>
          <Button
            variant="ghost"
            onClick={onConfirm}
            className="bg-white/10 text-white hover:bg-white/20 border-0 transition-all duration-300"
          >
            Clear Chat
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
