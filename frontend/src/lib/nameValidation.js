const ALPHABETIC_WORDS = /^\p{L}[\p{L}\p{M}]*(?:\s+\p{L}[\p{L}\p{M}]*)*$/u;

export function nameValidationError(value, { required = true, maxLength = 32 } = {}) {
  const name = String(value ?? "").trim();

  if (!name) return required ? "Enter a name." : "";
  if (name.length > maxLength) {
    return `Name must be ${maxLength} characters or fewer.`;
  }
  if (!ALPHABETIC_WORDS.test(name)) {
    return "Use letters and spaces only; numbers and symbols aren’t allowed.";
  }

  return "";
}

export function isValidName(value, options) {
  return nameValidationError(value, options) === "";
}
