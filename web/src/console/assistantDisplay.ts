/** Protocol fields are optional on historical or flattened payloads. */
export function isInternalAssistantContent(value: {
  role?: unknown;
  type?: unknown;
  channel?: unknown;
}): boolean {
  return [value.role, value.type, value.channel].some(
    marker => marker === "reasoning" || marker === "thinking",
  );
}

/** Display only: retain raw streaming text and model/checkpoint history. */
export function assistantDisplayText(text: string): string {
  let remaining = text;
  while (true) {
    const trailing = /^\s*<\/think>/i.exec(remaining);
    if (trailing) {
      remaining = remaining.slice(trailing[0].length).trimStart();
      continue;
    }
    const opening = /^\s*<think>/i.exec(remaining);
    if (!opening) break;
    const closing = /<\/think>/i.exec(remaining.slice(opening[0].length));
    if (!closing) return "";
    remaining = remaining.slice(opening[0].length + closing.index + closing[0].length).trimStart();
  }
  const partial = remaining.trimStart().toLowerCase();
  if (partial && ["<think>", "</think>"].some(tag => tag.startsWith(partial))) return "";
  // 模型偶尔会把宿主只读上下文快照复述为回答；该快照只供模型使用。
  const markers = ["【host_context_update", "【host_history_reference"];
  const matches = markers.map(marker => remaining.indexOf(marker)).filter(index => index >= 0);
  const hostSnapshot = matches.length ? Math.min(...matches) : -1;
  const partialMarker = remaining.lastIndexOf("【");
  if (hostSnapshot < 0 && partialMarker >= 0 && markers.some(marker => marker.startsWith(remaining.slice(partialMarker)))) {
    return remaining.slice(0, partialMarker).trimEnd();
  }
  return hostSnapshot < 0 ? remaining : remaining.slice(0, hostSnapshot).trimEnd();
}
