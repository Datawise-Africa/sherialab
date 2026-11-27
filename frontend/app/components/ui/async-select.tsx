import * as React from 'react';
import { Check, ChevronsUpDown, X } from 'lucide-react';
import { cn } from '~/lib/utils';
import { Button } from '~/components/ui/button';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '~/components/ui/command';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '~/components/ui/popover';

export interface SelectOption {
  label: string;
  value: string;
  disabled?: boolean;
}

interface AsyncSelectBaseProps {
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  loadingText?: string;
  disabled?: boolean;
  options?: SelectOption[];
  onSearch?: (query: string) => Promise<SelectOption[]>;
  debounceMs?: number;
  minSearchLength?: number;
  className?: string;
}

interface AsyncSelectSingleProps extends AsyncSelectBaseProps {
  multiple?: false;
  value: string | null;
  onChange: (value: string | null) => void;
}

interface AsyncSelectMultipleProps extends AsyncSelectBaseProps {
  multiple: true;
  value: string[];
  onChange: (value: string[]) => void;
  maxSelections?: number;
}

export type AsyncSelectProps =
  | AsyncSelectSingleProps
  | AsyncSelectMultipleProps;

export function AsyncSelect(props: Readonly<AsyncSelectProps>) {
  const {
    placeholder = 'Select an option',
    searchPlaceholder = 'Search...',
    emptyText = 'No results found.',
    loadingText = 'Loading...',
    disabled,
    options: initialOptions = [],
    onSearch,
    debounceMs = 300,
    minSearchLength = 0,
    className,
  } = props;

  const [open, setOpen] = React.useState(false);
  const [query, setQuery] = React.useState('');
  const [options, setOptions] = React.useState<SelectOption[]>(initialOptions);
  const [loading, setLoading] = React.useState(false);

  React.useEffect(() => {
    setOptions(initialOptions);
  }, [initialOptions]);

  React.useEffect(() => {
    if (!onSearch) return;
    if (query.length < minSearchLength) return;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const results = await onSearch(query);
        setOptions(results);
      } finally {
        setLoading(false);
      }
    }, debounceMs);
    return () => clearTimeout(timer);
  }, [query, onSearch, debounceMs, minSearchLength]);

  const isMultiple = props.multiple === true;
  const selectedValues = isMultiple
    ? props.value
    : props.value
      ? [props.value]
      : [];

  const handleSelect = (value: string) => {
    if (isMultiple) {
      const current = props.value;
      const exists = current.includes(value);
      if (exists) {
        props.onChange(current.filter((v) => v !== value));
      } else {
        if (props.maxSelections && current.length >= props.maxSelections)
          return;
        props.onChange([...current, value]);
      }
    } else {
      props.onChange(value === props.value ? null : value);
      setOpen(false);
    }
  };

  const selectedLabels = options
    .filter((o) => selectedValues.includes(o.value))
    .map((o) => o.label);

  /**
   * What the closed control says.
   *
   * A multi-select used to join every chosen label with a comma, which with
   * nineteen practice areas produced a line of text far longer than the
   * button — unreadable when truncated and overflowing when not. A count is
   * readable at any width; the choices themselves are listed as removable
   * chips beneath the control (see FormSelectField), where they can wrap.
   */
  const displayText = isMultiple
    ? selectedValues.length === 0
      ? placeholder
      : selectedLabels.length === 1
        ? selectedLabels[0]
        : `${selectedValues.length} selected`
    : (selectedLabels[0] ?? placeholder);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          type="button"
          variant="outline"
          role="combobox"
          aria-expanded={open}
          // A combobox cannot take its name from the text inside it, so the
          // placeholder or selection is not an accessible name.
          aria-label={placeholder}
          disabled={disabled}
          className={cn(
            'w-full justify-between',
            selectedLabels.length === 0 && 'text-muted-foreground',
            className
          )}
        >
          <span className="min-w-0 flex-1 truncate text-left">
            {displayText}
          </span>
          {isMultiple && selectedValues.length > 0 ? (
            <X
              // Decorative: it clears the selection, but a nested button is
              // not allowed inside the trigger, so the accessible way to
              // clear is the 'Clear all' control beside the chips.
              aria-hidden
              className="ml-2 h-4 w-4 shrink-0 opacity-50"
              onClick={(e) => {
                e.stopPropagation();
                props.onChange([]);
              }}
            />
          ) : (
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-[--radix-popover-trigger-width] max-w-[calc(100vw-2rem)] min-w-[13rem] p-0"
        align="start"
      >
        <Command shouldFilter={!onSearch}>
          <CommandInput
            placeholder={searchPlaceholder}
            value={query}
            onValueChange={setQuery}
          />
          {/* Radix measures the room below the trigger; on a short screen
              the list shrinks to fit rather than running off the bottom. */}
          <CommandList className="max-h-[min(18rem,var(--radix-popover-content-available-height,18rem))]">
            {loading && (
              <div className="py-2 text-center text-sm text-muted-foreground">
                {loadingText}
              </div>
            )}
            {!loading && <CommandEmpty>{emptyText}</CommandEmpty>}
            <CommandGroup>
              {options.map((option) => {
                const selected = selectedValues.includes(option.value);
                return (
                  <CommandItem
                    key={option.value}
                    value={option.label}
                    disabled={option.disabled}
                    onSelect={() => handleSelect(option.value)}
                    className="items-start"
                  >
                    <Check
                      className={cn(
                        'mt-0.5 h-4 w-4 shrink-0',
                        selected ? 'opacity-100' : 'opacity-0'
                      )}
                    />
                    <span className="min-w-0 flex-1 leading-tight">
                      {option.label}
                    </span>
                  </CommandItem>
                );
              })}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
