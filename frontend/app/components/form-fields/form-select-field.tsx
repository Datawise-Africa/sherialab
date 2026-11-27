import { X } from 'lucide-react';
import type { Control, FieldPath, FieldValues } from 'react-hook-form';
import {
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '~/components/ui/form';
import { AsyncSelect, type SelectOption } from '~/components/ui/async-select';

type ValueAs = 'string' | 'number' | 'boolean';

interface FormSelectFieldBaseProps<TFieldValues extends FieldValues> {
  control: Control<TFieldValues>;
  name: FieldPath<TFieldValues>;
  label: string;
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  loadingText?: string;
  required?: boolean;
  disabled?: boolean;
  options?: SelectOption[];
  onSearch?: (query: string) => Promise<SelectOption[]>;
  debounceMs?: number;
  minSearchLength?: number;
  /** Coerce each selected string value before setting on the form field. */
  valueAs?: ValueAs;
  /** Maximum selections when `multiple` is true. */
  maxSelections?: number;
  onValueChange?: (value: string | string[]) => void;
}

interface SingleSelectProps<
  TFieldValues extends FieldValues,
> extends FormSelectFieldBaseProps<TFieldValues> {
  multiple?: false;
}

interface MultiSelectProps<
  TFieldValues extends FieldValues,
> extends FormSelectFieldBaseProps<TFieldValues> {
  multiple: true;
}

type FormSelectFieldProps<TFieldValues extends FieldValues> =
  | SingleSelectProps<TFieldValues>
  | MultiSelectProps<TFieldValues>;

/**
 * What is currently chosen, as removable chips.
 *
 * A multi-select can only ever say so much inside its trigger — with nineteen
 * practice areas the old comma-joined label ran off the end of the control.
 * The chips carry the answer instead: they wrap onto as many lines as they
 * need at any width, each one can be taken off without reopening the list,
 * and nothing overflows because nothing is forced onto one line.
 */
function SelectedChips({
  values,
  options,
  disabled,
  onRemove,
  onClear,
}: Readonly<{
  values: string[];
  options: SelectOption[];
  disabled: boolean;
  onRemove: (value: string) => void;
  onClear: () => void;
}>) {
  if (values.length === 0) return null;

  const labelFor = (value: string) =>
    options.find((option) => option.value === value)?.label ?? value;

  return (
    <ul className="flex flex-wrap items-center gap-1.5">
      {values.map((value) => (
        <li key={value}>
          <span className="bg-muted text-foreground inline-flex max-w-full items-center gap-1 rounded-full py-1 pr-1 pl-2.5 text-xs">
            <span className="min-w-0 truncate">{labelFor(value)}</span>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onRemove(value)}
              aria-label={`Remove ${labelFor(value)}`}
              className="hover:bg-background focus-visible:ring-ring/50 rounded-full p-0.5 transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50"
            >
              <X className="h-3 w-3" aria-hidden />
            </button>
          </span>
        </li>
      ))}
      {values.length > 1 ? (
        <li>
          <button
            type="button"
            disabled={disabled}
            onClick={onClear}
            className="text-muted-foreground hover:text-foreground focus-visible:ring-ring/50 rounded px-1.5 py-1 text-xs underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50"
          >
            Clear all
          </button>
        </li>
      ) : null}
    </ul>
  );
}

function coerceOne(val: string | null, as: ValueAs): unknown {
  if (val == null) {
    if (as === 'number') return 0;
    if (as === 'boolean') return false;
    return null;
  }
  if (as === 'number') return Number(val);
  if (as === 'boolean') return val === 'true';
  return val;
}

export function FormSelectField<TFieldValues extends FieldValues>({
  control,
  name,
  label,
  placeholder = 'Select an option',
  searchPlaceholder,
  emptyText,
  loadingText,
  required = false,
  disabled = false,
  options,
  onSearch,
  debounceMs,
  minSearchLength,
  valueAs = 'string',
  onValueChange,
  ...rest
}: Readonly<FormSelectFieldProps<TFieldValues>>) {
  const multiple = 'multiple' in rest && rest.multiple === true;
  const maxSelections =
    'maxSelections' in rest ? rest.maxSelections : undefined;

  return (
    <FormField
      control={control}
      name={name}
      render={({ field }) => {
        // Convert stored value(s) back to string(s) for AsyncSelect display
        let displayValue: string | string[] | null;
        if (multiple) {
          displayValue = ((field.value as unknown[]) ?? []).map(String);
        } else {
          displayValue = field.value ? String(field.value) : null;
        }

        return (
          <FormItem className="self-start">
            <FormLabel>
              {label} {required && <span className="text-destructive">*</span>}
            </FormLabel>
            <FormControl>
              {multiple ? (
                <AsyncSelect
                  multiple
                  value={displayValue as string[]}
                  onChange={(vals: string[]) => {
                    const coerced = vals.map((v) => coerceOne(v, valueAs));
                    field.onChange(coerced);
                    onValueChange?.(vals);
                  }}
                  maxSelections={maxSelections}
                  placeholder={placeholder}
                  searchPlaceholder={searchPlaceholder}
                  emptyText={emptyText}
                  loadingText={loadingText}
                  disabled={disabled}
                  options={options}
                  onSearch={onSearch}
                  debounceMs={debounceMs}
                  minSearchLength={minSearchLength}
                />
              ) : (
                <AsyncSelect
                  value={displayValue as string | null}
                  onChange={(val: string | null) => {
                    field.onChange(coerceOne(val, valueAs));
                    onValueChange?.(val ?? '');
                  }}
                  placeholder={placeholder}
                  searchPlaceholder={searchPlaceholder}
                  emptyText={emptyText}
                  loadingText={loadingText}
                  disabled={disabled}
                  options={options}
                  onSearch={onSearch}
                  debounceMs={debounceMs}
                  minSearchLength={minSearchLength}
                />
              )}
            </FormControl>
            {multiple ? (
              <SelectedChips
                values={displayValue as string[]}
                options={options ?? []}
                disabled={disabled}
                onRemove={(value) => {
                  const next = (displayValue as string[]).filter(
                    (current) => current !== value
                  );
                  field.onChange(next.map((v) => coerceOne(v, valueAs)));
                  onValueChange?.(next);
                }}
                onClear={() => {
                  field.onChange([]);
                  onValueChange?.([]);
                }}
              />
            ) : null}
            <FormMessage />
          </FormItem>
        );
      }}
    />
  );
}
