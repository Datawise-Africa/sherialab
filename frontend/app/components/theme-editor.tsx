import { useState } from 'react';
import { Settings } from 'lucide-react';
import { useAppDispatch, useAppSelector } from '~/store/hooks';
import {
  toggleDarkMode,
  setPrimaryHue,
  setBorderRadius,
  resetTheme,
} from '~/store/slices/theme-slice';
import { Button } from '~/components/ui/button';
import { Slider } from '~/components/ui/slider';
import { Switch } from '~/components/ui/switch';
import { Label } from '~/components/ui/label';
import { cn } from '~/lib/utils';

export function ThemeEditor() {
  const [open, setOpen] = useState(false);
  const dispatch = useAppDispatch();
  const { darkMode, primaryHue, borderRadius } = useAppSelector((s) => s.theme);

  return (
    <>
      {/* Floating gear button */}
      <button
        onClick={() => setOpen((prev) => !prev)}
        className="fixed bottom-6 right-6 z-50 flex h-10 w-10 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-lg transition-transform hover:scale-110"
        aria-label="Open theme editor"
      >
        <Settings className="h-5 w-5" />
      </button>

      {/* Panel */}
      <div
        className={cn(
          'fixed bottom-20 right-6 z-50 w-72 rounded-xl border bg-popover p-4 shadow-xl transition-all',
          open ? 'visible opacity-100' : 'invisible opacity-0'
        )}
      >
        <h2 className="mb-4 text-sm font-semibold">Theme Editor</h2>

        {/* Dark mode */}
        <div className="mb-4 flex items-center justify-between">
          <Label htmlFor="dark-mode">Dark mode</Label>
          <Switch
            id="dark-mode"
            checked={darkMode}
            onCheckedChange={() => dispatch(toggleDarkMode())}
          />
        </div>

        {/* Primary hue */}
        <div className="mb-4">
          <Label className="mb-2 block text-xs">
            Primary hue — {primaryHue}°
          </Label>
          <Slider
            min={0}
            max={360}
            step={1}
            value={[primaryHue]}
            onValueChange={([v]) => dispatch(setPrimaryHue(v ?? primaryHue))}
          />
        </div>

        {/* Border radius */}
        <div className="mb-4">
          <Label className="mb-2 block text-xs">
            Border radius — {borderRadius}rem
          </Label>
          <Slider
            min={0}
            max={2}
            step={0.1}
            value={[borderRadius]}
            onValueChange={([v]) =>
              dispatch(setBorderRadius(v ?? borderRadius))
            }
          />
        </div>

        <Button
          variant="outline"
          size="sm"
          className="w-full"
          onClick={() => dispatch(resetTheme())}
        >
          Reset to defaults
        </Button>
      </div>
    </>
  );
}
