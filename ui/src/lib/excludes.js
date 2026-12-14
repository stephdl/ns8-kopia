//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// The server escapes gitignore characters of a path with a backslash
export function escapeRule(text) {
  return text
    .replace(/[\\[\]*?]/g, "\\$&")
    .replace(/^[#!]/, "\\$&")
    .replace(/ $/, "\\ ");
}

// The rule the server stores for a path exclusion, to match it against the stored list
export function pathRule(path) {
  return (
    "/" +
    path
      .split(/[\\/]+/)
      .map(escapeRule)
      .join("/")
  );
}
