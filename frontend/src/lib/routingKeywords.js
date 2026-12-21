export const MAX_ROUTING_KEYWORDS = 50;

export function splitRoutingKeywords(text) {
  return String(text ?? "")
    .split(/[\n,]/)
    .map((phrase) => phrase.trim())
    .filter(Boolean);
}

export function routingKeywordCount(text) {
  return splitRoutingKeywords(text).length;
}

export function keepWithinRoutingKeywordLimit(previousText, nextText) {
  const nextPhrases = splitRoutingKeywords(nextText);
  if (nextPhrases.length <= MAX_ROUTING_KEYWORDS) {
    const previousSeparators = (
      String(previousText ?? "").match(/[\n,]/g) || []
    ).length;
    const nextSeparators = (String(nextText ?? "").match(/[\n,]/g) || []).length;
    if (
      routingKeywordCount(previousText) >= MAX_ROUTING_KEYWORDS &&
      nextSeparators > previousSeparators
    ) {
      return previousText;
    }
    return nextText;
  }
  if (routingKeywordCount(previousText) >= MAX_ROUTING_KEYWORDS) {
    return previousText;
  }
  return nextPhrases.slice(0, MAX_ROUTING_KEYWORDS).join("\n");
}
