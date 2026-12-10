import { useState } from 'react';
import { Plus, X } from 'lucide-react';

export function TagInput({ id, label, values = [], onChange, placeholder }) {
  const [draft, setDraft] = useState('');

  const addValues = (rawText) => {
    const incoming = rawText
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean);
    if (incoming.length === 0) return;

    const existingLower = new Set(values.map((v) => v.toLowerCase()));
    const merged = [...values];
    for (const item of incoming) {
      if (!existingLower.has(item.toLowerCase())) {
        merged.push(item);
        existingLower.add(item.toLowerCase());
      }
    }
    onChange(merged);
    setDraft('');
  };

  const removeValue = (itemToRemove) => {
    onChange(values.filter((item) => item !== itemToRemove));
  };

  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-xs font-medium text-espresso-700">
        {label}
      </label>
      <div className="flex gap-2">
        <input
          id={id}
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              addValues(draft);
            }
          }}
          placeholder={placeholder}
          className="flex-1 rounded-lg border border-cream-300 bg-cream-50/40 px-3 py-2 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
        />
        <button
          type="button"
          onClick={() => addValues(draft)}
          aria-label={`Add ${label}`}
          className="inline-flex items-center gap-1 rounded-lg border border-cream-300 bg-white px-3 py-2 text-xs font-medium text-espresso-800 transition-colors hover:bg-cream-100"
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </button>
      </div>

      {values.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {values.map((item) => (
            <span
              key={item}
              className="inline-flex items-center gap-1 rounded-md border border-cream-300 bg-cream-100 px-2.5 py-1 text-xs font-medium text-espresso-800"
            >
              {item}
              <button
                type="button"
                onClick={() => removeValue(item)}
                aria-label={`Remove ${item}`}
                className="rounded p-0.5 text-espresso-500 hover:bg-cream-200 hover:text-espresso-900"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
