export function parseExtraFoodInput(input: string): { name: string; quantity: string } {
  const trimmed = input.trim();
  const match = trimmed.match(
    /^(\d+(?:\.\d+)?(?:\s*(?:g|kg|ml|l|cup|cups|piece|pieces|pc|pcs|slice|slices|bowl|bowls|tbsp|tsp|portion|portions))?)\s+(.+)$/i
  );

  if (match) {
    return {
      quantity: match[1].replace(/\s+/g, ' ').trim(),
      name: match[2].trim(),
    };
  }

  return { name: trimmed, quantity: '1 portion' };
}
