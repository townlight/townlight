// Styles for the Safety screen, scoped to section[data-townlight-safety].
// Kept as a TypeScript string (not a CSS import) so the desktop Node tests can
// import Safety view modules without a CSS loader.
export const SAFETY_STYLES = `
section[data-townlight-safety] {
  --safety-ink: #1d252d;
  --safety-sub: #536575;
  --safety-line: #d7e0e7;
  --safety-field: #b8c8d3;
  --safety-action: #1e5f74;
  --safety-action-soft: #e9f1f4;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
  align-items: start;
  justify-items: start;
  width: 100%;
  max-width: 920px;
  min-width: 0;
  color: var(--safety-ink);
  font-size: 15px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

section[data-townlight-safety] *,
section[data-townlight-safety] *::before,
section[data-townlight-safety] *::after {
  box-sizing: border-box;
}

section[data-townlight-safety] [hidden] {
  display: none !important;
}

section[data-townlight-safety] h2 {
  margin: 0;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.25;
  overflow-wrap: anywhere;
}

section[data-townlight-safety] p {
  margin: 0;
  width: 100%;
  max-width: 76ch;
  overflow-wrap: anywhere;
}

section[data-townlight-safety] [data-safety-status] {
  display: block;
  width: 100%;
  margin: 0;
  color: var(--safety-ink);
  overflow-wrap: anywhere;
}

section[data-townlight-safety] [data-safety-status]:not(:empty) {
  padding: 10px 12px;
  border-radius: 6px;
  background: var(--safety-action-soft);
}

section[data-townlight-safety] label {
  display: block;
  width: 100%;
  min-width: 0;
  color: #3f5361;
  font-weight: 600;
  overflow-wrap: anywhere;
}

section[data-townlight-safety] label:has(> input[type="checkbox"]) {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  cursor: pointer;
}

section[data-townlight-safety] :is(input:not([type="checkbox"]), select, textarea) {
  display: block;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  min-height: 40px;
  margin-top: 5px;
  padding: 9px 11px;
  border: 1px solid var(--safety-field);
  border-radius: 5px;
  background: #ffffff;
  color: var(--safety-ink);
  font: inherit;
  font-weight: 400;
  line-height: 1.45;
}

section[data-townlight-safety] select {
  text-overflow: ellipsis;
}

section[data-townlight-safety] textarea {
  min-height: 96px;
  resize: vertical;
}

section[data-townlight-safety] input[type="checkbox"] {
  flex: none;
  width: 18px;
  height: 18px;
  min-height: 0;
  margin: 2px 0 0;
  padding: 0;
  accent-color: var(--safety-action);
}

section[data-townlight-safety] :is(input, select, textarea):disabled {
  background: #f3f6f8;
  color: var(--safety-sub);
  opacity: 1;
  -webkit-text-fill-color: var(--safety-sub);
  cursor: not-allowed;
}

section[data-townlight-safety] :is(input, select, textarea):focus-visible,
section[data-townlight-safety] button:focus-visible {
  outline: 3px solid var(--safety-action);
  outline-offset: 2px;
}

section[data-townlight-safety] button {
  max-width: 100%;
  min-height: 40px;
  padding: 9px 14px;
  border: 1px solid var(--safety-field);
  border-radius: 5px;
  background: #ffffff;
  color: var(--safety-action);
  font: inherit;
  font-weight: 700;
  line-height: 1.3;
  text-align: center;
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: pointer;
}

section[data-townlight-safety] button:hover {
  background: var(--safety-action-soft);
}

section[data-townlight-safety] button:disabled {
  background: #ffffff;
  opacity: 0.55;
  cursor: not-allowed;
}

section[data-townlight-safety] form[data-safety-form] {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
  width: 100%;
  min-width: 0;
  margin: 0;
  padding: 16px;
  border: 1px solid var(--safety-line);
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(31, 45, 55, 0.06);
}

section[data-townlight-safety] form[data-safety-form] button {
  justify-self: start;
}

/* Preview, audit trail and chain check can be long pretty-printed JSON. Keep
   each output in a bounded box that wraps long tokens and scrolls internally
   rather than widening the page. */
section[data-townlight-safety] pre {
  display: block;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  max-height: min(60vh, 520px);
  margin: 0;
  padding: 12px 14px;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
  border: 1px solid #dce5eb;
  border-radius: 6px;
  background: #f7f9fb;
  color: var(--safety-ink);
  font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
  font-size: 0.84rem;
  line-height: 1.45;
}

section[data-townlight-safety] pre:empty {
  display: none;
}

@media (max-width: 600px) {
  section[data-townlight-safety] h2 {
    font-size: 24px;
  }

  section[data-townlight-safety] form[data-safety-form] {
    padding: 12px;
  }

  section[data-townlight-safety] :is(input:not([type="checkbox"]), select, textarea) {
    min-height: 44px;
    font-size: 16px;
  }

  section[data-townlight-safety] button {
    min-height: 44px;
  }
}
`;
