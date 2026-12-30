type Props = {
  name: string;
  label: string;
  hint?: string;
  value: string | undefined;
  options: readonly (readonly [value: string, label: string])[];
  onChange: (value: string) => void;
};

/** One-click choice. Clicking the selected option again clears it, because every reading field is optional. */
export function Seg({ name, label, hint, value, options, onChange }: Props) {
  return <div className="field">
    <span className="field-label" title={hint}>{label}</span>
    <div className="seg" role="group" aria-label={label} data-name={name}>
      {options.map(([option, text]) => <button key={option} type="button" data-value={option} aria-pressed={value === option}
        onClick={() => onChange(value === option ? '' : option)}>{text}</button>)}
    </div>
  </div>;
}
