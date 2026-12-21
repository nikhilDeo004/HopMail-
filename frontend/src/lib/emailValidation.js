const LOCAL_PART_PATTERN = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+$/;

export function emailValidationError(value, { required = true, maxLength = 250 } = {}) {
  const email = String(value ?? "").trim();

  if (!email) return required ? "Enter an email address." : "";
  if (email.length > maxLength) {
    return `Email must be ${maxLength} characters or fewer.`;
  }
  if (/\s/.test(email)) return "Email cannot contain spaces.";

  const at = email.indexOf("@");
  if (at <= 0 || at !== email.lastIndexOf("@") || at === email.length - 1) {
    return "Enter an email in the format name@example.com.";
  }

  const local = email.slice(0, at);
  const domain = email.slice(at + 1);
  if (
    local.length > 64 ||
    !LOCAL_PART_PATTERN.test(local) ||
    local.startsWith(".") ||
    local.endsWith(".") ||
    local.includes("..")
  ) {
    return "Enter a valid name before the @ symbol.";
  }
  if (!/^[\p{L}\p{N}.-]+$/u.test(domain)) {
    return "Enter a valid email domain, such as example.com.";
  }

  let asciiDomain;
  try {
    asciiDomain = new URL(`http://${domain}`).hostname;
  } catch {
    return "Enter a valid email domain, such as example.com.";
  }

  const labels = asciiDomain.split(".");
  if (
    asciiDomain.length > 253 ||
    labels.length < 2 ||
    labels.some(
      (label) =>
        !label ||
        label.length > 63 ||
        !/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/i.test(label),
    ) ||
    labels.at(-1).length < 2
  ) {
    return "Enter a valid email domain, such as example.com.";
  }
  if (labels.at(-1).toLowerCase() === labels.at(-2).toLowerCase()) {
    return "Email domain cannot repeat its ending, like .com.com.";
  }

  return "";
}

export function isValidEmail(value, options) {
  return emailValidationError(value, options) === "";
}
