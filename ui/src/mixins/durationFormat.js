//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

const UNITS = [
  ["years", 8760],
  ["months", 730],
  ["weeks", 168],
  ["days", 24],
  ["hours", 1],
];

// A rounded human span, so admins read "2 days" where the form asks for 48 hours.
export default {
  methods: {
    formatHours(hours) {
      // Switch to the bigger unit only once it reads as a round enough number
      for (const [unit, size] of UNITS) {
        if (unit === "hours" || hours >= size * 2) {
          const count = Math.round(hours / size);
          return this.$tc("duration." + unit, count, { count });
        }
      }
    },
  },
};
