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

// The parts of a relative path, without the empty ones the server also drops
export function pathParts(path) {
  return path.split(/[\\/]+/).filter((p) => p);
}

// The rule the server stores for a path exclusion, to match it against the stored list
export function pathRule(path) {
  return "/" + pathParts(path).map(escapeRule).join("/");
}

// The server refuses a path that is empty or goes through . or ..
export function excludablePath(path) {
  const parts = pathParts(path);
  return parts.length > 0 && !parts.some((p) => p === "." || p === "..");
}

// A pattern without gitignore characters matches one exact name, so the UI can match it safely
export function plainName(text) {
  return (
    !!text &&
    text.trim() === text &&
    !/[\\/[\]*?]/.test(text) &&
    !/^[#!]/.test(text)
  );
}

// A path rule skips the path and everything under it, a name skips any part of that name, as in the server
export function pathExcluded(path, rules, names = []) {
  if (!excludablePath(path)) {
    return false;
  }
  const parts = pathParts(path);
  return parts.some(
    (part, i) =>
      names.includes(part) ||
      rules.includes(pathRule(parts.slice(0, i + 1).join("/")))
  );
}
