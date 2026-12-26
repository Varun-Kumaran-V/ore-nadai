import { useRef } from 'react';
import { Camera } from 'lucide-react';

interface PhotoButtonProps {
  label: string;
  onPick: (file: File) => void;
  className?: string;
  iconOnly?: boolean;
}

export function PhotoButton({ label, onPick, className = '', iconOnly = false }: PhotoButtonProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);

  return (
    <>
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        aria-label={label}
        className={`inline-flex items-center gap-2 rounded-full border text-sm font-medium cursor-pointer ${className}`}
      >
        <Camera className={iconOnly ? 'w-3.5 h-3.5' : 'w-4 h-4'} />
        {!iconOnly && label}
      </button>
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        aria-label={label}
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onPick(file);
          e.target.value = ''; // So the same photo can be sent again.
        }}
      />
    </>
  );
}
