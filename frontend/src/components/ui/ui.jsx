import { forwardRef, useEffect, useId, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Eye, EyeOff, Loader2, X } from "lucide-react";

import { cn } from "@/lib/utils";
import { HopMark } from "@/components/common/Logo";


export function Spinner({ className }) {
  return (
    <Loader2
      className={cn("h-5 w-5 animate-spin text-muted", className)}
      aria-label="Loading"
    />
  );
}


const VARIANTS = {
  primary: "bg-brand text-brand-text hover:opacity-85",
  outline: "border border-border hover:bg-surface",
  ghost: "hover:bg-surface",
  danger: "bg-red-600 text-white hover:bg-red-500",
};


export function Button({
  variant = "primary",
  loading,
  className,
  children,
  ...props
}) {
  return (
    <button
      {...props}
      disabled={props.disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium transition disabled:opacity-50",
        VARIANTS[variant],
        className,
      )}
    >
      {loading && <Spinner className="h-4 w-4 text-current" />}
      {children}
    </button>
  );
}


const field =
  "w-full rounded-md border border-border bg-bg px-3 py-2 text-sm outline-none placeholder:text-muted focus:border-brand";


function Wrap({ label, error, hint, children }) {
  return (
    <label className="block space-y-1">
      {label && <span className="text-sm font-medium">{label}</span>}
      {children}
      {hint && !error && (
        <span className="block text-xs text-muted">{hint}</span>
      )}
      {error && <span className="block text-xs text-red-500">{error}</span>}
    </label>
  );
}


export const Input = forwardRef(function Input(
  { label, error, hint, className, ...props },
  ref,
) {
  return (
    <Wrap label={label} error={error} hint={hint}>
      <input
        ref={ref}
        {...props}
        className={cn(field, className)}
      />
    </Wrap>
  );
});


export const PasswordInput = forwardRef(function PasswordInput(
  { label, error, hint, className, id, ...props },
  ref,
) {
  const generatedId = useId();
  const inputId = id || generatedId;
  const [visible, setVisible] = useState(false);

  return (
    <div className="space-y-1">
      {label && (
        <label htmlFor={inputId} className="block text-sm font-medium">
          {label}
        </label>
      )}
      <div className="relative">
        <input
          id={inputId}
          ref={ref}
          {...props}
          type={visible ? "text" : "password"}
          className={cn(field, "pr-10", className)}
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          className="absolute inset-y-0 right-0 flex items-center px-3 text-muted transition hover:text-text"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>
      {hint && !error && (
        <span className="block text-xs text-muted">{hint}</span>
      )}
      {error && <span className="block text-xs text-red-500">{error}</span>}
    </div>
  );
});


export const Textarea = forwardRef(function Textarea(
  { label, error, hint, className, ...props },
  ref,
) {
  return (
    <Wrap label={label} error={error} hint={hint}>
      <textarea
        ref={ref}
        rows={4}
        {...props}
        className={cn(field, className)}
      />
    </Wrap>
  );
});


export const Select = forwardRef(function Select(
  { label, error, children, className, ...props },
  ref,
) {
  return (
    <Wrap label={label} error={error}>
      <select
        ref={ref}
        {...props}
        className={cn(field, className)}
      >
        {children}
      </select>
    </Wrap>
  );
});


export const Card = ({ title, className, children }) => (
  <div
    className={cn(
      "rounded-xl border border-border bg-surface p-5",
      className,
    )}
  >
    {title && <h3 className="mb-2 text-sm font-medium">{title}</h3>}
    {children}
  </div>
);


// Empty list: the HopMail mark with its ears drooped.
export const Empty = ({
  title = "Nothing here yet",
  text,
}) => (
  <div className="rounded-xl border border-dashed border-border p-10 text-center">
    <HopMark pose="droop" className="mx-auto mb-3 h-14 w-14 text-muted" />
    <p className="font-medium">{title}</p>
    {text && <p className="mt-1 text-sm text-muted">{text}</p>}
  </div>
);


export const ErrorBox = ({ error }) => {
  if (!error) return null;

  const message =
    error?.response?.data?.detail ||
    error.message ||
    "Something went wrong";

  return (
    <div className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-500">
      {typeof message === "string" ? message : "Request failed"}
    </div>
  );
};


export function Modal({ open, onClose, title, children }) {
  useEffect(() => {
    const handleKey = (event) => {
      if (event.key === "Escape") onClose();
    };

    if (open) window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.div
            className="w-full max-w-lg rounded-xl border border-border bg-bg p-6"
            initial={{ y: 12 }}
            animate={{ y: 0 }}
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="font-semibold">{title}</h3>
              <button onClick={onClose} aria-label="Close">
                <X className="h-4 w-4" />
              </button>
            </div>
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}


export function Drawer({ open, onClose, title, children }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-50 bg-black/50"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.aside
            className="absolute right-0 top-0 h-full w-full max-w-md overflow-y-auto border-l border-border bg-bg p-6"
            initial={{ x: 40 }}
            animate={{ x: 0 }}
            exit={{ x: 40 }}
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <h3 className="font-semibold leading-snug">{title}</h3>
              <button onClick={onClose} aria-label="Close">
                <X className="h-4 w-4" />
              </button>
            </div>
            {children}
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}