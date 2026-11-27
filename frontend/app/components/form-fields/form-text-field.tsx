import type { Control, FieldPath, FieldValues } from 'react-hook-form';
import {
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '~/components/ui/form';
import { Input } from '~/components/ui/input';

interface FormTextFieldProps<TFieldValues extends FieldValues> {
  control: Control<TFieldValues>;
  name: FieldPath<TFieldValues>;
  label: string;
  placeholder?: string;
  required?: boolean;
  disabled?: boolean;
  type?:
    | 'text'
    | 'email'
    | 'url'
    | 'date'
    | 'number'
    | 'time'
    | 'datetime-local';
  /** Browser/password-manager hint, e.g. `email`, `given-name`, `one-time-code`. */
  autoComplete?: string;
  /**
   * Off by default for `email` and `url`: a phone that capitalises the first
   * letter of an email address turns a valid address into a failed sign-in,
   * and the person cannot see why.
   */
  autoCapitalize?: 'none' | 'sentences' | 'words' | 'characters';
  inputMode?: 'text' | 'email' | 'numeric' | 'tel' | 'url';
  /** Place the cursor here on mount. One field per screen, at most. */
  autoFocus?: boolean;
  /** Extra classes for the input itself — spacing for a code, mostly. */
  className?: string;
}

export function FormTextField<TFieldValues extends FieldValues>({
  control,
  name,
  label,
  placeholder,
  required = false,
  disabled = false,
  type = 'text',
  autoComplete,
  autoCapitalize,
  inputMode,
  autoFocus = false,
  className,
}: FormTextFieldProps<TFieldValues>) {
  const isCaseSensitive = type === 'email' || type === 'url';
  return (
    <FormField
      control={control}
      name={name}
      render={({ field }) => (
        <FormItem>
          <FormLabel>
            {label} {required && <span className="text-destructive">*</span>}
          </FormLabel>
          <FormControl>
            <Input
              type={type}
              placeholder={placeholder}
              disabled={disabled}
              autoComplete={autoComplete}
              autoCapitalize={
                autoCapitalize ?? (isCaseSensitive ? 'none' : undefined)
              }
              autoCorrect={isCaseSensitive ? 'off' : undefined}
              spellCheck={isCaseSensitive ? false : undefined}
              inputMode={inputMode ?? (type === 'email' ? 'email' : undefined)}
              autoFocus={autoFocus}
              className={className}
              {...field}
            />
          </FormControl>
          <FormMessage />
        </FormItem>
      )}
    />
  );
}
